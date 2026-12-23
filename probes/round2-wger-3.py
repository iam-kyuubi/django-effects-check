# dir: wger/core/tests
import io
from datetime import timedelta
from PIL import Image as PIL
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from probe_kit import call
from wger.core.tests.base_testcase import WgerTestCase
from wger.gallery.helpers import validate_gallery_image
from wger.gallery.models import Image
from wger.measurements.generators import generate_body_weight
from wger.measurements.models import Category, Measurement


def picture(fmt, frames=1):
    b = io.BytesIO()
    ims = [PIL.new("RGB", (20, 20), (i * 50, 0, 0)) for i in range(frames)]
    ims[0].save(b, fmt, **({"save_all": True, "append_images": ims[1:]} if frames > 1 else {}))
    return b.getvalue()


def command(name, *a, **k):
    out = io.StringIO()
    try:
        call_command(name, *a, stdout=out, stderr=out, no_color=True, **k)
    except SystemExit as e:
        return "exit %s" % e.code, out.getvalue()
    return out.getvalue()


class Probe(TestCase):
    fixtures = WgerTestCase.fixtures

    def setUp(self):
        self.u = User.objects.create_user("probe-u", "u@example.com", "pw")
        self.v = User.objects.create_user("probe-v", "v@example.com", "pw")

    def _image(self, name, data):
        return Image.objects.create(user=self.u, date=timezone.now().date(), image=SimpleUploadedFile(name, data))

    def test_images(self):
        for n, d in (("a.png", picture("PNG")), ("b.gif", picture("GIF")), ("c.webp", picture("WEBP", 3)), ("d.png", picture("PNG", 3)), ("e.png", b"not an image"), ("f.avif", None)):
            if d is None:
                try:
                    d = picture("AVIF")
                except Exception:
                    continue
            i = call("save " + n, self._image, n, d)
            if i:
                call("check " + n, validate_gallery_image, i)

    def test_check_command(self):
        self._image("a.png", picture("PNG"))
        call("plain", command, "check_gallery_images")
        call("verbose", command, "check_gallery_images", "--verbose")

    def test_weight_twice(self):
        call("first", lambda: len(generate_body_weight(self.u, 5)))
        call("again", lambda: len(generate_body_weight(self.u, 5)))
        call("total", lambda: Measurement.objects.count())

    def test_measurements_command(self):
        c = Category.objects.create(user=self.u, name="Biceps", unit="cm")
        call("own", command, "dummy-generator-measurements", "--category-id", str(c.pk))
        call("other user", command, "dummy-generator-measurements", "--category-id", str(c.pk), "--user-id", str(self.v.pk))
        call("rows", lambda: Measurement.objects.count())

    def test_trophies_command(self):
        call("all", command, "evaluate_trophies", "--all")
        call("forced", command, "evaluate_trophies", "--force-reevaluate")
        call("nothing", command, "evaluate_trophies")
