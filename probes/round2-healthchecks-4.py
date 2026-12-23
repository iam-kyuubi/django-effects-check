# dir: hc/accounts/tests
from django.test.utils import override_settings
from hc.lib.webauthn import CreateHelper, GetHelper
from hc.test import BaseTestCase
from probe_kit import call


@override_settings(RP_ID="testserver")
class Probe(BaseTestCase):
    def test_begin(self):
        call("create", lambda: CreateHelper("testserver", []).prepare("alice@example.org"))
        call("get", lambda: GetHelper("testserver", []).prepare())

    def test_bad_answers(self):
        c, g = CreateHelper("testserver", []), GetHelper("testserver", [])
        _, s = c.prepare("alice@example.org")
        call("create verify", c.verify, s, "{}")
        call("get verify", g.verify, s, "{}")

    def test_page(self):
        self.client.login(username="alice@example.org", password="password")
        s = self.client.session
        s["sudo"] = "x"
        s.save()
        self.client.get("/accounts/two_factor/webauthn/")
