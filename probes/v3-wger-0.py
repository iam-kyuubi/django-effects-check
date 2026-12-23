# dir: wger/core/tests
import io
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import RequestFactory, TestCase
from probe_kit import call
from wger.core.demo import create_demo_entries, create_temporary_user
from wger.core.tests.base_testcase import WgerTestCase
from wger.manager.models import Routine, WorkoutLog, WorkoutSession
from wger.measurements.models import Category, Measurement
from wger.nutrition.models import LogItem, NutritionPlan


def command(name, *a):
    out = io.StringIO()
    call_command(name, *a, stdout=out, stderr=out, no_color=True)
    return out.getvalue()


class Probe(TestCase):
    fixtures = WgerTestCase.fixtures

    def _counts(self, u):
        return {"routines": Routine.objects.filter(user=u).count(), "plans": NutritionPlan.objects.filter(user=u).count(), "sessions": WorkoutSession.objects.filter(user=u).exists(),
                "logs": WorkoutLog.objects.filter(user=u).exists(), "categories": Category.objects.filter(user=u).count(), "measurements": Measurement.objects.filter(category__user=u).count(), "eaten": LogItem.objects.filter(plan__user=u).exists()}

    def test_demo(self):
        u = call("temporary user", create_temporary_user, RequestFactory().get("/"))
        call("demo", create_demo_entries, u)
        call("counts", self._counts, u)

    def test_everyone(self):
        User.objects.exclude(pk__in=User.objects.values("pk")[:2]).delete()
        for c in (("dummy-generator-nutrition", "--plans=1"), ("dummy-generator-body-weight", "--nr-entries=2"), ("dummy-generator-measurement-categories", "--nr-categories=1"), ("dummy-generator-measurements", "--nr-measurements=1")):
            call(c[0], command, *c)
        call("counts", lambda: [self._counts(u) for u in User.objects.order_by("pk")])

    def test_commands(self):
        u = User.objects.create_user("probe-u", "u@example.com", "pw")
        i = "--user-id=%d" % u.id
        for c in (("dummy-generator-routines", "--routines=2"), ("dummy-generator-workout-diary",), ("dummy-generator-body-weight", "--nr-entries=5"), ("dummy-generator-nutrition", "--plans=2"),
                  ("dummy-generator-measurement-categories", "--nr-categories=2"), ("dummy-generator-measurements", "--nr-measurements=3")):
            call(c[0], command, *c, i)
            call("counts after " + c[0], self._counts, u)
