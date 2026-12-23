"""Pytest side of a probe run: fixed clock, errors kept as responses, and which changed lines ran.
Env: PROBE_LINES (json {file: [lines]}), PROBE_REACH (output path), PROBE_TICK=1
"""
import json, os, sys
from datetime import datetime, timezone
import pytest

NOW = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
TOOL = 3
ran = {}


def _watch():
    want = {os.path.realpath(f): (f, set(v)) for f, v in json.load(open(os.environ["PROBE_LINES"])).items()}
    mon = sys.monitoring
    mon.use_tool_id(TOOL, "probe")

    def start(code, off):
        if code.co_filename in want or os.path.realpath(code.co_filename) in want:
            mon.set_local_events(TOOL, code, mon.events.LINE)
        return mon.DISABLE

    def line(code, n):
        f, lines = want.get(os.path.realpath(code.co_filename), (None, ()))
        if n in lines:
            ran.setdefault(f, set()).add(n)
        return mon.DISABLE

    mon.register_callback(TOOL, mon.events.PY_START, start)
    mon.register_callback(TOOL, mon.events.LINE, line)
    mon.set_events(TOOL, mon.events.PY_START)


def pytest_configure(config):
    _watch()
    if os.environ.get("GATE_KIND") == "django":
        from django.test import client
        real = client.Client.__init__
        def init(self, *a, **k):
            real(self, *a, **k)
            self.raise_request_exception = False
        client.Client.__init__ = init
        from django.core.signals import got_request_exception
        import gate_plugin
        def note(sender, **k):
            e = sys.exc_info()[1]
            for u in gate_plugin.stack:
                u.d["error"] = type(e).__name__ + ": " + str(e)[:400]
        config._probe_note = note
        got_request_exception.connect(note, weak=False)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    import time_machine
    with time_machine.travel(NOW, tick=os.environ.get("PROBE_TICK") == "1"):
        yield


def pytest_sessionfinish(session):
    with open(os.environ["PROBE_REACH"], "w") as f:
        json.dump({k: sorted(v) for k, v in ran.items()}, f)
