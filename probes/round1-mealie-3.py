# dir: tests/integration_tests/user_household_tests
from tests.utils import api_routes


def _go(api_client, user, lst, how):
    h = user.token
    slug = api_client.post(api_routes.recipes, json={"name": "Probe soup"}, headers=h).json()
    recipe = api_client.get(api_routes.recipes_slug(slug), headers=h).json()["id"]
    body = {"shoppingListId": str(lst.id), "note": "flour", "quantity": 4}
    r = api_client.post(api_routes.households_shopping_items, json={**body, "recipeReferences": [{"recipeId": recipe, "recipeQuantity": 4, "recipeScale": 1}]}, headers=h).json()
    item = r["createdItems"][0]
    url = api_routes.households_shopping_items_item_id(item["id"])
    change = {**body, "quantity": 5, "checked": False}
    if how == "bulk":
        api_client.put(api_routes.households_shopping_items, json=[{**change, "id": item["id"]}], headers=h)
    else:
        if how == "empty":
            change["recipeReferences"] = []
        elif how == "same":
            change["recipeReferences"] = item["recipeReferences"]
        api_client.put(url, json=change, headers=h)
    api_client.get(url, headers=h)


def test_references_left_out(api_client, unique_user, shopping_list):
    _go(api_client, unique_user, shopping_list, "omit")


def test_references_left_out_in_bulk(api_client, unique_user, shopping_list):
    _go(api_client, unique_user, shopping_list, "bulk")


def test_references_emptied(api_client, unique_user, shopping_list):
    _go(api_client, unique_user, shopping_list, "empty")


def test_references_sent_back(api_client, unique_user, shopping_list):
    _go(api_client, unique_user, shopping_list, "same")
