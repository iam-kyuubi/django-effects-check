# dir: tests
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from helpdesk.models import Queue
from helpdesk.validators import validate_file_extension
from probe_kit import call


class Probe(TestCase):
    def test_names(self):
        for n in ("a.txt", "a.TXT", "a.html", "payload.html.", "payload.html. ", "a.txt.", "README", ".", ".txt", "x/y.d/README", "a.html.txt", "a. "):
            f = SimpleUploadedFile("x.txt", b"data")
            f._name = n
            call(repr(n), validate_file_extension, f)

    def test_public_form(self):
        q = Queue.objects.create(title="Q", slug="q", allow_public_submission=True)
        for n in ("a.txt", "a.html", "payload.html.", "README"):
            for u in ("/tickets/submit/", "/helpdesk/tickets/submit/"):
                self.client.post(u, {"queue": q.id, "title": "T", "body": "b", "submitter_email": "c@example.com", "priority": 3, "attachment": SimpleUploadedFile(n, b"data")})
