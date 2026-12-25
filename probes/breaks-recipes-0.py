# dir: cookbook/tests/api
import json

import pytest
from django.contrib import auth
from django.urls import reverse
from django_scopes import scopes_disabled

from cookbook.models import ImportLog, Ingredient


def _ids(recipe):
    with scopes_disabled():
        return list(Ingredient.objects.filter(step__recipe=recipe).order_by("id").values_list("id", flat=True))


@pytest.mark.parametrize("body", ["all", "some", "empty", "absent", "null", "servings"])
def test_shopping(u1_s1, recipe_1_s1, body):
    ids = _ids(recipe_1_s1)
    data = {"all": {"ingredients": ids}, "some": {"ingredients": ids[:2]}, "empty": {"ingredients": []}, "absent": {}, "null": {"ingredients": None}, "servings": {"servings": 3}}[body]
    u1_s1.put(reverse("api:recipe-shopping", args=[recipe_1_s1.pk]), json.dumps(data), content_type="application/json")
    u1_s1.get(reverse("api:shoppinglistentry-list"))


@pytest.mark.parametrize("who", ["owner", "shared", "stranger"])
def test_private(u1_s1, u2_s1, recipe_1_s1, who):
    with scopes_disabled():
        recipe_1_s1.private = True
        recipe_1_s1.save()
        other = auth.get_user(u2_s1)
        if who == "shared":
            recipe_1_s1.shared.add(other)
    c = u1_s1 if who == "owner" else u2_s1
    c.put(reverse("api:recipe-shopping", args=[recipe_1_s1.pk]), json.dumps({"ingredients": _ids(recipe_1_s1)}), content_type="application/json")


@pytest.mark.parametrize("who", ["owner", "other", "admin", "guest"])
def test_import_log(u1_s1, u2_s1, a1_s1, g1_s1, space_1, who):
    with scopes_disabled():
        log = ImportLog.objects.create(type="x", created_by=auth.get_user(u1_s1), space=space_1)
    c = {"owner": u1_s1, "other": u2_s1, "admin": a1_s1, "guest": g1_s1}[who]
    c.get(reverse("api:importlog-list"))
    c.get(reverse("api:importlog-detail", args=[log.pk]))
    c.patch(reverse("api:importlog-detail", args=[log.pk]), json.dumps({"msg": "seen"}), content_type="application/json")
    c.delete(reverse("api:importlog-detail", args=[log.pk]))
