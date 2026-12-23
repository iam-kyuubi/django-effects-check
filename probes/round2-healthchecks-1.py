# dir: hc/api/tests
from datetime import timedelta as td
from unittest.mock import Mock
from django.utils.timezone import now
from hc.accounts.models import Profile
from hc.api.management.commands.sendreports import Command
from hc.api.models import Check
from hc.test import BaseTestCase
from probe_kit import call


class Probe(BaseTestCase):
    def setUp(self):
        super().setUp()
        Check.objects.create(project=self.project, name="Foo", status="up", last_ping=now())
        Profile.objects.update(reports="off")
        self.cmd = Command(stdout=Mock())
        self.cmd.pause = Mock()

    def _until_done(self):
        def loop():
            n = 0
            while self.cmd.handle_one_report() and n < 10:
                n += 1
            return n
        call("send all reports", loop)

    def test_due(self):
        Profile.objects.filter(user=self.alice).update(reports="monthly", next_report_date=now() - td(hours=1))
        self._until_done()

    def test_not_scheduled(self):
        Profile.objects.filter(user=self.alice).update(reports="weekly", next_report_date=None)
        self._until_done()

    def test_due_and_not_scheduled(self):
        Profile.objects.filter(user=self.alice).update(reports="monthly", next_report_date=now() - td(hours=1))
        Profile.objects.filter(user=self.bob).update(reports="weekly", next_report_date=None)
        self._until_done()

    def test_future_and_off(self):
        Profile.objects.filter(user=self.alice).update(reports="monthly", next_report_date=now() + td(hours=1))
        self._until_done()

    def test_nag(self):
        Check.objects.create(project=self.project, name="Bar", status="down", last_ping=now())
        Profile.objects.filter(user=self.alice).update(nag_period=td(hours=1), next_nag_date=now() - td(minutes=5))
        call("nag", self.cmd.handle_one_nag)
        call("nag again", self.cmd.handle_one_nag)
