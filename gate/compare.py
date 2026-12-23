"""Compare old/old/new/new recordings. Keeps only differences stable on both sides."""
import difflib, json, re, sys
from collections import Counter, defaultdict

IDCOL = re.compile(r"(^|_)(id|uuid|pk|token|secret|hash|password|session_key|session_data|csrf\w*)$|[a-z](Id|Uuid|Token)$|^(code|checking_id|payment_hash|wallet|user|bolt11|payment_request|adminkey|inkey|preimage)$")
def idm(col, v):
    """row ids and random keys: keep only whether there is one"""
    return "<id>" if v not in (None, "") and IDCOL.search(str(col)) else v
TS = [(re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"), "<uuid>"), (re.compile(r"\b[0-9a-f]{32,}\b"), "<hex>"),
      (re.compile(r'(csrf\w*"? *(?:value=|:|=) *")[^"]+', re.I), r"\1<csrf>"),
      (re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d)?([.,]\d+)?(Z|[+-]\d\d:?\d\d)?"), "<time>"),
      (re.compile(r"\b1[789]\d{8}(\.\d+)?\b"), "<epoch>"), (re.compile(r"\b1[789]\d{11}\b"), "<epoch>"),
      (re.compile(r"\b\d\d:\d\d:\d\d(\.\d+)?\b"), "<clock>"),
      (re.compile(r"(/tmp|/home|/var)/[\w./+-]+"), "<path>"), (re.compile(r"\bline \d+, in "), "line N, in ")]
NOHDR = {"date", "content-length", "server-timing", "x-process-time", "etag", "set-cookie"}


def norm(s):
    if not isinstance(s, str):
        return s
    for r, x in TS:
        s = r.sub(x, s)
    return s


def flat(v, p, out):
    if isinstance(v, dict):
        if not v:
            out[p] = "{}"
        for k, x in v.items():
            flat(x if isinstance(x, (dict, list)) else idm(k, x), "%s.%s" % (p, k), out)
    elif isinstance(v, list):
        out[p + ".len"] = len(v)
        for i, x in enumerate(v):
            flat(x, "%s[%d]" % (p, i), out)
    else:
        out[p] = norm(v)


def leaves(u, schema):
    """-> {(kind, place, path): value}; text bodies are kept as line tuples"""
    o = {}
    route = re.sub(r"/[A-Za-z0-9_-]{20,}", "/#", u.get("route") or "") or re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27}|\b\d+\b", "#", u["label"])
    r = u.get("resp")
    if r:
        if "raised" in r:
            o["response", route, "raised"] = norm(r["raised"])
        else:
            o["response", route, "status"] = r["status"]
            for k, v in r["headers"].items():
                if k not in NOHDR:
                    o["response", route, "header:" + k] = norm(v)
            b = r["body"]
            if b and "t" in b:
                j = None
                if "json" in r["headers"].get("content-type", ""):
                    try:
                        j = json.loads(b["t"])
                    except Exception:
                        pass
                if j is not None:
                    f = {}
                    flat(j, "$", f)
                    for k, v in f.items():
                        o["response", route, k] = v
                else:
                    o["response", route, "text"] = (tuple(x.strip() for x in norm(b["t"]).splitlines() if x.strip()) if "html" in r["headers"].get("content-type", "") else tuple(norm(b["t"]).split("\n")))
            elif b:
                o["response", route, "binary"] = b["b"]
    for t, c in u["rows"].items():
        if c.get("skipped"):
            continue
        for op in ("add", "del"):
            o["database", t, op + ".count"] = len(c[op])
            for i, row in enumerate(sorted(({k: norm(idm(k, v)) for k, v in w.items()} for w in c[op]), key=lambda w: json.dumps(w, sort_keys=True, default=str))):
                for col, v in row.items():
                    schema[t].add(col)
                    o["database", t, "%s[%d].%s" % (op, i, col)] = norm(v)
        o["database", t, "upd.count"] = len(c["upd"])
        for i, x in enumerate(sorted(({k: norm(idm(k, v)) for k, v in w["set"].items()} for w in c["upd"]), key=lambda w: json.dumps(w, sort_keys=True, default=str))):
            for col, v in x.items():
                schema[t].add(col)
                o["database", t, "upd[%d].%s" % (i, col)] = v
    o["email", "mail", "count"] = len(u["mail"])
    for i, m in enumerate(u["mail"]):
        f = {}
        flat(m, "[%d]" % i, f)
        for k, v in f.items():
            o["email", "mail", k] = v
    o["outgoing", "mock", "calls"] = tuple(norm(json.dumps(m, sort_keys=True)) for m in u["mock"])
    return o


def gen(key):
    k, place, path = key
    return k, place, re.sub(r"\[[^\]]*\]", "[]", path)


def load(p):
    d = {}
    for l in open(p, encoding="utf8"):
        x = json.loads(l)
        d[x["test"]] = x
    return d


def align(us):
    """Common prefix of units with the same identity on all four runs."""
    n = 0
    for tup in zip(*us):
        if len({(u["kind"], re.sub(r"\d+|[0-9a-f-]{12,}", "#", u["label"]), u.get("mutation")) for u in tup}) > 1:
            break
        n += 1
    return n


MISSING = "<nothing>"


def compare(files):
    A1, A2, B1, B2 = (load(f) for f in files)
    tests = [t for t in A1 if t in A2 and t in B1 and t in B2]
    sA, sB = defaultdict(set), defaultdict(set)
    noise, cand, info = Counter(), [], Counter()
    for t in tests:
        us = [[u for u in r[t]["units"] if "rows" in u] for r in (A1, A2, B1, B2)]
        tail = [u[-1] if u and u[-1]["kind"] == "test" else None for u in us]
        body = [[u for u in x if u["kind"] != "test"] for x in us]
        n = align(body)
        info["units"] += n
        if n < len(body[0]):
            info["units_not_aligned"] += len(body[0]) - n
        quads = [tuple(b[i] for b in body) for i in range(n)]
        same_flow = all(len(b) == n for b in body) and len({r[t]["outcome"] for r in (A1, A2, B1, B2)}) == 1
        if all(tail) and same_flow:
            quads.append(tuple(tail))
        for q in quads:
            if any("skipped" in c for u in q for c in u["rows"].values()):
                info["tables_skipped"] += 1
            la, lb, lc, ld = leaves(q[0], sA), leaves(q[1], sA), leaves(q[2], sB), leaves(q[3], sB)
            for k in set(la) | set(lb) | set(lc) | set(ld):
                a, b, c, d = (x.get(k, MISSING) for x in (la, lb, lc, ld))
                if isinstance(a, tuple) and all(isinstance(x, tuple) for x in (a, b, c, d)) and k[0] != "outgoing":
                    bad = (Counter(a) - Counter(b)) + (Counter(b) - Counter(a)) + (Counter(c) - Counter(d)) + (Counter(d) - Counter(c))
                    if bad:
                        noise[k[0], k[1], "line"] += 1
                        a, c = (tuple(x for x in y if x not in bad) for y in (a, c))
                    if Counter(a) != Counter(c):
                        dl = [x for x in difflib.unified_diff(a, c, lineterm="", n=0) if not x.startswith(("---", "+++", "@@"))]
                        cand.append((k, t, q[0], "\n".join(x for x in dl if x[0] == "-")[:900], "\n".join(x for x in dl if x[0] == "+")[:900]))
                    continue
                if a != b or c != d:
                    noise[gen(k)] += 1
                elif a != c:
                    cand.append((k, t, q[0], a, c))
    groups = {}
    in_req = {(k[0], k[1]) for k, t, u, a, c in cand if u["kind"] != "test" and k[0] != "response"}
    for k, t, u, a, c in cand:
        g = gen(k)
        if g in noise:
            info["dropped_as_noise"] += 1
            continue
        if u["kind"] == "test" and (k[0], k[1]) in in_req:
            continue
        kind = k[0]
        if kind == "database":
            col = k[2].rsplit(".", 1)[-1]
            if col != "count" and (col not in sA[k[1]] or col not in sB[k[1]]) and sA[k[1]] and sB[k[1]]:
                kind = "schema"
        x = groups.setdefault((kind, k[1]), {"kind": kind, "place": k[1], "count": 0, "varied_only": True, "tests": [], "fields": Counter(), "samples": []})
        x["count"] += 1
        x["varied_only"] &= u["kind"] == "varied"
        x["fields"][g[2]] += 1
        if t not in x["tests"]:
            x["tests"].append(t)
        if x["fields"][g[2]] <= 2 and len(x["samples"]) < 12:
            x["samples"].append({"test": t, "request": u["label"], "mutation": u.get("mutation"), "input": u.get("req"), "field": k[2],
                                 "before": a if isinstance(a, (int, float, bool, type(None))) else str(a)[:900], "after": c if isinstance(c, (int, float, bool, type(None))) else str(c)[:900]})
    for x in groups.values():
        x["ntests"], x["tests"], x["fields"] = len(x["tests"]), x["tests"][:5], dict(x["fields"].most_common(12))
    out = {r: Counter(x[t]["outcome"] for t in tests) for r, x in (("old", A1), ("new", B1))}
    newly = [{"test": t, "err": (B1[t]["err"] or "")[-500:]} for t in tests if A1[t]["outcome"] == "passed" and A2[t]["outcome"] == "passed" and B1[t]["outcome"] == "failed" and B2[t]["outcome"] == "failed"]
    reached_new = sum(bool(B1[t]["reached"]) for t in tests)
    return {"tests": len(tests), "reached_new": reached_new, "info": dict(info), "outcomes": {k: dict(v) for k, v in out.items()}, "base_tests_failing_on_new": newly[:15], "n_failing": len(newly),
            "noise": {" ".join(map(str, k)): v for k, v in noise.most_common(25)}, "groups": list(groups.values())}


def api_shadow(files):
    """api-shadow's own diff engine and noise mask on the recorded (not varied) responses."""
    from api_shadow.diff import DiffOptions, Mask, diff_responses, json_type
    A1, A2, B1, B2 = (load(f) for f in files)

    def conv(u):
        r = u["resp"]
        if not r or "raised" in r:
            return None
        b, ct = r["body"], r["headers"].get("content-type", "")
        if not b:
            body = {"encoding": "empty"}
        elif "b" in b:
            body = {"encoding": "base64", "data": b["b"]}
        else:
            body = {"encoding": "text", "data": b["t"]}
            if "json" in ct:
                try:
                    body = {"encoding": "json", "data": json.loads(b["t"])}
                except Exception:
                    pass
        return {"status": r["status"], "headers": r["headers"], "body": body}

    pairs, entries = [], []
    for t in A1:
        if not (t in A2 and t in B1 and t in B2):
            continue
        us = [[u for u in r[t]["units"] if u.get("kind") == "request"] for r in (A1, A2, B1, B2)]
        for i in range(align(us)):
            x = [conv(b[i]) for b in us]
            route = us[0][i].get("route") or us[0][i]["label"]
            if None in x:
                continue
            pairs.append((t, route, us[0][i]["label"], x))
            for e, a in ((x[0], x[1]), (x[2], x[3])):
                try:
                    for f in diff_responses(e, a, DiffOptions()):
                        if f.path != "status":
                            entries.append({"path": f.path, "scope": route, "types": "any"})
                except Exception:
                    pass
    uniq = {(e["path"], e["scope"]): e for e in entries}
    mask = Mask()
    for e in uniq.values():
        try:
            mask.add(re.sub(r"\[\d+\]", "[*]", e["path"]), e["scope"], "any")
        except Exception:
            pass
    out, errs = {}, 0
    for t, route, label, x in pairs:
        try:
            fs = [f for f in diff_responses(x[0], x[2], DiffOptions(mask=mask, route=route)) if f.is_error]
        except Exception:
            errs += 1
            continue
        for f in fs:
            g = out.setdefault(route, {"count": 0, "kinds": Counter(), "sample": None})
            g["count"] += 1
            g["kinds"][f.kind] += 1
            g["sample"] = g["sample"] or {"test": t, "request": label, "finding": str(f.to_dict(compact=True))[:500]}
    return {"exchanges": len(pairs), "engine_errors": errs, "routes": {k: {**v, "kinds": dict(v["kinds"])} for k, v in out.items()}}


if __name__ == "__main__":
    print(json.dumps(compare(sys.argv[1:5]), indent=1, default=str))
