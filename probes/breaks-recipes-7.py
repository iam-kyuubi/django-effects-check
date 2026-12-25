# dir: cookbook/tests/api
import json

import pytest
from django.contrib import auth
from django_scopes import scopes_disabled

from cookbook.models import Space, UserSpace
from cookbook.views import api  # noqa: F401  import order of a running server
from probe_kit import call


def _post(c, data):
    return c.post("/api/space/", json.dumps(data), content_type="application/json")


def _patch(c, pk, data):
    return c.patch("/api/space/%s/" % pk, json.dumps(data), content_type="application/json")


def _mine(c, space):
    with scopes_disabled():
        user = auth.get_user(c)
        space.created_by = user
        space.save()


def _state():
    with scopes_disabled():
        return sorted((s.user.username[:0] + s.space.name, s.active) for s in UserSpace.objects.select_related("space", "user"))


@pytest.mark.parametrize("data", [{"name": "Second"}, {}, {"name": ""}, {"name": "Full", "message": "hi", "food_inherit": []}])
def test_create(a1_s1, space_1, data):
    _mine(a1_s1, space_1)
    _post(a1_s1, data)
    call("spaces", _state)
    a1_s1.get("/api/space/")


def test_create_twice(a1_s1, space_1):
    _mine(a1_s1, space_1)
    _post(a1_s1, {"name": "Twin"})
    _post(a1_s1, {"name": "Twin"})
    call("spaces", _state)


@pytest.mark.parametrize("data", [{"message": "hello"}, {"name": "Renamed"}, {"name": "Taken"}, {"food_inherit": []}])
def test_patch(a1_s1, space_1, data):
    _mine(a1_s1, space_1)
    with scopes_disabled():
        Space.objects.create(name="Taken")
    _patch(a1_s1, space_1.pk, data)
    a1_s1.get("/api/space/%s/" % space_1.pk)


def test_guest_create(g1_s1):
    _post(g1_s1, {"name": "Guest space"})
    call("spaces", _state)


def test_for_new_user(u1_s1):
    from cookbook.helper.scope_middleware import create_space_for_user
    with scopes_disabled():
        user = auth.get_user(u1_s1)
        call("first", create_space_for_user, user, "Own")
        call("second", create_space_for_user, user, "Own")
        call("default", create_space_for_user, user)
        call("default again", create_space_for_user, user)
    call("spaces", _state)
