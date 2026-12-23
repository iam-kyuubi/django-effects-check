# dir: bookmarks/tests
from django.test import TestCase
from bookmarks.tests.helpers import BookmarkFactoryMixin


class Probe(TestCase, BookmarkFactoryMixin):
    def test_pages(self):
        self.client.force_login(self.get_or_create_test_user())
        self.setup_bookmark()
        self.client.get("/bookmarks")
        self.client.get("/tags")
