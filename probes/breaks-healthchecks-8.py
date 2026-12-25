# dir: hc/integrations/email/tests
import json
import time
from datetime import timedelta as td
from email.message import EmailMessage

from django.core import mail
from django.test import override_settings
from django.utils.timezone import now
from hc.api.models import Channel, Check, Flip, Ping
from hc.test import BaseTestCase
from probe_kit import call


def _plain(subject="Backup failed", body="Disk full\n", charset=None, extra=""):
    return "From: a@example.org\nTo: b@example.org\nSubject: %s\n%s\n%s" % (subject, extra, body)


@override_settings(EMAIL_HOST="smtp.example.com")
class Probe(BaseTestCase):
    def _alert(self, body, scheme="email", status="down"):
        check = Check.objects.create(project=self.project, name="Nightly", status=status, last_ping=now() - td(minutes=61))
        if body is not None:
            check.n_pings = 1
            check.save()
            Ping.objects.create(owner=check, n=1, scheme=scheme, body_raw=body.encode("utf-8", "surrogateescape"), kind="fail")
        ch = Channel.objects.create(project=self.project, kind="email", value=json.dumps({"value": "a@example.org", "up": True, "down": True}), email_verified=True)
        ch.checks.add(check)
        flip = Flip.objects.create(owner=check, created=now(), old_status="up", new_status=status)
        call("notify", ch.notify, flip)

        def sent():
            time.sleep(1)  # mail leaves on a thread
            return [{"to": m.to, "subject": m.subject, "files": [(a[0], a[2], str(a[1])[:600]) for a in m.attachments], "size_ok": bool(m.message().as_bytes())} for m in mail.outbox]
        call("sent", sent)

    def test_plain(self):
        self._alert(_plain())

    def test_non_ascii(self):
        self._alert(_plain("Sicherung fehlgeschlagen ü", "Festplatte voll ü\n"))

    def test_utf8_header(self):
        self._alert(_plain(extra='Content-Type: text/plain; charset="utf-8"\nContent-Transfer-Encoding: 8bit\n', body="مساحة ممتلئة\n"))

    def test_multipart(self):
        m = EmailMessage()
        m["Subject"] = "Report"
        m["From"] = "a@example.org"
        m.set_content("text part")
        m.add_alternative("<b>html part</b>", subtype="html")
        m.add_attachment(b"abc", maintype="application", subtype="octet-stream", filename="x.bin")
        self._alert(m.as_string())

    def test_long_line(self):
        self._alert(_plain(body="x" * 1500 + "\n"))

    def test_long_subject(self):
        self._alert(_plain("word " * 60))

    def test_bad_date(self):
        self._alert(_plain(extra="Date: not a date\nMessage-ID: <[bad>\n"))

    def test_bad_address(self):
        self._alert(_plain(extra="Reply-To: a@[bad\nCc: undisclosed-recipients:;\n"))

    def test_encoded_newline_subject(self):
        self._alert(_plain("=?utf-8?q?line=0Aone?="))

    def test_no_headers(self):
        self._alert("just some text without headers")

    def test_unknown_charset(self):
        self._alert(_plain(extra='Content-Type: text/plain; charset="x-nope"\n', body="ü\n"))

    def test_truncated_multipart(self):
        self._alert('Subject: cut\nContent-Type: multipart/mixed; boundary="b"\n\n--b\nContent-Type: text/plain\n\nhal')

    def test_rfc822_inside(self):
        self._alert('Subject: outer\nContent-Type: message/rfc822\n\nSubject: inner\n\nhi\n')

    def test_http_ping(self):
        self._alert("plain output", scheme="https")

    def test_up(self):
        self._alert(_plain(), status="up")

    def test_no_ping(self):
        self._alert(None)
