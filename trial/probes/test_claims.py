# dir: documents/tests
import shutil
from pathlib import Path
from unittest import mock

import pytest
from django.conf import settings

from documents import bulk_edit
from documents import tasks
from documents.data_models import ConsumableDocument
from documents.data_models import DocumentMetadataOverrides
from documents.data_models import DocumentSource
from documents.models import Document
from documents.tests.utils import DummyProgressManager
from probe_kit import call

SAMPLES = Path(__file__).parent / "samples"



def pdf(path, pages=1, width=200):
    import pikepdf
    doc = pikepdf.new()
    for i in range(pages):
        doc.add_blank_page(page_size=(width + i, 300))
    doc.save(path)


class StubConsumer:
    """Stands in for the OCR/storage step only: records the document, removes the input."""
    NAME = "StubConsumer"
    able_to_run = True

    def __init__(self, input_doc, metadata, *a):
        self.input_doc, self.metadata = input_doc, metadata

    def setup(self):
        pass

    def cleanup(self):
        pass

    def run(self):
        n = Document.global_objects.count()
        Document.objects.create(checksum=f"new{n}", title=f"new{n}", filename=f"new{n}.pdf", mime_type="application/pdf", archive_serial_number=self.metadata.asn)
        self.input_doc.original_file.unlink()
        return "consumed"


def fake_barcodes(values):
    from documents.barcodes import Barcode, BarcodePlugin

    def detect(self):
        if not self.barcodes and self.input_doc.original_path is None:
            self.barcodes = [Barcode(p, v, self.settings) for p, v in values]

    return mock.patch.object(BarcodePlugin, "detect", detect)


@pytest.fixture
def env(tmp_path, settings):
    for n in ["SCRATCH_DIR", "ORIGINALS_DIR", "ARCHIVE_DIR", "THUMBNAIL_DIR", "INDEX_DIR", "DATA_DIR", "MEDIA_ROOT"]:
        d = tmp_path / n
        d.mkdir()
        setattr(settings, n, d)
    settings.MEDIA_LOCK = tmp_path / "media.lock"
    settings.MODEL_FILE = tmp_path / "model.pickle"
    settings.CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
    from paperless.celery import app
    app.conf.update(broker_url="memory://", broker_write_url="memory://", broker_read_url="memory://", result_backend="cache+memory://")
    return tmp_path


def mk(name, asn=None, broken=False):
    p = settings.SCRATCH_DIR / f"{name}.pdf"
    if broken:
        p.write_bytes(b"not a pdf")
    else:
        pdf(p, width=200 + 10 * len(name))
    return Document.objects.create(checksum=name, title=name, filename=p, mime_type="application/pdf", archive_serial_number=asn)


def asns():
    return list(Document.global_objects.order_by("pk").values_list("title", "archive_serial_number"))


def consume(path, **kw):
    with mock.patch("documents.tasks.ProgressManager", DummyProgressManager), mock.patch("documents.tasks.ConsumerPlugin", StubConsumer):
        r = tasks.consume_file.apply(args=(ConsumableDocument(source=DocumentSource.ConsumeFolder, original_file=path), DocumentMetadataOverrides(**kw)))
    return (r.state, str(r.result)[:300])


@pytest.mark.django_db
def test_c1_c2_merge_queue_calls(env):
    a, b = mk("a"), mk("b")
    for flag in (False, True):
        with mock.patch("documents.tasks.consume_file.s") as s:
            call(f"merge {flag}", bulk_edit.merge, [a.id, b.id], delete_originals=flag)
            call(f"queued {flag}", lambda: [m[0] for m in s.return_value.method_calls])


@pytest.mark.django_db
def test_c2_run_twice(env):
    p = env / "m.pdf"
    pdf(p)
    call("first", consume, p)
    call("second", consume, p)
    call("docs", lambda: Document.objects.count())


@pytest.mark.django_db
def test_c3_errback(env):
    from celery.app.task import Context
    from paperless.celery import app

    d = mk("a")
    backup = {d.id: 77}

    def fire():
        sig = bulk_edit.restore_archive_serial_numbers_task.s(backup)
        req = Context(id="t1", errbacks=[sig], delivery_info={})
        app.backend._call_task_errbacks(req, ValueError("boom"), None)

    call("errback dispatch", fire)
    call("asn after errback", asns)
    call("direct", lambda: bulk_edit.restore_archive_serial_numbers_task.s(backup).apply().state)
    call("asn after direct", asns)


@pytest.mark.django_db
def test_c4_c5_lost_asn(env):
    for name, fn in (
        ("split", lambda d: bulk_edit.split([d.id], [[1]], delete_originals=True)),
        ("edit2", lambda d: bulk_edit.edit_pdf([d.id], [{"page": 1, "doc": 0}, {"page": 1, "doc": 1}], delete_original=True)),
    ):
        d = mk(name, asn=100 if name == "split" else 200)
        with mock.patch("documents.tasks.consume_file.s") as s, mock.patch("documents.bulk_edit.chord"):
            call(name, fn, d)
            call(name + " handed asn", lambda: [c.args[1].asn for c in s.call_args_list])
    call("db", asns)


@pytest.mark.django_db
def test_c6_broken_metadata_doc(env):
    good, bad = mk("good"), mk("bad", asn=300, broken=True)
    with mock.patch("documents.tasks.consume_file.s") as s:
        call("merge", bulk_edit.merge, [good.id, bad.id], metadata_document_id=bad.id, delete_originals=True)
    doc, over = s.call_args.args
    call("handed", lambda: over.asn)
    call("db", asns)
    call("consume", consume, doc.original_file, asn=over.asn)


@pytest.mark.django_db
def test_c7_barcode_override(env, settings):
    settings.CONSUMER_ENABLE_ASN_BARCODE = True
    mk("other", asn=123)
    p = env / "bc.pdf"
    pdf(p, width=400)
    # what each version hands to consume for a merge/edit with deleted originals
    kw = {"asn": 500}
    if hasattr(DocumentMetadataOverrides(), "skip_asn"):
        kw["skip_asn"] = True
    with fake_barcodes([(0, "ASN00123")]):
        call("consume", consume, p, **kw)
    call("db", asns)


@pytest.mark.django_db
def test_c8_split_children(env, settings):
    settings.CONSUMER_ENABLE_BARCODES = True
    p = env / "sp.pdf"
    pdf(p, pages=3, width=500)
    with mock.patch("documents.tasks.consume_file.delay") as delay:
        with fake_barcodes([(1, "PATCHT")]):
            call("parent", consume, p, asn=500)
    kids = [c.args for c in delay.call_args_list]
    call("child asns", lambda: [o.asn for _, o in kids])
    for i, (doc, o) in enumerate(kids):
        call(f"child {i}", consume, doc.original_file, asn=o.asn)
    call("db", asns)
