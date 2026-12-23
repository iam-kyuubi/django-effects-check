# dir: hc/front/tests
from hc.test import BaseTestCase


class Probe(BaseTestCase):
    def test_search(self):
        for q in ("ping", "zzzznothing", 'a"b', "", "ab"):
            self.client.get("/docs/search/", {"q": q})
