# dir: bookmarks/tests
from unittest import mock
from django.test import TestCase, override_settings
from huey.contrib.djhuey import HUEY as huey
from bookmarks.models import BookmarkAsset
from bookmarks.services import tasks
from bookmarks.tests.helpers import BookmarkFactoryMixin
from probe_kit import call


def _done(asset):
    if "bad" in asset.bookmark.url:
        asset.status = BookmarkAsset.STATUS_FAILURE
        asset.save()
        raise RuntimeError("snapshot failed")
    asset.status = BookmarkAsset.STATUS_COMPLETE
    asset.save()


@override_settings(LD_ENABLE_SNAPSHOTS=True, LD_DISABLE_BACKGROUND_TASKS=False)
class Probe(TestCase, BookmarkFactoryMixin):
    def setUp(self):
        huey.immediate = True
        self.addCleanup(setattr, huey, "immediate", False)
        self.get_or_create_test_user()

    def _state(self):
        return list(BookmarkAsset.objects.order_by("id").values_list("status", flat=True))

    def _run(self, fn, *a):
        with mock.patch("bookmarks.services.assets.create_snapshot", side_effect=_done) as m:
            call("run", fn, *a)
            call("after", lambda: [self._state(), m.call_count])
            call("periodic", tasks._schedule_html_snapshots_task)
            call("after periodic", lambda: [self._state(), m.call_count])

    def test_one(self):
        self._run(tasks.create_html_snapshot, self.setup_bookmark())

    def test_many(self):
        self._run(tasks.create_html_snapshots, [self.setup_bookmark(url="https://example.com/%d" % i) for i in range(7)])

    def test_failure(self):
        self._run(tasks.create_html_snapshots, [self.setup_bookmark(url="https://example.com/bad"), self.setup_bookmark(url="https://example.com/ok")])

    @override_settings(LD_ENABLE_SNAPSHOTS=False)
    def test_off(self):
        self._run(tasks.create_html_snapshot, self.setup_bookmark())
