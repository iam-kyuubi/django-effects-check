# dir: hc/accounts/tests
from hc.api.models import TokenBucket
from hc.test import BaseTestCase
from probe_kit import call


class Probe(BaseTestCase):
    def test_bucket(self):
        for e in ("alice@example.org", "a.b+c@example.org", '"a@b"@example.org', "no-at-sign"):
            call(e, TokenBucket.authorize_login_email, e)

    def test_login_form(self):
        for e in ("alice@example.org", '"a@b"@example.org', "a@b@example.org"):
            self.client.post("/accounts/login/", {"identity": e})

    def test_signup(self):
        for e in ("new@example.org", '"a@b"@example.org'):
            self.client.post("/accounts/signup/", {"identity": e, "tz": "UTC"})
