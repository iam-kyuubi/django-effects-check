"""The whole loop on a small project written here: init, an uncommitted change that does one announced and one unannounced thing, check, label, report.
Run with a Python that has django, pytest, pytest-django and time-machine."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

EFFECTS = Path(__file__).resolve().parent.parent / "effects.py"

FILES = {
    "manage.py": 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "conf.settings")\n',
    "conf/__init__.py": "",
    "conf/settings.py": '''from pathlib import Path
SHOP = (Path(__file__).resolve().parent.parent / ".env").read_text().strip()  # ignored by git
SECRET_KEY = "x"
ROOT_URLCONF = "conf.urls"
INSTALLED_APPS = ["shop"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": "db.sqlite3"}}
USE_TZ = True
''',
    "conf/urls.py": 'from django.urls import path\nfrom shop import views\nurlpatterns = [path("order/", views.order), path("item/<uuid:key>/", views.item)]\n',
    "shop/__init__.py": "",
    "shop/models.py": '''from django.db import models


class Order(models.Model):
    qty = models.IntegerField()
    total = models.IntegerField()
''',
    "shop/views.py": '''from django.conf import settings
from django.http import JsonResponse

from shop.models import Order


def item(request, key):
    return JsonResponse({"state": "ok"})


def order(request):
    qty = int(request.GET.get("qty", 1))
    if qty < 1:
        return JsonResponse({"error": "quantity"}, status=400)
    o = Order.objects.create(qty=qty, total=qty * 10)
    return JsonResponse({"shop": settings.SHOP, "total": o.total})
''',
    "shop/tests/__init__.py": "",
    ".gitignore": ".env\ndb.sqlite3\n__pycache__/\n",
}
MIGRATION = '''from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    operations = [migrations.CreateModel("Order", [("id", models.AutoField(primary_key=True)), ("qty", models.IntegerField()), ("total", models.IntegerField())])]
'''
PROBE = '''# dir: shop/tests
import pytest


@pytest.mark.django_db
def test_order(client):
    for q in ("2", "20", "0"):
        client.get("/order/?qty=" + q)


def test_item(client):
    import os, uuid
    client.get("/item/%s/" % uuid.UUID(bytes=os.getpid().to_bytes(16, "big")))  # differs between the two runs of the same code
'''


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf8", newline="\n")


def run(*cmd, cwd, want=0):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf8", errors="replace")
    print("$", " ".join(map(str, cmd[-3:])), "->", r.returncode)
    print(r.stdout[-6000:], r.stderr[-3000:])
    assert r.returncode == want, "exit %d, wanted %d" % (r.returncode, want)
    return r.stdout


def environment(folder, rounding):
    """An interpreter that sees this one's packages and its own version of a small library."""
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(folder)], check=True)
    py = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    mine = subprocess.run([str(py), "-c", "import sysconfig;print(sysconfig.get_path('purelib'))"], capture_output=True, text=True, check=True).stdout.strip()
    lib = folder / "lib_money"
    write(lib, "money.py", "def price(x):\n    return %s\n" % rounding)
    here = [p for p in sys.path if p.endswith("site-packages")]
    Path(mine, "money.pth").write_text("\n".join([str(lib), *here]) + "\n", encoding="utf8")
    return str(py)


def upgrade():
    base = Path(tempfile.mkdtemp(prefix="up "))
    old, new = environment(base / "old", "round(x)"), environment(base / "new", "int(x)")
    root = base / "project"
    for rel, text in {**FILES, "shop/migrations/__init__.py": "", "shop/migrations/0001_initial.py": MIGRATION, ".env": "s\n", "requirements.txt": "money==1\n",
                      "shop/views.py": "from django.http import JsonResponse\nfrom money import price\n\n\ndef order(request):\n    return JsonResponse({\"total\": price(9.7)})\n\n\ndef item(request, key):\n    return JsonResponse({})\n"}.items():
        write(root, rel, text)
    git = ("git", "-c", "user.name=t", "-c", "user.email=t@localhost")
    for a in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "shop")):
        run(*git, *a, cwd=root)
    write(root, "requirements.txt", "money==2\n")
    write(root, ".effects/probes/test_total.py", "def test_total(client):\n    client.get('/order/')\n")
    out = run(new, str(EFFECTS), "check", "--old-python", old, cwd=root)
    assert "body.total = 10" in out and "body.total = 9" in out, "the library's change is missing"
    assert "NOT CHECKED" not in out, out


def main():
    root = Path(tempfile.mkdtemp(prefix="shop "))  # a space in the path on purpose
    for rel, text in {**FILES, "shop/migrations/__init__.py": "", "shop/migrations/0001_initial.py": MIGRATION, ".env": "Corner shop\n"}.items():
        write(root, rel, text)
    git = ("git", "-c", "user.name=t", "-c", "user.email=t@localhost")
    for a in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "shop")):
        run(*git, *a, cwd=root)

    # the change, left uncommitted: a discount (announced) that also lets a quantity of 0 through (not announced)
    write(root, "shop/pricing.py", "def total(qty):\n    return qty * 9 if qty >= 10 else qty * 10\n")  # new, untracked
    views = root / "shop/views.py"
    views.write_text(views.read_text().replace('"state": "ok"', '"state": "gone"').replace("qty < 1", "qty < 0").replace("total=qty * 10", "total=total(qty)").replace("from shop.models import Order\n", "from shop.models import Order\nfrom shop.pricing import total\n"))

    effects = (sys.executable, str(EFFECTS))
    run(*effects, "init", cwd=root)
    assert (root / ".claude/skills/effects/SKILL.md").exists()
    write(root, ".effects/probes/test_order.py", PROBE)
    status = run(*git, "status", "--porcelain", cwd=root)
    out = run(*effects, "check", cwd=root)
    assert "status = 400" in out and "status = 200" in out, "the unannounced break is missing"
    assert "body.total = 200" in out and "body.total = 180" in out, "the announced change is missing"
    assert 'body.state = "gone"' in out, "a change behind a random id in the URL is missing"
    assert "NOT CHECKED" not in out and "NOT REACHED" not in out, out
    assert run(*git, "status", "--porcelain", cwd=root) == status, "the working tree or index changed"
    assert run(*git, "worktree", "list", cwd=root).count("\n") == 1, "a worktree was left behind"
    run(*effects, "report", cwd=root, want=2)  # no label yet
    write(root, ".effects/labels.json", json.dumps({"test_order::test_order": ["not mentioned", "A quantity of 0 is now accepted"], "test_order::test_item": ["announced", "Items are gone"]}))
    out = run(*effects, "report", cwd=root, want=1)
    assert "NOT mentioned" in out and "A quantity of 0 is now accepted" in out
    upgrade()
    print("OK")


if __name__ == "__main__":
    main()
