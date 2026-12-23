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
        call("conf", lambda: ch.po)
        self.client.login(username="alice@example.org", password="password")
        self.client.get(f"/projects/{self.project.code}/integrations/")
        self.client.get(f"/checks/{check.code}/details/")
        with patch("hc.api.transports.curl.request", autospec=True) as m:
            m.return_value.status_code = 200
            call("notify", ch.notify, Flip(owner=check, created=now(), old_status="up", new_status="down", reason="timeout"))

    def test_two_parts(self):
        self._go("userkey|1")

    def test_three_parts(self):
        self._go("userkey|1|0")
