# dir: tests/integration_tests/user_recipe_tests
from uuid import uuid4


def _recipe(api_client, h, name):
    slug = api_client.post("/api/recipes", json={"name": name}, headers=h).json()
    return api_client.get(f"/api/recipes/{slug}", headers=h).json()


def _set(api_client, h, r, ingredients):
    r = {**r, "recipeIngredient": ingredients}
    api_client.put(f"/api/recipes/{r['slug']}", json=r, headers=h)
    return api_client.get(f"/api/recipes/{r['slug']}", headers=h).json()


def _list(api_client, h):
    return api_client.post("/api/households/shopping/lists", json={"name": "l" + uuid4().hex[:6]}, headers=h).json()["id"]


def test_sub_recipe(api_client, unique_user):
    h = unique_user.token
    a, b = _recipe(api_client, h, "Dough " + uuid4().hex[:6]), _recipe(api_client, h, "Pizza " + uuid4().hex[:6])
    _set(api_client, h, a, [{"note": "flour", "quantity": 500}, {"note": "water", "quantity": 1}])
    _set(api_client, h, b, [{"referencedRecipe": a, "quantity": 2, "note": ""}, {"note": "cheese", "quantity": 1}])
    lst = _list(api_client, h)
    api_client.post(f"/api/households/shopping/lists/{lst}/recipe/{b['id']}", json={}, headers=h)
    api_client.get(f"/api/households/shopping/lists/{lst}", headers=h)
    api_client.post(f"/api/households/shopping/lists/{lst}/recipe", json=[{"recipeId": b["id"], "recipeIncrementQuantity": 2}], headers=h)
    api_client.post(f"/api/households/shopping/lists/{lst}/recipe/{b['id']}/delete", json={}, headers=h)


def test_self_reference(api_client, unique_user):
    h = unique_user.token
    a = _recipe(api_client, h, "Loop " + uuid4().hex[:6])
    _set(api_client, h, a, [{"referencedRecipe": a, "quantity": 1}])


def test_plain_update_and_copy(api_client, unique_user):
    h = unique_user.token
    a = _recipe(api_client, h, "Soup " + uuid4().hex[:6])
    a = _set(api_client, h, a, [{"note": "salt", "quantity": 1, "title": "Base"}, {"note": "pepper", "quantity": 0}])
    a = _set(api_client, h, a, a["recipeIngredient"])
    api_client.patch(f"/api/recipes/{a['slug']}", json={"description": "d"}, headers=h)
    try:
        api_client.put("/api/recipes", json=[a], headers=h)
    except Exception as x:
        print(x)
    try:
        api_client.patch("/api/recipes", json=[{"slug": a["slug"], "description": "e"}], headers=h)
    except Exception as x:
        print(x)
    api_client.post(f"/api/recipes/{a['slug']}/duplicate", json={"name": "Soup copy " + uuid4().hex[:6]}, headers=h)
    api_client.delete(f"/api/recipes/{a['slug']}", headers=h)


def test_delete_referenced(api_client, unique_user):
    h = unique_user.token
    a, b = _recipe(api_client, h, "Base " + uuid4().hex[:6]), _recipe(api_client, h, "Top " + uuid4().hex[:6])
    _set(api_client, h, b, [{"referencedRecipe": a, "quantity": 1}])
    api_client.delete(f"/api/recipes/{a['slug']}", headers=h)
    api_client.get(f"/api/recipes/{b['slug']}", headers=h)


def test_missing_reference(api_client, unique_user):
    h = unique_user.token
    a = _recipe(api_client, h, "Ghost " + uuid4().hex[:6])
    _set(api_client, h, a, [{"referencedRecipe": {"id": str(uuid4()), "name": "none"}, "quantity": 1}])
