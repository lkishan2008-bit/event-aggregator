def test_seller_listing_needs_admin_approval(client, auth):
    maker = auth.signup("maker@example.com", "student")
    body = {
        "name": "Udupi Handloom House", "kind": "handloom",
        "description": "Hand-woven Udupi sarees and towels made in our village.",
        "phone": "98765 43210", "whatsapp": True, "latitude": 13.34, "longitude": 74.74, "city": "Udupi",
    }
    r = client.post("/api/local", json=body, headers=maker)
    assert r.status_code == 201, r.get_json()
    sid = r.get_json()["seller"]["id"]

    # waiting for review: not shown yet
    assert client.get("/api/local?lat=13.34&lng=74.74").get_json()["sellers"] == []

    admin = auth.login("admin@x.co", "Admin@12345")
    assert client.post(f"/api/admin/local/{sid}/approve", headers=admin).status_code == 200
    found = client.get("/api/local?lat=13.34&lng=74.74").get_json()["sellers"]
    assert found and found[0]["name"] == "Udupi Handloom House"

    # far away (Bengaluru): not shown
    assert client.get("/api/local?lat=12.97&lng=77.59").get_json()["sellers"] == []


def test_seller_needs_valid_phone_and_location(client, auth):
    maker = auth.signup("maker2@example.com", "student")
    bad = {"name": "Sweets Corner", "kind": "sweets", "description": "Fresh mysore pak and holige every day.", "phone": "123"}
    assert client.post("/api/local", json=bad, headers=maker).status_code == 400