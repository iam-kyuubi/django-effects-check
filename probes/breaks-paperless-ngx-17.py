# dir: src/documents/tests
import shutil
from pathlib import Path
from unittest import mock

from django.test import TestCase
from documents import bulk_edit
from documents.data_models import ConsumableDocument, DocumentMetadataOverrides, DocumentSource
from documents.models import Document
from documents.tests.utils import DirectoriesMixin
from probe_kit import call

SAMPLE = Path(__file__).parent / "samples" / "documents" / "originals" / "0000002.pdf"


class Probe(DirectoriesMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.docs = []
        for i, asn in enumerate((11, None, 13), 1):
            p = self.dirs.originals_dir / ("%d.pdf" % i)
            shutil.copy(SAMPLE, p)
            self.docs.append(Document.objects.create(title="d%d" % i, checksum=str(i), filename=p.name, mime_type="application/pdf", archive_serial_number=asn, page_count=3))

    def _asns(self):
        return list(Document.global_objects.order_by("id").values_list("title", "archive_serial_number"))

    def _run(self, fn, *a, fail=False, **k):
        with mock.patch("documents.tasks.consume_file.s") as consume, mock.patch("documents.bulk_edit.delete.si") as delete, mock.patch("documents.bulk_edit.chord") as chord, mock.patch("documents.bulk_edit.group") as group:
            if fail:
                consume.return_value.apply_async.side_effect = RuntimeError("queue down")
                chord.return_value.apply_async.side_effect = RuntimeError("queue down")
            call("run", fn, *a, **k)
            call("queued", lambda: {"apply_async": consume.return_value.apply_async.call_count, "delay": consume.return_value.delay.call_count,
                                    "asn": [getattr(c.args[1], "asn", None) for c in consume.call_args_list], "chord": chord.call_count, "group": group.call_count, "delete": delete.call_count})
            call("asns", self._asns)

    def _ids(self):
        return [d.pk for d in self.docs]

    def test_merge_keep(self):
        self._run(bulk_edit.merge, self._ids())

    def test_merge_delete(self):
        self._run(bulk_edit.merge, self._ids(), delete_originals=True)

    def test_merge_delete_metadata_from(self):
        self._run(bulk_edit.merge, self._ids(), delete_originals=True, metadata_document_id=self.docs[2].pk)

    def test_merge_delete_fail(self):
        self._run(bulk_edit.merge, self._ids(), delete_originals=True, fail=True)

    def test_split_keep(self):
        self._run(bulk_edit.split, self._ids()[:1], [[1], [2, 3]], delete_originals=False)

    def test_split_delete(self):
        self._run(bulk_edit.split, self._ids()[:1], [[1], [2, 3]], delete_originals=True)

    def test_split_delete_fail(self):
        self._run(bulk_edit.split, self._ids()[:1], [[1], [2]], delete_originals=True, fail=True)

    def test_edit_keep(self):
        self._run(bulk_edit.edit_pdf, self._ids()[:1], [{"page": 1}])

    def test_edit_delete_one(self):
        self._run(bulk_edit.edit_pdf, self._ids()[:1], [{"page": 1}], delete_original=True)

    def test_edit_delete_two(self):
        self._run(bulk_edit.edit_pdf, self._ids()[:1], [{"page": 1, "doc": 0}, {"page": 2, "doc": 1}], delete_original=True)

    def test_edit_delete_fail(self):
        self._run(bulk_edit.edit_pdf, self._ids()[:1], [{"page": 1}], delete_original=True, fail=True)

    def test_edit_update(self):
        self._run(bulk_edit.edit_pdf, self._ids()[:1], [{"page": 1}], update_document=True)

    def test_delete_pages(self):
        self._run(bulk_edit.delete_pages, self._ids()[:1], [1])

    def test_rotate(self):
        self._run(bulk_edit.rotate, self._ids()[:1], 90)

    def test_barcode(self):
        from documents.barcodes import BarcodePlugin
        for n, (asn, skip) in enumerate(((11, False), (11, True), (99, True))):
            p = self.dirs.scratch_dir / ("in%d.pdf" % n)
            shutil.copy(SAMPLE, p)
            o = DocumentMetadataOverrides()
            if skip:
                if hasattr(o, "skip_asn_if_exists"):
                    o.skip_asn_if_exists = True
                else:
                    o.skip_asn = True
            plugin = BarcodePlugin(ConsumableDocument(source=DocumentSource.ConsumeFolder, original_file=p), o, mock.Mock(), self.dirs.scratch_dir, "task")
            if hasattr(plugin, "_apply_detected_asn"):
                call("apply %s %s" % (asn, skip), lambda: (plugin._apply_detected_asn(asn), o.asn)[1])
            with mock.patch.object(BarcodePlugin, "asn", new_callable=mock.PropertyMock, return_value=asn), mock.patch.object(BarcodePlugin, "detect"), mock.patch.object(plugin, "settings", create=True) as st:
                st.barcode_enable_asn, st.barcodes_enabled, st.barcode_enable_tag = True, False, False
                call("run %s %s" % (asn, skip), lambda: (plugin.run(), o.asn)[1])

    def test_consume(self):
        from documents.tasks import consume_file
        patcher = mock.patch("documents.tasks.ProgressManager")
        patcher.start()
        self.addCleanup(patcher.stop)
        for n, asn in enumerate((11, 50, None)):
            p = self.dirs.scratch_dir / ("c%d.pdf" % n)
            shutil.copy(SAMPLE if n == 0 else SAMPLE.parent / ("000000%d.pdf" % (n + 2)), p)
            call("consume %s" % asn, lambda: str(consume_file(ConsumableDocument(source=DocumentSource.ConsumeFolder, original_file=p), DocumentMetadataOverrides(asn=asn, title="c%d" % n))))
            call("asns %s" % asn, self._asns)
        a, b = DocumentMetadataOverrides(), DocumentMetadataOverrides()
        setattr(b, "skip_asn_if_exists" if hasattr(b, "skip_asn_if_exists") else "skip_asn", True)
        call("update", lambda: a.update(b))
