# dir: hc/api/tests
import os
import runpy
from unittest import TestCase
from unittest.mock import patch
from django.conf import settings
from probe_kit import call


class Probe(TestCase):
    def _load(self, **env):
        with patch.dict(os.environ, env):
            g = runpy.run_path(os.path.join(str(settings.BASE_DIR), "docker", "gunicorn.conf.py"))
        return {k: v for k, v in g.items() if not k.startswith("__") and not callable(v)}

    def test_config(self):
        call("plain", self._load)
        call("options", self._load, GUNICORN_WORKERS="2", GUNICORN_PORT="9000", LISTEN_IPV6="1", GUNICORN_DISABLE_LOGGING="1")

    def test_accepted_by_gunicorn(self):
        def names():
            from gunicorn.config import Config
            c = Config()
            out = {}
            for k, v in self._load().items():
                if k in c.settings:
                    c.set(k, v)
                    out[k] = c.settings[k].get()
            return out
        call("gunicorn", names)
