def test_create_and_get(api):
    sku = api.sku("BOLT-M6", "M6 bolt", description="zinc plated", picture="https://img/bolt.png")
    assert sku == {
        "id": sku["id"],
        "name": "M6 bolt",
        "description": "zinc plated",
        "sku_identifier": "BOLT-M6",
        "picture": "https://img/bolt.png",
    }
    assert api.get(f"/skus/{sku['id']}").json() == sku
    assert api.get("/skus/by-identifier/BOLT-M6").json() == sku


def test_optional_fields_default_to_null(api):
    sku = api.sku("X")
    assert sku["description"] is None and sku["picture"] is None


def test_duplicate_identifier_is_409(api):
    first = api.sku("DUP")
    r = api.post("/skus", json={"name": "other", "sku_identifier": "DUP"})
    assert r.status_code == 409
    assert r.headers["content-type"] == "application/problem+json"
    assert r.json()["existing_sku_id"] == first["id"]


def test_validation_errors_are_400(api):
    assert api.post("/skus", json={"name": "no identifier"}).status_code == 400
    assert api.post("/skus", json={"name": "", "sku_identifier": "A"}).status_code == 400
    assert api.post("/skus", json={"name": "a", "sku_identifier": "A", "bogus": 1}).status_code == 400
    assert api.get("/skus?unknown=1").status_code == 400
    assert api.get("/skus?limit=0").status_code == 400


def test_not_found(api):
    r = api.get("/skus/999")
    assert r.status_code == 404
    assert r.json()["title"] == "Not Found"
    assert api.get("/skus/by-identifier/nope").status_code == 404


def test_list_pagination_and_search(api):
    for i in range(5):
        api.sku(f"SCREW-{i}", f"Screw {i}")
    api.sku("NUT-1", "Hex nut")

    page = api.get("/skus?limit=2&offset=2").json()
    assert page["total"] == 6 and page["limit"] == 2 and page["offset"] == 2
    assert [s["sku_identifier"] for s in page["items"]] == ["SCREW-2", "SCREW-3"]

    assert api.get("/skus?q=hex").json()["total"] == 1  # name, case-insensitive
    assert api.get("/skus?q=screw-").json()["total"] == 5  # identifier
    assert api.get("/skus?q=%25").json()["total"] == 0  # LIKE wildcards are escaped


def test_patch(api):
    sku = api.sku("A", description="old")
    r = api.patch(f"/skus/{sku['id']}", json={"name": "renamed", "description": None})
    assert r.status_code == 200
    assert r.json()["name"] == "renamed" and r.json()["description"] is None
    assert r.json()["sku_identifier"] == "A"

    assert api.patch(f"/skus/{sku['id']}", json={}).status_code == 400
    assert api.patch(f"/skus/{sku['id']}", json={"sku_identifier": "A"}).status_code == 200  # unchanged is fine


def test_patch_identifier_conflict(api):
    api.sku("A")
    b = api.sku("B")
    assert api.patch(f"/skus/{b['id']}", json={"sku_identifier": "A"}).status_code == 409


def test_delete_unused(api):
    sku = api.sku("A")
    r = api.delete(f"/skus/{sku['id']}")
    assert r.status_code == 204 and r.content == b""
    assert api.get(f"/skus/{sku['id']}").status_code == 404


def test_delete_stocked_sku_is_409(api):
    sku = api.sku("A")
    box = api.container("Box")
    api.stock(box["id"], sku["id"], 3)
    r = api.delete(f"/skus/{sku['id']}")
    assert r.status_code == 409
    assert r.json()["container_ids"] == [box["id"]]


def test_delete_sku_with_only_zero_slots(api):
    sku = api.sku("A")
    box = api.container("Box")
    api.stock(box["id"], sku["id"], 0)
    assert api.delete(f"/skus/{sku['id']}").status_code == 204
    assert api.get(f"/containers/{box['id']}/contents").json()["items"] == []


def test_locations(api):
    sku = api.sku("A")
    a, b = api.container("A"), api.container("B")
    api.stock(a["id"], sku["id"], 4)
    api.stock(b["id"], sku["id"], 0)
    loc = api.get(f"/skus/{sku['id']}/locations").json()
    assert loc["total"] == 4
    assert loc["locations"] == [
        {"container_id": a["id"], "container_name": "A", "count": 4},
        {"container_id": b["id"], "container_name": "B", "count": 0},
    ]
