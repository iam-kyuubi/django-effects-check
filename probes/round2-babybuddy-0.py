# dir: babybuddy/tests
from datetime import datetime
from django.test import TestCase, override_settings
from django.utils import formats, translation
from probe_kit import call


@override_settings(FORMAT_MODULE_PATH=["babybuddy.formats_24", "babybuddy.formats"])
class Probe(TestCase):
    def _look(self, lang):
        formats.reset_format_cache()
        d = datetime(2026, 3, 4, 15, 30)
        with translation.override(lang):
            for f in ("DATETIME_FORMAT", "SHORT_DATETIME_FORMAT", "TIME_FORMAT", "SHORT_MONTH_DAY_FORMAT", "DATE_FORMAT"):
                call(f, formats.date_format, d, f)
            for v in ("03/04/2026 15:30", "2026-03-04 15:30", "04/03/2026"):
                call("read " + v, lambda: self._parse(v))
        formats.reset_format_cache()

    def _parse(self, v):
        from django import forms
        return forms.DateTimeField(localize=True).to_python(v)

    def test_english(self):
        self._look("en-us")

    def test_british(self):
        self._look("en-gb")

    def test_german(self):
        self._look("de")
