# dir: tests/integration_tests/user_recipe_tests
import json
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from mealie.core import exceptions
from mealie.lang.providers import get_locale_provider
from mealie.services.recipe.recipe_data_service import RecipeDataService
from mealie.services.scraper import recipe_scraper, scraper_strategies
from probe_kit import acall


@pytest.fixture
def mocker():
    """These projects ship no pytest-mock."""
    from unittest import mock
    started = []

    def start(p):
        started.append(p)
        return p.start()

    class Patch:
        def __call__(self, *a, **k):
            return start(mock.patch(*a, **k))

        def object(self, *a, **k):
            return start(mock.patch.object(*a, **k))

    class Mocker:
        patch = Patch()

    yield Mocker()
    for p in reversed(started):
        p.stop()


def _ld(name, image=None):
    d = {"@context": "https://schema.org", "@type": "Recipe", "name": name, "recipeIngredient": ["1 cup rice"], "recipeInstructions": [{"@type": "HowToStep", "text": "Cook"}], "keywords": "quick", "recipeCategory": "Dinner"}
    if image is not None:
        d["image"] = image
    return d


def _html(d):
    return '<html><head><script type="application/ld+json">%s</script></head><body></body></html>' % json.dumps(d)


def _quiet(mocker):
    mocker.patch.object(RecipeDataService, "scrape_image", AsyncMock(return_value="x"))


def test_json(api_client, unique_user, mocker):
    _quiet(mocker)
    h = unique_user.token
    n = "Rice " + uuid4().hex[:6]
    r = api_client.post("/api/recipes/create/html-or-json", json={"data": json.dumps(_ld(n)), "includeTags": True, "includeCategories": True}, headers=h)
    api_client.get(f"/api/recipes/{r.json()}", headers=h)


def test_html_with_image(api_client, unique_user, mocker):
    _quiet(mocker)
    h = unique_user.token
    r = api_client.post("/api/recipes/create/html-or-json", json={"data": _html(_ld("Stew " + uuid4().hex[:6], ["https://example.com/a.jpg"])), "url": "https://example.com/stew"}, headers=h)
    api_client.get(f"/api/recipes/{r.json()}", headers=h)


def test_no_recipe(api_client, unique_user, mocker):
    _quiet(mocker)
    h = unique_user.token
    api_client.post("/api/recipes/create/html-or-json", json={"data": "<html><body>nothing</body></html>"}, headers=h)


def test_url(api_client, unique_user, mocker):
    _quiet(mocker)
    h = unique_user.token
    mocker.patch.object(recipe_scraper, "safe_scrape_html", AsyncMock(return_value=_html(_ld("Url " + uuid4().hex[:6], "https://example.com/a.jpg"))))
    r = api_client.post("/api/recipes/create/url", json={"url": "https://example.com/u"}, headers=h)
    api_client.get(f"/api/recipes/{r.json()}", headers=h)
    mocker.patch.object(recipe_scraper, "safe_scrape_html", AsyncMock(return_value=""))
    api_client.post("/api/recipes/create/url", json={"url": "https://example.com/empty"}, headers=h)
    api_client.post("/api/recipes/create/url", json={"url": "not a url"}, headers=h)


def test_timeout(api_client, unique_user, mocker):
    _quiet(mocker)
    h = unique_user.token
    mocker.patch.object(recipe_scraper, "safe_scrape_html", AsyncMock(side_effect=exceptions.ForceTimeoutException()) if hasattr(exceptions, "ForceTimeoutException") else AsyncMock(side_effect=scraper_strategies.ForceTimeoutException()))
    api_client.post("/api/recipes/create/url", json={"url": "https://example.com/slow"}, headers=h)


def test_bulk_and_test_scrape(api_client, unique_user, mocker):
    _quiet(mocker)
    h = unique_user.token
    mocker.patch.object(recipe_scraper, "safe_scrape_html", AsyncMock(return_value=_html(_ld("Bulk " + uuid4().hex[:6], "https://example.com/a.jpg"))))
    api_client.post("/api/recipes/create/url/bulk", json={"imports": [{"url": "https://example.com/b"}]}, headers=h)
    api_client.get("/api/groups/reports?report_type=bulk_import", headers=h)
    api_client.post("/api/recipes/test-scrape-url", json={"url": "https://example.com/t"}, headers=h)


async def test_openai_strategy(mocker):
    s = scraper_strategies.RecipeScraperOpenAI("https://example.com/o", get_locale_provider(), raw_html="<html></html>")
    mocker.patch.object(s, "get_html", AsyncMock(return_value=_html(_ld("Ai dish"))))

    async def parse():
        r = await s.parse()
        return r and r[0] and r[0].name
    await acall("openai parse", parse)


async def test_scraper_chain_with_ai(mocker):
    r = recipe_scraper.RecipeScraper(get_locale_provider(), scrapers=[scraper_strategies.RecipeScraperOpenAI])
    mocker.patch.object(scraper_strategies.RecipeScraperOpenAI, "can_scrape", lambda self: True)
    mocker.patch.object(scraper_strategies.RecipeScraperOpenAI, "get_html", AsyncMock(return_value=_html(_ld("Ai chain"))))

    async def scrape():
        got = await r.scrape("https://example.com/c", html="<html></html>")
        return got[0] and got[0].name
    await acall("chain", scrape)
