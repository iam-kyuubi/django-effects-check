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
old(){
 R=$(python3 -c "import json;print(json.load(open('$GITHUB_WORKSPACE/repos.json'))['$app'])"); get $R
 pg="pytest pytest-django pytest-asyncio"
 case $app in healthchecks) apt libcurl4-openssl-dev libssl-dev;; recipes|mealie) apt libsasl2-dev libldap2-dev libssl-dev libxml2-dev libxmlsec1-dev libxslt-dev pkg-config;; esac
 case $app in recipes|mealie|lnbits) py=3.12;; *) py=3.13;; esac
 r=$(grep -oP 'requires-python *= *"[>=~]*\K3\.[0-9]+' pyproject.toml 2>/dev/null | head -1 || true)
 [ -n "$r" ] && [ ${r#3.} -gt ${py#3.} ] && py=$r
 V $py
 if [ $app = linkding ] && [ -f uv.lock ]; then uv sync -q --active --no-install-package uwsgi
 elif [ $app = linkding ]; then grep -hivE '^ *uwsgi' requirements.txt > /tmp/r.txt; I -r /tmp/r.txt; I -r requirements.dev.txt
 elif [ -f uv.lock ]; then UV_FROZEN=1 uv sync -q --active --group dev || UV_FROZEN=1 uv sync -q --active --all-extras
 elif [ $app = django-helpdesk ]; then uv sync -q --active --all-extras --all-groups || { I -r requirements.txt; I -r requirements-testing.txt; I -e .; }
 elif [ -f poetry.lock ]; then uvx poetry@1.8.5 --version >/dev/null; POETRY_VIRTUALENVS_CREATE=false uvx poetry@1.8.5 install -q --with dev || uvx poetry@1.8.5 install -q
 else I -r requirements.txt; for f in requirements-dev.txt requirements.development.txt; do [ -f $f ] && I -r $f || true; done; fi
 [ $app = bugsink ] && git clone -q --depth 1 https://github.com/bugsink/event-samples /tmp/event-samples
 [ $app = babybuddy ] && I tblib
 I $pg; I api-shadow --no-deps; I pytest time-machine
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
