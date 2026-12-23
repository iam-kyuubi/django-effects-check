# dir: tests/integration_tests/user_household_tests
from tests.utils import api_routes


def _setup(api_client, h, tag):
    slug = api_client.post(api_routes.recipes, json={"name": f"Probe soup {tag}"}, headers=h).json()
    recipe = api_client.get(api_routes.recipes_slug(slug), headers=h).json()["id"]
    unit = lambda name, q: api_client.post(api_routes.units, json={"name": name, "standardQuantity": q, "standardUnit": "cup"}, headers=h).json()["id"]
    return recipe, unit(f"probe one {tag}", 1), unit(f"probe two {tag}", 2)


def _items(api_client, h, lst, recipe, *units):
    items = [{"shoppingListId": str(lst.id), "note": "flour", "quantity": 4, "unitId": u, "recipeReferences": [{"recipeId": recipe, "recipeQuantity": 4, "recipeScale": 1}]} for u in units]
    api_client.post(api_routes.households_shopping_items_create_bulk, json=items, headers=h)
    api_client.get(api_routes.households_shopping_lists_item_id(lst.id), headers=h)


def test_merge_different_units(api_client, unique_user, shopping_list):
    h = unique_user.token
    recipe, one, two = _setup(api_client, h, "a")
    _items(api_client, h, shopping_list, recipe, one, two)


def test_merge_larger_unit_first(api_client, unique_user, shopping_list):
    h = unique_user.token
    recipe, one, two = _setup(api_client, h, "d")
    _items(api_client, h, shopping_list, recipe, two, one)
    for _ in range(2):
        api_client.post(api_routes.households_shopping_lists_item_id(shopping_list.id) + f"/recipe/{recipe}/delete", json={"recipeDecrementQuantity": 1}, headers=h)
        api_client.get(api_routes.households_shopping_lists_item_id(shopping_list.id), headers=h)


def test_merge_same_unit(api_client, unique_user, shopping_list):
    h = unique_user.token
    recipe, one, two = _setup(api_client, h, "b")
    _items(api_client, h, shopping_list, recipe, one, one)


def test_remove_recipe_after_merge(api_client, unique_user, shopping_list):
    h = unique_user.token
    recipe, one, two = _setup(api_client, h, "c")
    _items(api_client, h, shopping_list, recipe, one, two)
    for _ in range(2):
        api_client.post(api_routes.households_shopping_lists_item_id(shopping_list.id) + f"/recipe/{recipe}/delete", json={"recipeDecrementQuantity": 1}, headers=h)
        api_client.get(api_routes.households_shopping_lists_item_id(shopping_list.id), headers=h)
