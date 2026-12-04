from contextlib import contextmanager
from datetime import datetime

import pytest
from backend.app.db import get_db
from backend.app.models import Note


def test_create_list_and_patch_notes(client):
    payload = {"title": "Test", "content": "Hello world"}
    r = client.post("/notes/", json=payload)
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["title"] == "Test"
    assert "created_at" in data and "updated_at" in data

    r = client.get("/notes/")
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 1

    r = client.get("/notes/", params={"q": "Hello", "limit": 10, "sort": "-created_at"})
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 1

    note_id = data["id"]
    r = client.patch(f"/notes/{note_id}", json={"title": "Updated"})
    assert r.status_code == 200
    patched = r.json()
    assert patched["title"] == "Updated"


def create_notes(client, titles):
    ids = {}
    for title in titles:
        response = client.post("/notes/", json={"title": title, "content": "Test content"})
        assert response.status_code == 201, response.text
        ids[title] = response.json()["id"]
    return ids


def test_list_notes_default_pagination(client):
    ids = create_notes(client, [f"Note {index}" for index in range(51)])

    response = client.get("/notes/", params={"sort": "-id"})

    assert response.status_code == 200, response.text
    assert [note["id"] for note in response.json()] == sorted(ids.values(), reverse=True)[:50]


def test_list_notes_default_sort_is_newest_first(client):
    ids = create_notes(client, ["Middle", "Newest", "Oldest"])

    # The timestamp order differs from both ascending and descending ID order.
    with contextmanager(client.app.dependency_overrides[get_db])() as session:
        session.get(Note, ids["Middle"]).created_at = datetime(2025, 1, 2)
        session.get(Note, ids["Newest"]).created_at = datetime(2025, 1, 3)
        session.get(Note, ids["Oldest"]).created_at = datetime(2025, 1, 1)

    response = client.get("/notes/")

    assert response.status_code == 200, response.text
    assert [note["id"] for note in response.json()] == [ids["Newest"], ids["Middle"], ids["Oldest"]]


def test_list_notes_empty_page(client):
    response = client.get("/notes/", params={"skip": 0, "limit": 2})

    assert response.status_code == 200, response.text
    assert response.json() == []


@pytest.mark.parametrize(
    ("params", "expected_titles"),
    [
        pytest.param({"sort": "title", "skip": 2}, ["Charlie", "Delta", "Echo"], id="skip"),
        pytest.param({"sort": "title", "limit": 2}, ["Alpha", "Bravo"], id="limit"),
        pytest.param(
            {"sort": "title"}, ["Alpha", "Bravo", "Charlie", "Delta", "Echo"], id="ascending"
        ),
        pytest.param(
            {"sort": "-title"}, ["Echo", "Delta", "Charlie", "Bravo", "Alpha"], id="descending"
        ),
        pytest.param(
            {"sort": "-title", "skip": 1, "limit": 2},
            ["Delta", "Charlie"],
            id="descending-with-pagination",
        ),
        pytest.param({"sort": "title", "skip": 6}, [], id="skip-past-end"),
        pytest.param(
            {"sort": "title", "limit": 6},
            ["Alpha", "Bravo", "Charlie", "Delta", "Echo"],
            id="limit-exceeds-record-count",
        ),
    ],
)
def test_list_notes_pagination_and_sorting(client, params, expected_titles):
    ids = create_notes(client, ["Charlie", "Alpha", "Echo", "Bravo", "Delta"])

    response = client.get("/notes/", params=params)

    assert response.status_code == 200, response.text
    assert [note["id"] for note in response.json()] == [ids[title] for title in expected_titles]


