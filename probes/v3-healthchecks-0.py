# dir: hc/api/tests
from unittest.mock import patch
from django.utils.timezone import now
from hc.api.models import Channel, Check, Flip, Notification
from hc.test import BaseTestCase
from probe_kit import call


class Probe(BaseTestCase):
    def test_notifications(self):
        check = Check.objects.create(project=self.project, name="Foo", status="down", last_ping=now())
        ch = Channel.objects.create(project=self.project, kind="webhook", value='{"method_down": "GET", "url_down": "http://example.com", "body_down": "", "headers_down": {}, "method_up": "GET", "url_up": "", "body_up": "", "headers_up": {}}')
        ch.checks.add(check)
        with patch("hc.api.transports.curl.request", autospec=True) as m:
            m.return_value.status_code = 200
            call("notify", ch.notify, Flip(owner=check, created=now(), old_status="up", new_status="down", reason="timeout"))
        for big in (2**31 - 1, 2**31, 2**40):
            call("store id %d" % big, lambda: Notification.objects.create(id=big, owner=check, check_status="down", channel=ch).id)
        self.client.login(username="alice@example.org", password="password")
        self.client.get(f"/checks/{check.code}/details/")
        self.client.get(f"/checks/{check.code}/log/")
