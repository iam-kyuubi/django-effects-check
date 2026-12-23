"""Development set for version three, built from what rounds one and two missed.

miss:   the title says fix, the authors added tests for it, and our runs showed nothing related to it.
quiet:  the change should not alter behaviour. A good tool says nothing here.
Probes must be written from the non-test diff only. The authors' tests are used afterwards, to check the change is real.
"""
import json
MISS = {"round1": ["babybuddy-0", "babybuddy-1", "babybuddy-2", "babybuddy-3", "healthchecks-0", "healthchecks-1", "healthchecks-3",
                   "linkding-4", "lnbits-2", "mealie-3", "mealie-4"],
        "round2": ["babybuddy-0", "babybuddy-3", "django-helpdesk-0", "django-helpdesk-2", "django-helpdesk-3", "wger-3"]}
QUIET = {"round1": ["bugsink-2", "healthchecks-2"],
         "round2": ["healthchecks-0", "healthchecks-1", "healthchecks-2", "healthchecks-3", "healthchecks-4", "django-helpdesk-4"]}
out = []
for kind, group in (("miss", MISS), ("quiet", QUIET)):
    for rnd, names in group.items():
        cs = json.load(open("round1/changes.json" if rnd == "round1" else "changes.json", encoding="utf8"))
        for n in names:
            app, i = n.rsplit("-", 1)
            c = [c for c in cs if c["app"] == app][int(i)]
            out.append({"kind": kind, "round": rnd, "name": n, **c})
json.dump(out, open("dev_set.json", "w", encoding="utf8"), indent=1, ensure_ascii=False)
print(len(out), sum(x["kind"] == "miss" for x in out)); [print(x["kind"], x["round"], x["name"], x["head"][:7], x["title"][:70]) for x in out]
