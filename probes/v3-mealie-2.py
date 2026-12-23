# dir: tests/integration_tests/user_recipe_tests
import pytest
from tests.utils import api_routes
from tests.integration_tests.user_recipe_tests.test_recipe_suggestions import create_food, create_recipe, create_tool


def _ask(api_client, user, **p):
    api_client.get(api_routes.recipes_suggestions, params=p, headers=user.token)


@pytest.fixture
def kitchen(unique_user):
    have, lack = create_food(unique_user, on_hand=True), create_food(unique_user)
    tool = create_tool(unique_user)
    create_recipe(unique_user, name="probe have", foods=[have])
    create_recipe(unique_user, name="probe one missing", foods=[have, lack])
    create_recipe(unique_user, name="probe lack", foods=[lack])
    create_recipe(unique_user, name="probe no foods")
    create_recipe(unique_user, name="probe tool", foods=[have], tools=[tool])
    return have, lack, tool


def test_nothing_selected(api_client, unique_user, kitchen):
    _ask(api_client, unique_user, limit=20)
    _ask(api_client, unique_user, limit=20, maxMissingFoods=0)
    _ask(api_client, unique_user, limit=20, includeFoodsOnHand=False)


def test_selected(api_client, unique_user, kitchen):
    have, lack, tool = kitchen
    _ask(api_client, unique_user, limit=20, foods=[str(lack.id)])
    _ask(api_client, unique_user, limit=20, tools=[str(tool.id)])


def test_empty_kitchen(api_client, g2_user):
    create_recipe(g2_user, name="probe alone", foods=[create_food(g2_user)])
    _ask(api_client, g2_user, limit=20)
    _ask(api_client, g2_user, limit=20, queryFilter="nonsense")
