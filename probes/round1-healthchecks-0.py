# dir: hc/integrations/email/tests
from hc.api.models import Channel, Check, Flip
from hc.lib import emails
from hc.test import BaseTestCase
from django.utils.timezone import now
from probe_kit import call


class Probe(BaseTestCase):
    def _alert(self, name):
        check = Check.objects.create(project=self.project, name=name, status="down", last_ping=now())
        ch = Channel.objects.create(project=self.project, kind="email", value="alice@example.org", email_verified=True)
        ch.checks.add(check)
        call("notify", ch.notify, Flip(owner=check, created=now(), old_status="up", new_status="down", reason="timeout"))

    def test_plain_name(self):
        self._alert("Backup")

    def test_newline_in_name(self):
        self._alert("Back\nup")

    def test_carriage_return_in_name(self):
        self._alert("Back\r\nup")
