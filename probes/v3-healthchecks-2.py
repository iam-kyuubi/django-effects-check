# dir: hc/api/tests
from unittest.mock import Mock, patch
from hc.lib.webauthn import CreateHelper
from hc.test import BaseTestCase
from probe_kit import call


class Probe(BaseTestCase):
    def _post(self, **d):
        for v in (1, 3):
            self.client.post(f"/api/v{v}/checks/", {"api_key": "X" * 32, **d}, content_type="application/json")

    def setUp(self):
        super().setUp()
        self.project.api_key = "X" * 32
        self.project.save()

    def test_timeouts(self):
        for t in (60, 3600, 59, 0, None, "60"):
            self._post(name="n", timeout=t)

    def test_other_kinds(self):
        self._post(name="n")
        self._post(name="n", schedule="* * * * *", tz="UTC")
        self._post(name="n", timeout=60, schedule="* * * * *")

    def test_key_registration(self):
        h = CreateHelper("testserver", [])
        _, state = h.prepare("alice@example.org")
        for data in (b"credential", None):
            with patch.object(h.server, "register_complete", Mock(return_value=Mock(credential_data=data))):
                call("verify %r" % data, h.verify, state, "{}")
