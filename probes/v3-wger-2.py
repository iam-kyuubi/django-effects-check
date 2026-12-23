# dir: wger/core/tests
import io
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase, override_settings
from probe_kit import call
from wger.core import thumbnails

NAMES = ["a.jpg", "a.jpg.200x200_q85.jpg", "a.jpg.200x200_q85_crop.jpg", "a.jpg.200x200_q85_crop-smart.jpg", "a.jpg.300x300_q85_crop.jpg", "a.jpg.300x300_q85.jpg", "a.jpg.99x99_q85_crop.jpg"]


class Probe(TestCase):
    def _go(self, aliases):
        with override_settings(THUMBNAIL_ALIASES={"": aliases}):
            for n in NAMES:
                call("signature " + n, thumbnails.parse_signature, n)
            call("allowed", thumbnails.allowed_signatures)
            call("written as", lambda: [thumbnails.format_signature(s) for s in map(thumbnails.parse_signature, NAMES) if s])
            for n in NAMES:
                if not default_storage.exists("probe/" + n):
                    default_storage.save("probe/" + n, ContentFile(b"x" * 10))
            call("dry", thumbnails.prune_thumbnails, "probe", False)
            call("delete", thumbnails.prune_thumbnails, "probe", True)
            call("left", lambda: sorted(default_storage.listdir("probe")[1]))
            for n in default_storage.listdir("probe")[1]:
                default_storage.delete("probe/" + n)

    def test_plain_crop(self):
        self._go({"small": {"size": (200, 200)}, "c": {"size": (300, 300), "crop": True}})

    def test_named_crop(self):
        self._go({"s": {"size": (200, 200), "crop": "smart"}})

    def test_no_crop(self):
        self._go(settings.THUMBNAIL_ALIASES[""])
