"""Round two: compare changed database rows only (Django). Rows are compared as sets, not by position."""
import json, re, sys
from collections import Counter, defaultdict

from compare import TS, align, load, norm

# keys and secrets: keep only whether there is a value
KEY = re.compile(r"(^|_)(id|uuid|pk|token|secret|hash|password)$", re.I)
DT = re.compile(r"datetime\.(datetime|time)\([^)]*\)(, tzinfo=[^)]*\)+)?")
RAND = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)[A-Za-z0-9_-]{16,}$")
# bookkeeping that Django itself writes
SKIP = {"django_session", "django_content_type", "auth_permission", "django_migrations", "django_admin_log", "sqlite_sequence"}


def cell(col, v):
    if v in (None, ""):
        return v
    if KEY.search(col):
        return "<id>"
    v = DT.sub("<time>", v) if isinstance(v, str) else v
    v = norm(v)
    return "<random>" if isinstance(v, str) and RAND.match(v) else v


def rows(u, table):
    c = u["rows"].get(table)
    if not c:
        return {"add": [], "del": [], "upd": []}
    if c.get("skipped"):
        return None
    f = lambda d: {k: cell(k, v) for k, v in d.items()}
    return {"add": [f(r) for r in c["add"]], "del": [f(r) for r in c["del"]], "upd": [f(r["set"]) for r in c["upd"]]}


def bag(rs, drop=()):
    return Counter(json.dumps({k: v for k, v in r.items() if k not in drop}, sort_keys=True, default=str) for r in rs)


def column(rs, k):
    return Counter(json.dumps(r[k], default=str) for r in rs if k in r)


def compare(files):
    R = [load(f) for f in files]  # old, old, new, new
    tests = [t for t in R[0] if all(t in r for r in R)]
    info, groups, columns = Counter(), {}, [defaultdict(set), defaultdict(set)]
    found = []
    for t in tests:
        us = [[u for u in r[t]["units"] if "rows" in u] for r in R]
        body = [[u for u in x if u["kind"] != "test"] for x in us]
        tail = [x[-1] if x and x[-1]["kind"] == "test" else None for x in us]
        n = align(body)
        info["units"] += n
        info["units_not_aligned"] += len(body[0]) - n
        quads = [tuple(b[i] for b in body) for i in range(n)]
        if all(tail) and all(len(b) == n for b in body) and len({r[t]["outcome"] for r in R}) == 1:
            quads.append(tuple(tail))
        for q in quads:
            for table in {x for u in q for x in u["rows"]} - SKIP:
                x = [rows(u, table) for u in q]
                if None in x:
                    info["tables_skipped"] += 1
                    continue
                for side in (0, 1):
                    for y in x[2 * side:2 * side + 2]:
                        for r in y["add"] + y["del"]:
                            columns[side][table] |= set(r)
                for op in ("add", "del", "upd"):
                    rs = [y[op] for y in x]
                    if len(rs[0]) != len(rs[1]) or len(rs[2]) != len(rs[3]):
                        info["unstable_row_count"] += 1
                        continue
                    cols = {k for y in rs for r in y for k in r}
                    noisy = {k for k in cols if column(rs[0], k) != column(rs[1], k) or column(rs[2], k) != column(rs[3], k)}
                    info["noisy_columns"] += len(noisy)
                    if bag(rs[0], noisy) != bag(rs[1], noisy) or bag(rs[2], noisy) != bag(rs[3], noisy):
                        info["unstable_rows"] += 1
                        continue
                    found.append((t, q[0], table, op, rs, noisy))
    for t, u, table, op, rs, noisy in found:
        a, b = columns[0][table], columns[1][table]
        extra = (a ^ b) if a and b else set()  # a column that exists on one side only is a schema change, not an effect
        x, y = bag(rs[0], noisy | extra), bag(rs[2], noisy | extra)
        if op == "upd":
            x.pop("{}", None); y.pop("{}", None)
        if x == y:
            continue
        g = groups.setdefault(table, {"kind": "database", "place": table, "count": 0, "varied_only": True, "tests": [], "ops": Counter(), "samples": []})
        g["count"] += 1
        g["ops"][op] += 1
        g["varied_only"] &= u["kind"] == "varied"
        if t not in g["tests"]:
            g["tests"].append(t)
        if len(g["samples"]) < 10:
            g["samples"].append({"test": t, "request": u["label"], "mutation": u.get("mutation"), "input": u.get("req"), "op": op,
                                 "only_old": [[k[:900], v] for k, v in (x - y).items()][:5], "only_new": [[k[:900], v] for k, v in (y - x).items()][:5]})
    for g in groups.values():
        g["ntests"], g["tests"], g["ops"] = len(g["tests"]), g["tests"][:5], dict(g["ops"])
    out = {n: dict(Counter(r[t]["outcome"] for t in tests)) for n, r in (("old", R[0]), ("new", R[2]))}
    ok = lambda r, t: r[t]["outcome"] == "passed"
    failing = [{"test": t, "err": (R[2][t]["err"] or "")[-500:]} for t in tests if ok(R[0], t) and ok(R[1], t) and not ok(R[2], t) and not ok(R[3], t)]
    return {"tests": len(tests), "reached_new": sum(bool(R[2][t]["reached"]) for t in tests), "info": dict(info), "outcomes": out,
            "base_tests_failing_on_new": failing[:15], "n_failing": len(failing), "groups": list(groups.values())}


if __name__ == "__main__":
    print(json.dumps(compare(sys.argv[1:5]), indent=1, default=str))
