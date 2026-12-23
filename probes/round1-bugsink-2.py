# dir: ingest
import json
from bugsink.test_utils import TransactionTestCase25251 as TestCase
from events.factories import create_event_data
from projects.models import Project


class Probe(TestCase):
    def _store(self, project, **over):
        data = {**create_event_data(exception_type="ValueError"), **over}
        self.client.post(f"/api/{project.id}/store/", json.dumps(data), content_type="application/json",
                         headers={"X-Sentry-Auth": f"Sentry sentry_key={project.sentry_key}"})

    def test_events(self):
        p = Project.objects.create(name="p")
        self._store(p)
        self._store(p)
        self._store(p, tags={"a": "b"}, level="warning")
        self._store(p, timestamp="nonsense")
