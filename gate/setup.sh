set -euxo pipefail
PROBE_SET=${PROBE_SET:-dev_set.json}
app=$1; mkdir -p /tmp/src
get(){ git clone -q --no-checkout https://github.com/$1 /tmp/src/$app; cd /tmp/src/$app
  if [ -n "${CAND_HEAD:-}" ]; then git checkout -q $CAND_HEAD; return; fi
  git checkout -q $(python3 -c "import json;print([c['head'] for c in ([] if '$PROBE_SET'=='dev_set.json' else json.load(open('$GITHUB_WORKSPACE/$PROBE_SET')))+json.load(open('$GITHUB_WORKSPACE/changes.json'))+json.load(open('$GITHUB_WORKSPACE/round1/changes.json')) if c['app']=='$app'][0])"); }
V(){ uv venv -q --python $1 /tmp/env; export VIRTUAL_ENV=/tmp/env; }
I(){ uv pip install -q "$@"; }
apt(){ sudo apt-get update -qq; sudo apt-get install -y -qq "$@" >/dev/null; }
# one old version at a time (breaks.yml): projects changed how they install over the two years
deps(){ # deps <env folder>, run inside the checkout
 case $app in recipes|mealie|lnbits|paperless-ngx|django-allauth|django-helpdesk) py=3.12;; *) py=3.13;; esac
 r=$(grep -oP 'requires-python *= *"[>=~ ]*\K3\.[0-9]+' pyproject.toml 2>/dev/null | head -1 || true)
 if [ -n "$r" ] && [ ${r#3.} -gt ${py#3.} ]; then py=$r; fi
 uv venv -q --python $py $1; export VIRTUAL_ENV=$1
 case $app in
  linkding) if [ -f uv.lock ]; then uv sync -q --active --no-install-package uwsgi; else grep -hivE '^ *uwsgi' requirements.txt > /tmp/r.txt; I -r /tmp/r.txt; I -r requirements.dev.txt; fi;;
  django-helpdesk) I -e . ; I ".[teams]" || true; for f in requirements*.txt; do if [ -f $f ]; then I -r $f || true; fi; done; uv sync -q --active --inexact --all-extras --all-groups || true; I nh3 bleach freezegun factory-boy || true;;
  wagtail) I -e '.[testing]';;
  pretix) I -e '.[dev]';;
  django-allauth) I -e '.[headless,headless-spec,idp-oidc,mfa,openid,saml,steam,socialaccount]'; if [ -f requirements-dev.txt ]; then I -r requirements-dev.txt || true; fi; I pytest-asyncio Pillow django-ninja djangorestframework || true;;
  paperless-ngx) UV_FROZEN=1 uv sync -q --active --group testing || UV_FROZEN=1 uv sync -q --active --group dev;;
  *) if [ -f uv.lock ]; then UV_FROZEN=1 uv sync -q --active --all-extras --group dev || UV_FROZEN=1 uv sync -q --active --group dev || UV_FROZEN=1 uv sync -q --active
     elif [ -f poetry.lock ]; then uvx poetry@1.8.5 install -q --with dev || uvx poetry@1.8.5 install -q
     else I -r requirements.txt; for f in requirements-dev.txt requirements.development.txt; do if [ -f $f ]; then I -r $f || true; fi; done; fi;;
 esac
 I pytest pytest-django pytest-asyncio tblib time-machine; I api-shadow --no-deps
}
old(){
 get $(python3 -c "import json;print(json.load(open('$GITHUB_WORKSPACE/repos.json'))['$app'])")
 case $app in healthchecks) apt libcurl4-openssl-dev libssl-dev;; recipes|mealie|django-allauth) apt libsasl2-dev libldap2-dev libssl-dev libxml2-dev libxmlsec1-dev libxslt-dev pkg-config;; pretix) apt gettext libmemcached-dev;; paperless-ngx) apt libmagic1 gettext poppler-utils libzbar0 imagemagick;; bugsink) git clone -q --depth 1 https://github.com/bugsink/event-samples /tmp/event-samples;; esac
 deps /tmp/env
 # the later fix may need packages the change did not have; it gets its own environment, for the proof run only
 if [ -n "${CAND_FIX:-}" ] && ! git diff --quiet $CAND_HEAD $CAND_FIX -- pyproject.toml uv.lock poetry.lock 'requirements*.txt'; then
  git checkout -q -f $CAND_FIX; deps /tmp/env-fix; git checkout -q -f $CAND_HEAD
 fi
}
if [ -n "${CAND_HEAD:-}" ]; then old; exit 0; fi
case $app in
 healthchecks) get healthchecks/healthchecks; apt libcurl4-openssl-dev libssl-dev; V 3.14; I -r requirements.txt -r requirements-dev.txt pytest-django;;
 linkding) get sissbruecker/linkding; V $([ "$PROBE_SET" = v3_set.json ] && echo 3.13 || echo 3.15); uv sync -q --active --no-install-package uwsgi;;
 babybuddy) get babybuddy/babybuddy; V 3.13; I -r requirements.txt pytest pytest-django tblib;;
 bugsink) get bugsink/bugsink; V 3.14; I -r requirements.txt -r requirements.development.txt pytest pytest-django; git clone -q --depth 1 https://github.com/bugsink/event-samples /tmp/event-samples;;
 wger) get wger-project/wger; V 3.14; uv sync -q --active --frozen --group dev; I pytest-django;;
 recipes) get TandoorRecipes/recipes; apt libsasl2-dev libldap2-dev libssl-dev libxml2-dev libxmlsec1-dev libxmlsec1-dev libssl-dev libxslt-dev pkg-config; V 3.12; I -r requirements.txt pytest-django;;
 django-helpdesk) get django-helpdesk/django-helpdesk; V 3.13; uv sync -q --active --all-extras --all-groups || I -e .; I pytest-django;;
 mealie) get mealie-recipes/mealie; apt libsasl2-dev libldap2-dev libssl-dev; V "$(grep -oP 'python *= *"\K[0-9.]+' mise.toml | head -1)"; UV_FROZEN=1 uv sync -q --active --group dev;;
 lnbits) get lnbits/lnbits; V 3.12; UV_FROZEN=1 uv sync -q --active --group dev || UV_FROZEN=1 uv sync -q --active;;
esac
I api-shadow --no-deps; I pytest time-machine
