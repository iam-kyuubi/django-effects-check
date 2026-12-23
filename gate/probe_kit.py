"""What a probe file may use: call(label, fn, ...) runs fn, records what it returned or raised and what it did, and never fails the probe."""
import json, re
import gate_plugin as g


def plain(v, depth=0):
    if v is None or isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, str):
        return v[:200_000]
    if depth < 6 and isinstance(v, dict):
        return {str(plain(k, depth + 1)): plain(x, depth + 1) for k, x in v.items()}
    if depth < 6 and isinstance(v, (list, tuple)):
        return [plain(x, depth + 1) for x in v]
    if depth < 6 and isinstance(v, (set, frozenset)):
        return sorted((plain(x, depth + 1) for x in v), key=repr)
    if hasattr(v, "_meta") and hasattr(v, "pk"):
        return "%s pk=%s" % (type(v).__name__, v.pk)
    if hasattr(v, "status_code"):
        return "response %s" % v.status_code
    if hasattr(v, "model_dump"):
        return plain(json.loads(json.dumps(v.model_dump(), default=str)), depth + 1)
    return re.sub(r" at 0x[0-9a-fA-F]+", "", repr(v))[:2000]


def _done(u, out):
    u.d["out"] = out
    g.finish(u)


def call(label, fn, *a, **k):
    u = g.Unit("call", label)
    g.stack.append(u)
    try:
        r = fn(*a, **k)
    except Exception as e:
        _done(u, {"raised": type(e).__name__ + ": " + str(e)[:600]})
        return None
    _done(u, {"returned": plain(r)})
    return r


async def acall(label, fn, *a, **k):
    import asyncio
    u = g.Unit("call", label)
    g.stack.append(u)
    try:
        r = await fn(*a, **k)
    except (Exception, asyncio.CancelledError) as e:
        _done(u, {"raised": type(e).__name__ + ": " + str(e)[:600]})
        return None
    _done(u, {"returned": plain(r)})
    return r
