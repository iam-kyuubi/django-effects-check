# dir: hc/integrations/po/tests
from unittest.mock import patch
from django.test.utils import override_settings
from django.utils.timezone import now
from hc.api.models import Channel, Check, Flip
from hc.test import BaseTestCase
from probe_kit import call


@override_settings(PUSHOVER_API_TOKEN="token")
class Probe(BaseTestCase):
    def _go(self, value):
        check = Check.objects.create(project=self.project, name="Foo", status="down", last_ping=now())
        ch = Channel.objects.create(project=self.project, kind="po", value=value, email_verified=True)
        ch.checks.add(check)
        for a, b in (("up", "down"), ("down", "up")):
            with patch("hc.api.transports.curl.request", autospec=True) as m:
                m.return_value.status_code = 200
                call(f"notify {b}", ch.notify, Flip(owner=check, created=now(), old_status=a, new_status=b, reason="timeout"))
                call(f"requests {b}", lambda: [[list(c.args), c.kwargs] for c in m.call_args_list])

    def test_normal(self):
        self._go("userkey|0|0")

    def test_old_two_part_value(self):
        self._go("userkey|1")

    def test_emergency(self):
        self._go("userkey|2|0")
        self._go("userkey|0|2")

    def test_disabled_priority(self):
        self._go("userkey|-3|0")
        self._go("userkey|0|-3")

    def test_no_token(self):
        with override_settings(PUSHOVER_API_TOKEN=None):
            self._go("userkey|0|0")
