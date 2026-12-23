"""Throwaway pytest plugin for the gate test. Records what each test request did:
response, changed database rows, emails, calls that reached a mock.
Env: GATE_OUT (jsonl path), GATE_TARGETS (json: [{file, ranges|null}]), GATE_VARY=1, GATE_KIND=django|sqlalchemy
"""
import base64, copy, hashlib, itertools, json, os, random, re, sqlite3, sys, threading, time, traceback

import pytest

OUT = os.environ.get("GATE_OUT")
VARY = os.environ.get("GATE_VARY") == "1"
KIND = os.environ.get("GATE_KIND", "django")
MAXROWS, MAXBODY, MAXVARY = 1500, 200_000, 6
_fh = open(OUT, "w", encoding="utf8") if OUT else None
_guard = threading.local()
cur = {"test": None, "units": [], "reached": set(), "n": 0}


# ---------- which tests reach the changed code ----------
def _watch():
    path = os.environ.get("GATE_TARGETS")
    if not path or not hasattr(sys, "monitoring"):
        return
    want = {}
    root = os.path.realpath(os.getcwd())
    with open(path) as f:
        targets = json.load(f)
    for t in targets:
        want[os.path.realpath(os.path.join(root, t["file"]))] = t["ranges"]
    mon = sys.monitoring
    mon.use_tool_id(4, "gate")

    def start(code, off):
        f = code.co_filename
        r = want.get(f, 0) if f in want else (want.get(os.path.realpath(f), 0) if f.endswith(".py") else 0)
        if r == 0 or code.co_name == "<module>":
            return mon.DISABLE
        if r is not None and not any(a <= code.co_firstlineno <= b for a, b in r):
            return mon.DISABLE
        cur["reached"].add(os.path.basename(f) + ":" + code.co_qualname)

    mon.register_callback(4, mon.events.PY_START, start)
    mon.set_events(4, mon.events.PY_START)


# ---------- determinism: same random stream for the same test on every run ----------
_rng = random.Random(0)


def _seed(name):
    name += os.environ.get("GATE_SEED", "")
    _rng.seed(name)
    random.seed(name)


def _install_seed():
    real = os.urandom
    def fake(n):
        return _rng.randbytes(n) if cur["test"] else real(n)
    os.urandom = fake
    random._urandom = fake
    import uuid
    uuid.uuid4 = lambda: uuid.UUID(bytes=fake(16), version=4)


# ---------- values ----------
def val(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v if not isinstance(v, str) else v[:5000]
    if isinstance(v, (bytes, bytearray, memoryview)):
        b = bytes(v)
        return "bytes:%d:%s" % (len(b), hashlib.sha1(b).hexdigest()[:12])
    return re.sub(r" at 0x[0-9a-f]+", "", repr(v))[:2000]


WRITE = re.compile(r"^\s*(?:INSERT(?:\s+OR\s+\w+)?\s+INTO|UPDATE|DELETE\s+FROM|REPLACE\s+INTO)\s+[\"`]?(?:(?:main|\w+)[\"`]?\.[\"`]?)?(\w+)", re.I)


class Unit:
    def __init__(self, kind, label, req=None):
        self.d = {"kind": kind, "label": label, "req": req, "resp": None, "mail": [], "mock": [], "rows": {}}
        self.before, self.readers = {}, {}

    def touch(self, table, reader):
        if table not in self.before:
            self.before[table] = snap(reader, table)
            self.readers[table] = reader

    def close(self):
        for t, b in self.before.items():
            a = snap(self.readers[t], t)
            if a is None or b is None:
                self.d["rows"][t] = {"skipped": True}
                continue
            ch = {"add": [r for k, r in a.items() if k not in b], "del": [r for k, r in b.items() if k not in a],
                  "upd": [{"key": k, "set": {c: v for c, v in a[k].items() if b[k].get(c) != v}} for k in a if k in b and a[k] != b[k]]}
            if ch["add"] or ch["del"] or ch["upd"]:
                self.d["rows"][t] = ch
        return self.d


def snap(reader, table):
    try:
        cols, rows = reader(table)
    except Exception as e:
        return None
    if len(rows) > MAXROWS:
        return None
    out = {}
    for r in rows:
        d = {c: val(v) for c, v in zip(cols, r)}
        k = d.get("id", d.get("uuid", r[0] if r else None))
        k = str(k)
        while k in out:
            k += "'"
        out[k] = d
    return out


stack = []


def on_write(sql, reader):
    if getattr(_guard, "on", False) or not cur["test"]:
        return
    m = WRITE.match(sql if isinstance(sql, str) else str(sql))
    if not m:
        return
    _guard.on = True
    try:
        for u in list(stack):
            u.touch(m.group(1), reader)
    finally:
        _guard.on = False


def finish(u):
    if u in stack:
        stack.remove(u)
    _guard.on = True
    try:
        cur["units"].append(u.close())
    finally:
        _guard.on = False


def mail(m):
    rec = {"to": [str(x) for x in (m.to or [])], "cc": list(m.cc or []), "bcc": list(m.bcc or []), "subject": str(m.subject), "body": str(m.body)[:20000],
           "alt": [str(getattr(a, "content", a[0] if isinstance(a, tuple) else a))[:20000] for a in getattr(m, "alternatives", []) or []]}
    for u in stack:
        u.d["mail"].append(rec)


# ---------- Django ----------
def _install_django():
    from django.core.mail import EmailMessage
    from django.db.backends.utils import CursorWrapper
    from django.test import client as dc

    def reader_for(db):
        def read(table):
            with db.connection.cursor() if hasattr(db.connection, "__enter__") and db.vendor != "sqlite" else _closing(db.connection.cursor()) as c:
                c.execute('SELECT * FROM "%s"' % table)
                return [x[0] for x in c.description], c.fetchall()
        return read

    import contextlib
    _closing = contextlib.closing
    for name in ("execute", "executemany"):
        real = getattr(CursorWrapper, name)
        def wrapped(self, sql, *a, _real=real, **k):
            on_write(sql, reader_for(self.db))
            return _real(self, sql, *a, **k)
        setattr(CursorWrapper, name, wrapped)

    rs = EmailMessage.send
    def send(self, *a, **k):
        mail(self)
        return rs(self, *a, **k)
    EmailMessage.send = send

    real_request = dc.Client.request

    def body_of(resp):
        h = {k.lower(): str(v) for k, v in getattr(resp, "headers", {}).items()}
        if getattr(resp, "streaming", False):
            return h, None
        return h, bytes(resp.content[:MAXBODY])

    def run(self, env, kind):
        raw = env.get("wsgi.input")
        data = b""
        if raw is not None:
            data = raw.read()
            env["wsgi.input"] = dc.FakePayload(data)
        q = env.get("QUERY_STRING", "")
        label = "%s %s" % (env.get("REQUEST_METHOD"), env.get("PATH_INFO"))
        u = Unit(kind, label, {"query": q if isinstance(q, str) else q.decode("latin1"), "body": data[:4000].decode("utf8", "replace"), "ctype": env.get("CONTENT_TYPE", "")})
        stack.append(u)
        try:
            r = real_request(self, **env)
            h, b = body_of(r)
            u.d["resp"] = {"status": r.status_code, "headers": h, "body": enc(b)}
            m = getattr(r, "resolver_match", None)
            try:
                u.d["route"] = (env.get("REQUEST_METHOD") or "") + " " + (m.route if m else env.get("PATH_INFO"))
            except Exception:
                pass
            return r, data
        except Exception as e:
            u.d["resp"] = {"raised": type(e).__name__ + ": " + str(e)[:300]}
            raise
        finally:
            finish(u)

    seen = {}

    def request(self, **env):
        if not cur["test"] or getattr(_guard, "vary", False):
            return real_request(self, **env)
        pre = copy.deepcopy(self.cookies) if VARY else None
        # base_environ values (cookies, server name) are merged inside real_request
        saved = dict(env)
        r, data = run(self, env, "request")
        if VARY:
            try:
                vary(self, saved, data, pre)
            except Exception:
                cur["units"].append({"kind": "vary-error", "label": traceback.format_exc()[-600:]})
        return r

    def vary(self, env, data, pre):
        from django.core import mail as dm
        from django.db import connection, transaction
        if not connection.in_atomic_block or connection.needs_rollback:
            return
        key = (env.get("REQUEST_METHOD"), re.sub(r"[0-9a-f-]{8,}|\d+", "#", env.get("PATH_INFO", "")))
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 6:
            return
        post, exc = copy.deepcopy(self.cookies), self.exc_info
        box = list(getattr(dm, "outbox", []))
        raise_flag, self.raise_request_exception = self.raise_request_exception, False
        _guard.vary = True
        try:
            for name, e2, d2 in mutants(env, data):
                self.cookies = copy.deepcopy(pre)
                sid = transaction.savepoint()
                e2["wsgi.input"] = dc.FakePayload(d2)
                e2["CONTENT_LENGTH"] = str(len(d2))
                try:
                    run(self, e2, "varied")
                except Exception:
                    pass
                cur["units"][-1]["mutation"] = name
                connection.needs_rollback = False
                transaction.savepoint_rollback(sid)
        finally:
            _guard.vary = False
            self.cookies, self.exc_info, self.raise_request_exception = post, exc, raise_flag
            if hasattr(dm, "outbox"):
                dm.outbox[:] = box

    dc.Client.request = request


def mutants(env, data):
    from urllib.parse import parse_qsl, urlencode
    out, ct = [], env.get("CONTENT_TYPE", "") or ""
    def alts(v):
        if isinstance(v, bool):
            return [not v, None]
        if isinstance(v, (int, float)):
            return [0, -1, v + 1, 10 ** 12]
        s = "" if v is None else str(v)
        r = ["", s + " ", "é" + s, s + "x" * 300]
        if re.fullmatch(r"-?\d+(\.\d+)?", s):
            r = ["0", "-1", str(float(s) + 0.5), ""]
        if "@" in s:
            r = [s.upper(), "a@b@" + s, ""]
        return r
    q = env.get("QUERY_STRING", "") or ""
    pairs = parse_qsl(q, keep_blank_values=True)
    for i, (k, v) in enumerate(pairs):
        for a in alts(v):
            p = list(pairs); p[i] = (k, a)
            out.append(("query %s=%r" % (k, str(a)[:20]), dict(env, QUERY_STRING=urlencode(p)), data))
        out.append(("query without " + k, dict(env, QUERY_STRING=urlencode(pairs[:i] + pairs[i + 1:])), data))
    if data and len(data) < 100_000:
        if "json" in ct:
            try:
                j = json.loads(data)
            except Exception:
                j = None
            if isinstance(j, dict):
                for k in j:
                    for a in alts(j[k]) if not isinstance(j[k], (list, dict)) else [None, []]:
                        out.append(("json %s=%r" % (k, str(a)[:20]), dict(env), json.dumps({**j, k: a}).encode()))
                    out.append(("json without " + k, dict(env), json.dumps({x: y for x, y in j.items() if x != k}).encode()))
        elif "multipart" in ct:
            parts = list(re.finditer(rb'name="([^"]+)"\r\n(?:Content-Type: [^\r]+\r\n)?\r\n(.*?)\r\n(?=--)', data, re.S))
            for m in parts:
                k, v = m.group(1).decode("utf8", "replace"), m.group(2).decode("utf8", "replace")
                for a in alts(v):
                    out.append(("form %s=%r" % (k, str(a)[:20]), dict(env), data[:m.start(2)] + str(a).encode() + data[m.end(2):]))
        elif "urlencoded" in ct:
            ps = parse_qsl(data.decode("utf8", "replace"), keep_blank_values=True)
            for i, (k, v) in enumerate(ps):
                for a in alts(v):
                    p = list(ps); p[i] = (k, a)
                    out.append(("form %s=%r" % (k, str(a)[:20]), dict(env), urlencode(p).encode()))
    random.Random(cur["test"] + str(len(cur["units"]))).shuffle(out)
    return out[:MAXVARY]


def enc(b):
    if b is None:
        return None
    try:
        return {"t": b.decode("utf8")}
    except UnicodeDecodeError:
        return {"b": hashlib.sha1(b).hexdigest(), "n": len(b)}


# ---------- FastAPI + SQLAlchemy ----------
def _install_sqlalchemy():
    import importlib
    from sqlalchemy import event
    from sqlalchemy.engine import Engine
    for lib in ("httpx", "httpx2"):  # newer Starlette test clients use httpx2
        try:
            _patch_http(importlib.import_module(lib))
        except ImportError:
            pass

    def reader_for(path):
        def read(table):
            c = sqlite3.connect("file:%s?mode=ro" % path, uri=True, timeout=1)
            try:
                x = c.execute('SELECT * FROM "%s"' % table)
                return [d[0] for d in x.description], x.fetchall()
            finally:
                c.close()
        return read

    @event.listens_for(Engine, "before_cursor_execute")
    def before(conn, cursor, statement, parameters, context, executemany):
        p = conn.engine.url.database
        if p and os.path.exists(p):
            on_write(statement, reader_for(os.path.abspath(p)))

    import smtplib
    def sm(self, from_addr, to_addrs, msg, *a, **k):
        for u in stack:
            u.d["mail"].append({"to": [str(to_addrs)], "subject": "", "body": str(msg)[:20000]})
        return {}
    smtplib.SMTP.sendmail = sm


def _patch_http(httpx):
    def is_app(client):
        t = getattr(client, "_transport", None)
        return type(t).__name__ in ("ASGITransport", "_TestClientTransport", "WSGITransport")

    def start(req):
        try:
            body = req.content
        except Exception:
            body = b""
        u = Unit("request", "%s %s" % (req.method, req.url.path), {"query": req.url.query.decode("latin1"), "body": body[:4000].decode("utf8", "replace"), "ctype": req.headers.get("content-type", "")})
        u.d["route"] = req.method + " " + req.url.path
        stack.append(u)
        return u

    def end(u, r):
        try:
            b = r.content[:MAXBODY]
        except Exception:
            b = None
        u.d["resp"] = {"status": r.status_code, "headers": {k.lower(): v for k, v in r.headers.items()}, "body": enc(b)}

    rs = httpx.Client.send
    def send(self, request, **k):
        if not cur["test"] or not is_app(self):
            return rs(self, request, **k)
        u = start(request)
        try:
            r = rs(self, request, **k)
            end(u, r)
            return r
        except Exception as e:
            u.d["resp"] = {"raised": type(e).__name__ + ": " + str(e)[:300]}
            raise
        finally:
            finish(u)
    httpx.Client.send = send

    ra = httpx.AsyncClient.send
    async def asend(self, request, **k):
        if not cur["test"] or not is_app(self):
            return await ra(self, request, **k)
        u = start(request)
        try:
            r = await ra(self, request, **k)
            end(u, r)
            return r
        except Exception as e:
            u.d["resp"] = {"raised": type(e).__name__ + ": " + str(e)[:300]}
            raise
        finally:
            finish(u)
    httpx.AsyncClient.send = asend


def _install_unittest():
    """A TestCase rolls its database back inside pytest's call phase, so close the unit right after the test method."""
    import unittest
    real = unittest.TestCase._callTestMethod
    def call(self, method):
        try:
            return real(self, method)
        finally:
            for u in [x for x in stack if x.d["kind"] == "test"]:
                finish(u)
    unittest.TestCase._callTestMethod = call


def _install_mock():
    from unittest import mock
    real = mock.CallableMixin._mock_call
    def call(self, *a, **k):
        if stack and cur["test"]:
            try:
                name = self._extract_mock_name()
                rec = {"name": str(name), "args": [val(x) for x in a], "kw": {x: val(y) for x, y in k.items()}}
                for u in stack:
                    if len(u.d["mock"]) < 60:
                        u.d["mock"].append(rec)
            except Exception:
                pass
        return real(self, *a, **k)
    mock.CallableMixin._mock_call = call


def pytest_configure(config):
    if not OUT:
        return
    _install_seed()
    _install_mock()
    _install_unittest()
    _watch()
    (_install_django if KIND == "django" else _install_sqlalchemy)()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    if not OUT:
        yield
        return
    cur.update(test=item.nodeid, units=[], reached=set(), t=time.time(), outcome=None, err=None)
    if hasattr(sys, "monitoring"):
        try:
            sys.monitoring.restart_events()
        except Exception:
            pass
    _seed(item.nodeid)
    del stack[:]
    yield
    t, cur["test"] = cur["test"], None
    _fh.write(json.dumps({"test": t, "outcome": cur["outcome"], "err": cur["err"], "reached": sorted(cur["reached"]), "secs": round(time.time() - cur["t"], 3), "units": cur["units"]}, default=str) + "\n")
    _fh.flush()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    if not OUT:
        yield
        return
    u = Unit("test", "whole test")
    stack.append(u)
    yield
    # rows are still there: the test's transaction rolls back in teardown
    if u in stack:
        try:
            finish(u)
        except Exception as e:
            cur["units"].append({"kind": "test-error", "label": repr(e)})


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    r = (yield).get_result()
    if OUT and (call.when == "call" or r.outcome != "passed"):
        cur["outcome"] = r.outcome
        if r.outcome == "failed":
            cur["err"] = str(r.longrepr)[-700:]
