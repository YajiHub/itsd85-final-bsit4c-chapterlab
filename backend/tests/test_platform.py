"""Phase 0 platform checks: health, error shape, auth dependencies wired on routes."""


def test_health_reports_database_and_version(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["database"] == "ok" and body["version"]


def test_unknown_api_path_is_json_404(client):
    r = client.get("/api/v1/nope")
    assert r.status_code == 404


def test_student_route_requires_sign_in(client):
    r = client.get("/api/v1/lessons")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthenticated"


def test_admin_route_forbidden_for_student(make_user, login_as):
    r = login_as(make_user("student")).get("/api/v1/admin/accounts")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


def test_disabled_account_loses_access(make_user, login_as):
    r = login_as(make_user("student", enabled=False)).get("/api/v1/lessons")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "account_disabled"


def test_write_without_csrf_is_rejected(make_user, login_as):
    c = login_as(make_user("student"))
    del c.headers["X-CSRF-Token"]
    r = c.post("/api/v1/lessons", json={"title": "t", "notes": "n"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "csrf_failed"


def test_validation_error_does_not_echo_input(make_user, login_as):
    r = login_as(make_user("student")).post(
        "/api/v1/lessons", json={"title": "", "notes": "secret lesson text"}
    )
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"
    assert "secret lesson text" not in r.text


# ---------- REST conventions (course guide section 6) ----------


def test_error_envelope_on_unknown_route_and_method(client, make_user, login_as):
    r = client.get("/api/v1/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = login_as(make_user("student")).patch("/api/v1/lessons")
    assert r.status_code == 405 and r.json()["error"]["code"] == "method_not_allowed"


def test_invalid_input_is_400_with_field_details(make_user, login_as):
    r = login_as(make_user("student")).post("/api/v1/lessons", json={"notes": "n"})
    assert r.status_code == 400
    detail = r.json()["error"]["details"][0]
    assert detail["field"] == "title" and detail["message"]


def test_create_returns_location_of_new_resource(make_user, login_as):
    c = login_as(make_user("student"))
    r = c.post("/api/v1/lessons", json={"title": "Cells", "notes": "Cells divide."})
    assert r.status_code == 201
    assert r.headers["Location"] == f"/api/v1/lessons/{r.json()['id']}"
    assert c.get(r.headers["Location"]).status_code == 200


def test_list_envelope_limit_and_sort_aliases(make_user, login_as):
    c = login_as(make_user("student"))
    ids = [
        c.post("/api/v1/lessons", json={"title": f"L{i}", "notes": "n"}).json()["id"]
        for i in range(3)
    ]
    body = c.get("/api/v1/lessons", params={"limit": 2, "page": 2}).json()
    assert body["meta"] == {"page": 2, "limit": 2, "total": 3, "total_pages": 2}
    assert [x["id"] for x in body["data"]] == [ids[0]]
    first = c.get("/api/v1/lessons", params={"sort": "created_at"}).json()["data"][0]
    assert first["id"] == ids[0]
    newest = c.get("/api/v1/lessons", params={"sort": "-created_at"}).json()["data"][0]
    assert newest["id"] == ids[2]
    assert c.get("/api/v1/lessons", params={"limit": 101}).status_code == 400


def test_security_headers_and_no_cors_for_other_origins(client):
    r = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "access-control-allow-origin" not in r.headers
