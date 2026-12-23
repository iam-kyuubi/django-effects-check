# dir: tests/integration_tests/user_recipe_tests
from uuid import UUID
from mealie.db.models.recipe.ingredient import IngredientUnitModel
from mealie.schema.response.pagination import PaginationQuery
from probe_kit import call


def _units(user, names, ids):
    s = user.repos.session
    for n, i in zip(names, ids):
        s.execute(IngredientUnitModel.__table__.insert().values(id=UUID(int=i, version=4), group_id=user.group_id, name=n, description="same", fraction=True, use_abbreviation=False, abbreviation="", plural_abbreviation=""))
    s.commit()


def _pages(user, **k):
    out = []
    for p in (1, 2, 3):
        out.append([u.name for u in user.repos.ingredient_units.page_all(PaginationQuery(page=p, per_page=2, **k)).items])
    return out


def test_tied(unique_user):
    _units(unique_user, ["a", "b", "c", "d", "e"], [905, 903, 904, 901, 902])
    call("by description", _pages, unique_user, order_by="description", order_direction="asc")
    call("by description, down", _pages, unique_user, order_by="description", order_direction="desc")
    call("by name", _pages, unique_user, order_by="name", order_direction="asc")
    call("no order", _pages, unique_user)
