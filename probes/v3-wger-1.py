# dir: wger/core/tests
import io
from django.core.management import call_command, get_commands
from django.test import TestCase
from probe_kit import call
from wger.core.tests.base_testcase import WgerTestCase


class Probe(TestCase):
    fixtures = WgerTestCase.fixtures

    def test_command(self):
        def run():
            out = io.StringIO()
            call_command("submitted-exercises", stdout=out)
            return out.getvalue()
        call("run", run)
        call("listed", lambda: "submitted-exercises" in get_commands())
