# dir: wger/core/tests
import copy
from unittest.mock import patch
from django.conf import settings
from django.test import TestCase, override_settings
from probe_kit import call
from wger.core.tests.base_testcase import WgerTestCase
from wger.nutrition import sync
from wger.nutrition.models import Ingredient


class Probe(TestCase):
    fixtures = WgerTestCase.fixtures

    def _go(self, source=None, testing=None):
        i = Ingredient.objects.filter(image=None).first()
        Ingredient.objects.filter(pk=i.pk).update(source_url="https://example.com/x", source_name="Open Food Facts", last_image_check=None)
        w = copy.deepcopy(settings.WGER_SETTINGS)
        if source:
            w["DOWNLOAD_INGREDIENTS_FROM"] = source
        extra = {} if testing is None else {"TESTING": testing}
        with override_settings(WGER_SETTINGS=w, **extra), patch.object(sync, "fetch_image_from_off") as off, patch.object(sync, "fetch_image_from_wger_instance") as wg:
            call("fetch", sync.fetch_ingredient_image, i.pk)
            call("calls", lambda: [off.call_count, wg.call_count])

    def test_settings_as_shipped(self):
        self._go()

    def test_off_in_tests(self):
        self._go(sync.DOWNLOAD_INGREDIENT_OFF)

    def test_wger_in_tests(self):
        self._go(sync.DOWNLOAD_INGREDIENT_WGER)

    def test_testing_flag(self):
        self._go(sync.DOWNLOAD_INGREDIENT_OFF, True)
        self._go(sync.DOWNLOAD_INGREDIENT_WGER, True)

    def test_off_in_production(self):
        self._go(sync.DOWNLOAD_INGREDIENT_OFF, False)
