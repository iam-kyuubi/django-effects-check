# dir: bookmarks/tests
from django.test import TestCase
from bookmarks.tests.helpers import BookmarkFactoryMixin


class Probe(TestCase, BookmarkFactoryMixin):
    def test_tags_page(self):
        self.client.force_login(self.get_or_create_test_user())
        self.setup_bookmark(tags=[self.setup_tag(name="red"), self.setup_tag(name="a b&c")])
        self.client.get("/tags")
        self.client.get("/tags?search=red")
        self.client.get("/bookmarks?q=%23red")

    def test_no_tags(self):
        self.client.force_login(self.get_or_create_test_user())
        self.client.get("/tags")
