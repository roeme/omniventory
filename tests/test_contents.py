def test_set_creates_then_updates(api):
    box, sku = api.container("Box"), api.sku("S")
    url = f"/containers/{box['id']}/contents/{sku['id']}"

    r = api.put(url, json={"count": 5})
    assert r.status_code == 201
    assert r.json() == {"container_id": box["id"], "sku_id": sku["id"], "count": 5}

    r = api.put(url, json={"count": 7})
    assert r.status_code == 200 and r.json()["count"] == 7
    assert api.get(url).json()["count"] == 7


def test_zero_count_keeps_slot(api):
    box, sku = api.container("Box"), api.sku("S")
    url = f"/containers/{box['id']}/contents/{sku['id']}"
    api.put(url, json={"count": 3})
    assert api.put(url, json={"count": 0}).json()["count"] == 0
    assert api.get(url).status_code == 200
    items = api.get(f"/containers/{box['id']}/contents").json()["items"]
    assert items == [{"sku_id": sku["id"], "sku_identifier": "S", "name": "S", "count": 0}]


def test_negative_count_rejected(api):
    box, sku = api.container("Box"), api.sku("S")
    assert api.put(f"/containers/{box['id']}/contents/{sku['id']}", json={"count": -1}).status_code == 400


def test_missing_entities_404(api):
    box, sku = api.container("Box"), api.sku("S")
    assert api.put(f"/containers/999/contents/{sku['id']}", json={"count": 1}).status_code == 404
    assert api.put(f"/containers/{box['id']}/contents/999", json={"count": 1}).status_code == 404
    assert api.get(f"/containers/{box['id']}/contents/{sku['id']}").status_code == 404  # no slot yet
    assert api.get("/containers/999/contents").status_code == 404


def test_adjust(api):
    box, sku = api.container("Box"), api.sku("S")
    url = f"/containers/{box['id']}/contents/{sku['id']}/adjust"

    r = api.post(url, json={"delta": 4})  # creates the slot
    assert r.status_code == 200 and r.json()["count"] == 4
    assert api.post(url, json={"delta": 6}).json()["count"] == 10
    assert api.post(url, json={"delta": -10}).json()["count"] == 0  # slot stays at zero

    r = api.post(url, json={"delta": -1})
    assert r.status_code == 409
    assert r.json()["available"] == 0 and r.json()["requested"] == 1


def test_adjust_negative_on_missing_slot_is_409(api):
    box, sku = api.container("Box"), api.sku("S")
    r = api.post(f"/containers/{box['id']}/contents/{sku['id']}/adjust", json={"delta": -1})
    assert r.status_code == 409
    assert api.get(f"/containers/{box['id']}/contents/{sku['id']}").status_code == 404


def test_delete_slot_only_when_zero(api):
    box, sku = api.container("Box"), api.sku("S")
    url = f"/containers/{box['id']}/contents/{sku['id']}"
    api.put(url, json={"count": 2})
    r = api.delete(url)
    assert r.status_code == 409 and r.json()["count"] == 2

    api.put(url, json={"count": 0})
    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404
    assert api.delete(url).status_code == 404


def test_recursive_contents(api):
    room = api.container("Room")
    shelf = api.container("Shelf", parent=room["id"])
    box = api.container("Box", parent=shelf["id"])
    other = api.container("Other")
    a, b = api.sku("A"), api.sku("B")

    api.stock(room["id"], a["id"], 1)
    api.stock(shelf["id"], a["id"], 2)
    api.stock(box["id"], a["id"], 3)
    api.stock(box["id"], b["id"], 5)
    api.stock(other["id"], a["id"], 100)

    flat = api.get(f"/containers/{room['id']}/contents").json()
    assert flat["recursive"] is False
    assert [(i["sku_identifier"], i["count"]) for i in flat["items"]] == [("A", 1)]

    deep = api.get(f"/containers/{room['id']}/contents?recursive=true").json()
    assert deep["recursive"] is True
    assert [(i["sku_identifier"], i["count"]) for i in deep["items"]] == [("A", 6), ("B", 5)]

    shelf_deep = api.get(f"/containers/{shelf['id']}/contents?recursive=true").json()
    assert [(i["sku_identifier"], i["count"]) for i in shelf_deep["items"]] == [("A", 5), ("B", 5)]
