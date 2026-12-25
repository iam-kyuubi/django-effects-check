# dir: src/documents/tests
import datetime

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from documents.data_models import ConsumableDocument, DocumentSource
from documents.models import Correspondent, Document, Workflow, WorkflowAction, WorkflowActionEmail, WorkflowTrigger
from documents.signals.handlers import run_workflows
from documents.tests.utils import DirectoriesMixin
from probe_kit import call


@override_settings(EMAIL_ENABLED=True, EMAIL_HOST="smtp.example.com", EMAIL_HOST_USER="p@example.com")
class Probe(DirectoriesMixin, TestCase):
    def _doc(self, n, title="Bill", archive=True, mime="application/pdf"):
        p = self.dirs.originals_dir / ("%07d.pdf" % n)
        p.write_bytes(b"original %d" % n)
        kw = {}
        if archive:
            (self.dirs.archive_dir / p.name).write_bytes(b"archive %d" % n)
            kw = dict(archive_filename=p.name, archive_checksum="a%d" % n)
        return Document.objects.create(title=title, checksum=str(n), filename=p.name, mime_type=mime, created=datetime.date(2026, 3, 4), correspondent=Correspondent.objects.get_or_create(name="Acme")[0], **kw)

    def _sent(self):
        out = [[(a[0], a[1].decode() if isinstance(a[1], bytes) else str(a[1])[:60], a[2]) for a in m.attachments] for m in mail.outbox]
        mail.outbox.clear()
        return out

    def _email(self, docs, archive=True):
        c = APIClient()
        c.force_authenticate(User.objects.create_superuser("boss%d" % len(docs), "b@example.com", "pw"))
        data = {"addresses": "a@example.com", "subject": "s", "message": "m", "use_archive_version": archive}
        if len(docs) == 1:
            c.post("/api/documents/%d/email/" % docs[0].pk, data, format="json")
        c.post("/api/documents/email/", {**data, "documents": [d.pk for d in docs]}, format="json")
        call("sent", self._sent)

    def test_one(self):
        self._email([self._doc(1)])

    def test_same_title(self):
        self._email([self._doc(1), self._doc(2)])

    def test_originals(self):
        self._email([self._doc(1), self._doc(2, archive=False)], archive=False)

    def test_odd_titles(self):
        self._email([self._doc(1, title="a/b: c?"), self._doc(2, title="ü تقرير " + "x" * 250)])

    def _workflow(self, trigger_type):
        action = WorkflowAction.objects.create(type=WorkflowAction.WorkflowActionType.EMAIL, email=WorkflowActionEmail.objects.create(subject="S {doc_title}", body="B", to="a@example.com", include_document=True))
        trigger = WorkflowTrigger.objects.create(type=trigger_type, sources="1,2,3")
        w = Workflow.objects.create(name="w%d" % trigger_type, order=0)
        w.triggers.add(trigger)
        w.actions.add(action)

    def test_workflow_updated(self):
        d = self._doc(1)
        self._workflow(WorkflowTrigger.WorkflowTriggerType.DOCUMENT_UPDATED)
        call("run", run_workflows, WorkflowTrigger.WorkflowTriggerType.DOCUMENT_UPDATED, d)
        call("sent", self._sent)

    def test_workflow_added_from_file(self):
        d = self._doc(1)
        incoming = self.dirs.scratch_dir / "scan 001.pdf"
        incoming.write_bytes(b"incoming file")
        self._workflow(WorkflowTrigger.WorkflowTriggerType.DOCUMENT_ADDED)
        call("run", run_workflows, WorkflowTrigger.WorkflowTriggerType.DOCUMENT_ADDED, d, original_file=incoming)
        call("sent", self._sent)

    def test_workflow_consumption(self):
        from documents.data_models import DocumentMetadataOverrides
        incoming = self.dirs.scratch_dir / "scan 002.pdf"
        incoming.write_bytes(b"%PDF-1.4 incoming")
        self._workflow(WorkflowTrigger.WorkflowTriggerType.CONSUMPTION)
        doc = ConsumableDocument(source=DocumentSource.ConsumeFolder, original_file=incoming)
        call("run", run_workflows, WorkflowTrigger.WorkflowTriggerType.CONSUMPTION, doc, overrides=DocumentMetadataOverrides())
        call("sent", self._sent)
