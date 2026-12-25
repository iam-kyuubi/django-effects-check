# dir: src/documents/tests
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from documents.tests.utils import DirectoriesMixin
from paperless.models import ApplicationConfiguration

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000" "1f15c4890000000d49444154789c6300010000000500010d0a2db40000000049454e44ae426082")
NS = 'xmlns="http://www.w3.org/2000/svg"'
SVG = {
    "plain": '<svg %s viewBox="0 0 10 10"><path d="M0 0h10v10z" fill="#000"/></svg>' % NS,
    "version": '<?xml version="1.0" encoding="UTF-8"?><svg %s version="1.1" id="a" x="0px" y="0px" xml:space="preserve"><g opacity="0.5"><rect width="1" height="1"/></g></svg>' % NS,
    "style": '<svg %s><defs><style>.a{fill:red}</style></defs><path class="a" d="M0 0"/></svg>' % NS,
    "inkscape": '<svg %s xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" sodipodi:docname="x.svg"><sodipodi:namedview/><path d="M0 0"/></svg>' % NS,
    "metadata": '<svg %s><metadata>m</metadata><mask id="m"><rect width="1" height="1"/></mask><pattern id="p"/><symbol id="s"/><image href="a.png"/></svg>' % NS,
    "comment": '<?xml version="1.0"?><!-- Generator --><svg %s><!-- c --><path d="M0 0"/></svg>' % NS,
    "gradient": '<svg %s><linearGradient id="g" x1="0" y1="0" x2="1" y2="1" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="red"/></linearGradient><clipPath id="c"/></svg>' % NS,
    "script": '<svg %s><script>alert(1)</script></svg>' % NS,
    "onload": '<svg %s onload="alert(1)"/>' % NS,
    "jslink": '<svg %s xmlns:xlink="http://www.w3.org/1999/xlink"><use xlink:href="javascript:alert(1)"/></svg>' % NS,
    "broken": '<svg %s><path' % NS,
}


class Probe(DirectoriesMixin, TestCase):
    def _admin(self):
        c = APIClient()
        c.force_authenticate(User.objects.create_superuser("boss", "b@example.com", "pw"))
        ApplicationConfiguration.objects.get_or_create(pk=1)
        return c

    def _upload(self, name, data, ctype):
        c = self._admin()
        c.patch("/api/config/1/", {"app_logo": SimpleUploadedFile(name, data, content_type=ctype)}, format="multipart")
        conf = c.get("/api/config/1/").json() if hasattr(c, "get") else {}
        logo = (conf or {}).get("app_logo") or ""
        if logo:
            path = logo[logo.index("/logo"):]
            anon = APIClient()
            anon.get(path)
            self.client.get(path)
            c.get(path)
        c.patch("/api/config/1/", {"app_title": "T"}, format="json")

    def test_png(self):
        self._upload("logo.png", PNG, "image/png")

    def test_missing(self):
        self._admin()
        for p in ("/logo/", "/logo", "/logo/nope.png", "/logo/../../etc/passwd"):
            APIClient().get(p)


def _make(name, text):
    def test(self):
        self._upload(name + ".svg", text.encode(), "image/svg+xml")
    return test


for _n, _t in SVG.items():
    setattr(Probe, "test_svg_" + _n, _make(_n, _t))
