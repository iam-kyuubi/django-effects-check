# dir: hc/integrations/email/tests
import smtplib
import time
from datetime import datetime, timezone, timedelta as td
from unittest.mock import patch

import pytest
from django.conf import settings
from django.core import mail
from django.test.utils import override_settings

from hc.api.management.commands.smtpd import _process_message
from hc.api.models import Channel, Check, Flip, Notification, Ping
from hc.accounts.models import Project
from probe_kit import call

CODE = "11111111-2222-4333-8444-555555555555"


@pytest.fixture(autouse=True)
def _host(settings):
    settings.EMAIL_HOST = "localhost"
    settings.BLOCKING_EMAILS = True


def setup(django_user_model):
    user = django_user_model.objects.create_user("alice", "alice@example.org", "p")
    project = Project.objects.create(owner=user, ping_key="K" * 22)
    from hc.accounts.models import Profile
    Profile.objects.for_user(user)
    check = Check.objects.create(project=project, name="Backup", slug="backup", code=CODE)
    channel = Channel.objects.create(project=project, kind="email", value="stranger@example.net", email_verified=True)
    channel.checks.add(check)
    return check, channel


def ping_and_notify(check, channel, data, to=CODE + "@hc.example.org"):
    mail.outbox = []
    _process_message("1.2.3.4", "s@example.com", to, data)
    check.refresh_from_db()
    flip = Flip(owner=check, created=datetime.now(timezone.utc) + td(seconds=5), old_status="up", new_status="down", reason="timeout")
    channel.notify(flip)
    return Ping.objects.filter(owner=check).order_by("n").last()


def facts(ping):
    m = mail.outbox[0]
    html = m.alternatives[0][0]
    raw = ping.get_body_bytes()
    out = {
        "stored": len(raw),
        "n_attachments": len(m.attachments),
        "text_says_attached": "See the attachment" in m.body,
        "html_says_attached": "See the attachment" in html,
        "text_has_marker": "MARKER" in m.body,
        "html_has_marker": "MARKER" in html,
        "view_full": "View full body" in html,
        "showing_last": "Showing the last" in m.body,
        "code_in_text": CODE in m.body,
        "code_in_html": CODE in html,
    }
    if m.attachments:
        att = m.attachments[0][1]
        try:
            b = att.as_bytes()
            out["att_len"] = len(b)
            out["code_in_att"] = CODE.encode() in b
            out["key_in_att"] = b"K" * 22 in b
            out["att_equals_raw"] = b == raw
            out["att_equals_raw_crlf"] = b == raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            out["att_tail"] = repr(b[-120:])
        except Exception as e:
            out["att_error"] = repr(e)
    return out


HEAD = b"From: s@example.com\nTo: " + CODE.encode() + b"@hc.example.org\nSubject: Hi\n"
CASES = {
    "headerless": b"MARKER just a line of text",
    "normal": HEAD + b"\nMARKER body\n",
    "slug": b"To: " + b"K" * 22 + b"+backup@hc.example.org\nSubject: s\n\nMARKER\n",
    "long": HEAD + b"\n" + b"MARKER line\n" * 2000,
    "utf8_8bit": HEAD + b"Content-Type: text/plain; charset=utf-8\nContent-Transfer-Encoding: 8bit\n\nMARKER caf\xc3\xa9 \xd9\x85\n",
    "utf8_nocharset": HEAD + b"\nMARKER caf\xc3\xa9\n",
    "latin1_8bit": HEAD + b"Content-Type: text/plain; charset=iso-8859-1\nContent-Transfer-Encoding: 8bit\n\nMARKER caf\xe9\n",
    "utf8_subject": b"Subject: caf\xc3\xa9\n\nMARKER\n",
    "qp_ascii": HEAD + b"Content-Type: text/plain; charset=utf-8\nContent-Transfer-Encoding: quoted-printable\n\nMARKER caf=C3=A9\n",
}


@pytest.mark.django_db
@pytest.mark.parametrize("name", list(CASES))
def test_case(name, django_user_model):
    check, channel = setup(django_user_model)
    to = "K" * 22 + "+backup@hc.example.org" if name == "slug" else CODE + "@hc.example.org"
    ping = ping_and_notify(check, channel, CASES[name], to)
    call("facts", facts, ping)


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["normal", "utf8_8bit", "utf8_nocharset", "latin1_8bit", "utf8_subject", "qp_ascii"])
def test_smtp(name, django_user_model):
    check, channel = setup(django_user_model)
    with override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend", EMAIL_HOST="localhost", EMAIL_USE_TLS=False, EMAIL_HOST_USER="", EMAIL_HOST_PASSWORD=""):
        with patch("smtplib.SMTP") as smtp, patch("threading.excepthook") as hook:
            if hasattr(settings, "BLOCKING_EMAILS"):
                del settings.BLOCKING_EMAILS
            mail.outbox = []
            _process_message("1.2.3.4", "s@example.com", CODE + "@hc.example.org", CASES[name])
            check.refresh_from_db()
            flip = Flip(owner=check, created=datetime.now(timezone.utc) + td(seconds=5), old_status="up", new_status="down", reason="timeout")
            call("notify", channel.notify, flip)
            time.sleep(2)
            call("result", lambda: {
                "sent": smtp.return_value.sendmail.call_count,
                "thread_errors": [repr(c.args[0].exc_type) for c in hook.call_args_list],
                "notification_errors": [n.error for n in Notification.objects.all()],
            })


@pytest.mark.django_db
def test_large(django_user_model):
    check, channel = setup(django_user_model)
    data = HEAD + b"\n" + b"MARKER xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\n" * 70000
    with override_settings(PING_BODY_LIMIT=10000):
        ping = ping_and_notify(check, channel, data)
    f = facts(ping)
    f.pop("att_tail", None)
    call("size", lambda: (len(data), f))


def test_listener_limit():
    from aiosmtpd.smtp import SMTP, DATA_SIZE_DEFAULT
    call("aiosmtpd_default_limit", lambda: DATA_SIZE_DEFAULT)


def test_falsy():
    import email, email.policy
    def f():
        m = email.message_from_string("MARKER just a line of text", policy=email.policy.SMTP)
        return (len(m), bool(m), m is not None)
    call("facts_falsy", f)
