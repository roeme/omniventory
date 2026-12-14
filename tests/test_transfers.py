def counts(api, container_id):
    return {i["sku_identifier"]: i["count"] for i in api.get(f"/containers/{container_id}/contents").json()["items"]}


def test_move_some(api):
    src, dst = api.container("Src"), api.container("Dst")
    s = api.sku("S")
    api.stock(src["id"], s["id"], 10)

    r = api.post("/transfers", json={"from_container_id": src["id"], "to_container_id": dst["id"], "sku_id": s["id"], "count": 4})
    assert r.status_code == 200
    assert r.json() == {"from_container_id": src["id"], "to_container_id": dst["id"], "moved": [{"sku_id": s["id"], "count": 4}]}
    assert counts(api, src["id"]) == {"S": 6}
    assert counts(api, dst["id"]) == {"S": 4}

    # Adds onto an existing destination slot.
    api.post("/transfers", json={"from_container_id": src["id"], "to_container_id": dst["id"], "sku_id": s["id"], "count": 1})
    assert counts(api, dst["id"]) == {"S": 5}


def test_move_all_of_one_sku_keeps_zero_slot(api):
    src, dst = api.container("Src"), api.container("Dst")
    s, t = api.sku("S"), api.sku("T")
    api.stock(src["id"], s["id"], 3)
    api.stock(src["id"], t["id"], 2)

    r = api.post("/transfers", json={"from_container_id": src["id"], "to_container_id": dst["id"], "sku_id": s["id"]})
    assert r.json()["moved"] == [{"sku_id": s["id"], "count": 3}]
    assert counts(api, src["id"]) == {"S": 0, "T": 2}
    assert counts(api, dst["id"]) == {"S": 3}


def test_empty_container_then_delete(api):
    src, dst = api.container("Src"), api.container("Dst")
    s, t, z = api.sku("S"), api.sku("T"), api.sku("Z")
    api.stock(src["id"], s["id"], 3)
    api.stock(src["id"], t["id"], 2)
    api.stock(src["id"], z["id"], 0)

    assert api.delete(f"/containers/{src['id']}").status_code == 409

    r = api.post("/transfers", json={"from_container_id": src["id"], "to_container_id": dst["id"]})
    assert r.json()["moved"] == [{"sku_id": s["id"], "count": 3}, {"sku_id": t["id"], "count": 2}]
    assert counts(api, dst["id"]) == {"S": 3, "T": 2}

    assert api.delete(f"/containers/{src['id']}").status_code == 204


def test_insufficient_stock_is_409_and_atomic(api):
    src, dst = api.container("Src"), api.container("Dst")
    s = api.sku("S")
    api.stock(src["id"], s["id"], 2)

    r = api.post("/transfers", json={"from_container_id": src["id"], "to_container_id": dst["id"], "sku_id": s["id"], "count": 5})
    assert r.status_code == 409
    assert r.json()["available"] == 2
    assert counts(api, src["id"]) == {"S": 2}
    assert counts(api, dst["id"]) == {}


def test_nothing_to_move(api):
    src, dst = api.container("Src"), api.container("Dst")
    s = api.sku("S")
    r = api.post("/transfers", json={"from_container_id": src["id"], "to_container_id": dst["id"], "sku_id": s["id"]})
    assert r.status_code == 200 and r.json()["moved"] == []
    assert counts(api, dst["id"]) == {}


def test_invalid_requests(api):
    a, b = api.container("A"), api.container("B")
    s = api.sku("S")
    post = lambda **body: api.post("/transfers", json=body).status_code  # noqa: E731

    assert post(from_container_id=a["id"], to_container_id=a["id"]) == 422
    assert post(from_container_id=a["id"], to_container_id=b["id"], count=1) == 422
    assert post(from_container_id=999, to_container_id=b["id"]) == 422
    assert post(from_container_id=a["id"], to_container_id=999) == 422
    assert post(from_container_id=a["id"], to_container_id=b["id"], sku_id=999) == 422
    assert post(from_container_id=a["id"], to_container_id=b["id"], sku_id=s["id"], count=0) == 400
    assert post(from_container_id=a["id"]) == 400
