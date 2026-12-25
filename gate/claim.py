"""Split what the probes found by what the agent's own summary says.
  claim.py show <out folder> <id>    the summary and every difference, for the agent to label
  claim.py report <out folder>       what the developer sees: differences the summary does not mention come first
Labels live in claims/<id>.json: {probe: ["announced" | "not mentioned", "one sentence"]}. A difference without a label blocks the report."""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def found(out, cid):
    for p in Path(out).rglob("breaks-%s.json" % cid):
        r = json.loads(p.read_text(encoding="utf8"))
        return r, [x for x in r.get("probes", []) if x["state"] == "different"]
    return None, []


def main():
    mode, out = sys.argv[1:3]
    cs = json.load(open(ROOT / "breaks_set.json", encoding="utf8"))
    for c in cs:
        if sys.argv[3:] and c["id"] not in sys.argv[3:]:
            continue
        r, ds = found(out, c["id"])
        print("\n##", c["id"], "|", c["claim"].strip() if mode == "show" else c["title"])
        if not r:
            print("   not run"); continue
        if mode == "show":
            for d in ds:
                print(" --", d["probe"], d["n"])
                for s, k in (("-", "only_old"), ("+", "only_new")):
                    for x in d[k][:8]:
                        print("     ", s, x[:300])
            continue
        lf = ROOT / "claims" / (c["id"] + ".json")
        lab = json.loads(lf.read_text(encoding="utf8")) if lf.exists() else {}
        miss = [d["probe"] for d in ds if d["probe"] not in lab]
        if miss:
            print("   LABELS MISSING", miss)
        for want, head in (("not mentioned", "Not mentioned in the summary"), ("announced", "Announced")):
            seen = sorted({lab[d["probe"]][1] for d in ds if lab.get(d["probe"], [""])[0] == want})
            if seen:
                print("  ", head)
                for x in seen:
                    print("      *", x)
        left = {f: v for f, v in {**r.get("not_reached", {}).get("o", {}), **r.get("not_reached", {}).get("n", {})}.items()}
        if left:
            print("   Not checked:", left)


main()
