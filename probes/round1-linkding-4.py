# dir: bookmarks/tests
from django.test import TestCase
from bookmarks.tests.helpers import BookmarkFactoryMixin


class Probe(TestCase, BookmarkFactoryMixin):
    def _read(self, css):
        user = self.get_or_create_test_user()
        self.client.force_login(user)
        user.profile.custom_css = css
        user.profile.save()
        asset = self.setup_asset(self.setup_bookmark(), file="probe.html")
        self.setup_asset_file(asset, "<p>hello</p>")
        self.client.get(f"/assets/{asset.id}/read")
        self.client.get("/bookmarks")

    def test_with_css(self):
        self._read("body { color: red; }")

    def test_without_css(self):
        self._read("")
