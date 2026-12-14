def test_create_get_detail(api):
    room = api.container("Room")
    shelf = api.container("Shelf", parent=room["id"])
    box = api.container("Box", parent=shelf["id"])

    d = api.get(f"/containers/{shelf['id']}").json()
    assert d["parent"] == room
    assert d["children"] == [box]

    assert api.get(f"/containers/{room['id']}").json()["parent"] is None


def test_create_with_missing_parent_is_422(api):
    r = api.post("/containers", json={"name": "x", "parent_container_id": 999})
    assert r.status_code == 422


def test_list_filters(api):
    r1, r2 = api.container("R1"), api.container("R2")
    api.container("child-a", parent=r1["id"])
    api.container("child-b", parent=r1["id"])

    assert api.get("/containers").json()["total"] == 4
    assert [c["name"] for c in api.get("/containers?root=true").json()["items"]] == ["R1", "R2"]
    assert api.get("/containers?root=false").json()["total"] == 2
    assert api.get(f"/containers?parent_id={r1['id']}").json()["total"] == 2
    assert api.get(f"/containers?parent_id={r2['id']}").json()["total"] == 0
    assert api.get("/containers?q=CHILD").json()["total"] == 2
    assert api.get(f"/containers?parent_id={r1['id']}&root=true").status_code == 422


def test_children_tree_path(api):
    a = api.container("A")
    b = api.container("B", parent=a["id"])
    c = api.container("C", parent=b["id"])
    d = api.container("D", parent=a["id"])

    assert api.get(f"/containers/{a['id']}/children").json() == [b, d]

    tree = api.get(f"/containers/{a['id']}/tree").json()
    assert tree["name"] == "A"
    assert [n["name"] for n in tree["children"]] == ["B", "D"]
    assert [n["name"] for n in tree["children"][0]["children"]] == ["C"]
    assert tree["children"][1]["children"] == []

    assert [n["name"] for n in api.get(f"/containers/{c['id']}/path").json()] == ["A", "B", "C"]
    assert [n["name"] for n in api.get(f"/containers/{a['id']}/path").json()] == ["A"]

    for sub in ("children", "tree", "path"):
        assert api.get(f"/containers/999/{sub}").status_code == 404


def test_rename_and_move(api):
    a, b = api.container("A"), api.container("B")
    x = api.container("X", parent=a["id"])

    r = api.patch(f"/containers/{x['id']}", json={"name": "Y", "parent_container_id": b["id"]})
    assert r.status_code == 200
    assert r.json() == {"id": x["id"], "name": "Y", "parent_container_id": b["id"]}

    # Make top-level.
    assert api.patch(f"/containers/{x['id']}", json={"parent_container_id": None}).json()["parent_container_id"] is None
    # Rename alone leaves the parent untouched.
    api.patch(f"/containers/{x['id']}", json={"parent_container_id": a["id"]})
    assert api.patch(f"/containers/{x['id']}", json={"name": "Z"}).json()["parent_container_id"] == a["id"]


def test_move_rejects_cycles(api):
    a = api.container("A")
    b = api.container("B", parent=a["id"])
    c = api.container("C", parent=b["id"])

    assert api.patch(f"/containers/{a['id']}", json={"parent_container_id": a["id"]}).status_code == 422
    assert api.patch(f"/containers/{a['id']}", json={"parent_container_id": c["id"]}).status_code == 422
    assert api.patch(f"/containers/{b['id']}", json={"parent_container_id": c["id"]}).status_code == 422
    assert api.patch(f"/containers/{a['id']}", json={"parent_container_id": 999}).status_code == 422
    # Moving down a sibling branch is fine.
    d = api.container("D", parent=a["id"])
    assert api.patch(f"/containers/{c['id']}", json={"parent_container_id": d["id"]}).status_code == 200


def test_delete_empty_container(api):
    a = api.container("A")
    assert api.delete(f"/containers/{a['id']}").status_code == 204
    assert api.get(f"/containers/{a['id']}").status_code == 404
    assert api.delete(f"/containers/{a['id']}").status_code == 404


def test_delete_with_children_is_409(api):
    a = api.container("A")
    b = api.container("B", parent=a["id"])
    r = api.delete(f"/containers/{a['id']}")
    assert r.status_code == 409
    assert r.json()["child_container_ids"] == [b["id"]]
    assert r.json()["non_empty_sku_ids"] == []


def test_delete_with_stock_is_409(api):
    a = api.container("A")
    s1, s2 = api.sku("S1"), api.sku("S2")
    api.stock(a["id"], s1["id"], 2)
    api.stock(a["id"], s2["id"], 0)
    r = api.delete(f"/containers/{a['id']}")
    assert r.status_code == 409
    assert r.json()["non_empty_sku_ids"] == [s1["id"]]
    # Nothing was removed.
    assert len(api.get(f"/containers/{a['id']}/contents").json()["items"]) == 2


def test_delete_with_only_zero_slots(api):
    a = api.container("A")
    s = api.sku("S")
    api.stock(a["id"], s["id"], 0)
    assert api.delete(f"/containers/{a['id']}").status_code == 204
    assert api.get(f"/skus/{s['id']}/locations").json()["locations"] == []


def test_openapi_spec_is_served(api):
    r = api.get("/openapi.json")
    assert r.status_code == 200
    assert "/containers/{container_id}/tree" in r.json()["paths"]
