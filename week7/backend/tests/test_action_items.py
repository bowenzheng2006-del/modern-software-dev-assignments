from contextlib import contextmanager
from datetime import datetime

import pytest
from backend.app.db import get_db
from backend.app.models import ActionItem


def test_create_complete_list_and_patch_action_item(client):
    payload = {"description": "Ship it"}
    r = client.post("/action-items/", json=payload)
    assert r.status_code == 201, r.text
    item = r.json()
    assert item["completed"] is False
    assert "created_at" in item and "updated_at" in item

    r = client.put(f"/action-items/{item['id']}/complete")
    assert r.status_code == 200
    done = r.json()
    assert done["completed"] is True

    r = client.get("/action-items/", params={"completed": True, "limit": 5, "sort": "-created_at"})
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 1

    r = client.patch(f"/action-items/{item['id']}", json={"description": "Updated"})
    assert r.status_code == 200
    patched = r.json()
    assert patched["description"] == "Updated"


def create_action_items(client, descriptions):
    ids = {}
    for description in descriptions:
        response = client.post("/action-items/", json={"description": description})
        assert response.status_code == 201, response.text
        ids[description] = response.json()["id"]
    return ids


def test_list_action_items_default_pagination(client):
    ids = create_action_items(client, [f"Action item {index}" for index in range(51)])

    response = client.get("/action-items/", params={"sort": "-id"})

    assert response.status_code == 200, response.text
    assert [item["id"] for item in response.json()] == sorted(ids.values(), reverse=True)[:50]


def test_list_action_items_default_sort_is_newest_first(client):
    ids = create_action_items(client, ["Middle", "Newest", "Oldest"])

    # The timestamp order differs from both ascending and descending ID order.
    with contextmanager(client.app.dependency_overrides[get_db])() as session:
        session.get(ActionItem, ids["Middle"]).created_at = datetime(2025, 1, 2)
        session.get(ActionItem, ids["Newest"]).created_at = datetime(2025, 1, 3)
        session.get(ActionItem, ids["Oldest"]).created_at = datetime(2025, 1, 1)

    response = client.get("/action-items/")

    assert response.status_code == 200, response.text
    assert [item["id"] for item in response.json()] == [ids["Newest"], ids["Middle"], ids["Oldest"]]


def test_list_action_items_empty_page(client):
    response = client.get("/action-items/", params={"skip": 0, "limit": 2})

    assert response.status_code == 200, response.text
    assert response.json() == []


@pytest.mark.parametrize(
    ("params", "expected_descriptions"),
    [
        pytest.param({"sort": "description", "skip": 2}, ["Charlie", "Delta", "Echo"], id="skip"),
        pytest.param({"sort": "description", "limit": 2}, ["Alpha", "Bravo"], id="limit"),
        pytest.param(
            {"sort": "description"},
            ["Alpha", "Bravo", "Charlie", "Delta", "Echo"],
            id="ascending",
        ),
        pytest.param(
            {"sort": "-description"},
            ["Echo", "Delta", "Charlie", "Bravo", "Alpha"],
            id="descending",
        ),
        pytest.param(
            {"sort": "-description", "skip": 1, "limit": 2},
            ["Delta", "Charlie"],
            id="descending-with-pagination",
        ),
        pytest.param({"sort": "description", "skip": 6}, [], id="skip-past-end"),
        pytest.param(
            {"sort": "description", "limit": 6},
            ["Alpha", "Bravo", "Charlie", "Delta", "Echo"],
            id="limit-exceeds-record-count",
        ),
    ],
)
def test_list_action_items_pagination_and_sorting(client, params, expected_descriptions):
    ids = create_action_items(client, ["Charlie", "Alpha", "Echo", "Bravo", "Delta"])

    response = client.get("/action-items/", params=params)

    assert response.status_code == 200, response.text
    expected_ids = [ids[description] for description in expected_descriptions]
    assert [item["id"] for item in response.json()] == expected_ids


