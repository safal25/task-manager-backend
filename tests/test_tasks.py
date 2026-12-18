def test_health(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}


def test_login_wrong_password(client):
    assert client.post("/api/v1/auth/login", json={"password": "nope"}).status_code == 401


def test_tasks_require_auth(client):
    assert client.get("/api/v1/tasks").status_code == 401
    client.headers["Authorization"] = "Bearer garbage"
    assert client.get("/api/v1/tasks").status_code == 401


def test_crud_and_date_filters(auth_client):
    c = auth_client
    a = c.post("/api/v1/tasks", json={"title": "A", "due_date": "2026-12-17"})
    assert a.status_code == 201
    c.post("/api/v1/tasks", json={"title": "B", "due_date": "2026-12-18", "notes": "n"})
    c.post("/api/v1/tasks", json={"title": "C", "due_date": "2026-12-20"})

    assert [t["title"] for t in c.get("/api/v1/tasks?date=2026-12-17").json()] == ["A"]
    rng = c.get("/api/v1/tasks?from=2026-12-18&to=2026-12-20").json()
    assert [t["title"] for t in rng] == ["B", "C"]

    tid = a.json()["id"]
    r = c.patch(f"/api/v1/tasks/{tid}", json={"status": "Completed", "title": "A2"})
    assert r.status_code == 200 and r.json()["status"] == "Completed" and r.json()["title"] == "A2"
    assert c.patch(f"/api/v1/tasks/{tid}", json={"title": None}).status_code == 422

    assert c.delete(f"/api/v1/tasks/{tid}").status_code == 204
    assert c.get(f"/api/v1/tasks/{tid}").status_code == 404
    assert len(c.get("/api/v1/tasks").json()) == 2


def test_validation(auth_client):
    assert (
        auth_client.post("/api/v1/tasks", json={"title": "", "due_date": "2026-12-17"}).status_code
        == 422
    )
    assert (
        auth_client.post("/api/v1/tasks", json={"title": "x", "due_date": "bad"}).status_code == 422
    )


def test_timestamps_are_utc(auth_client):
    t = auth_client.post("/api/v1/tasks", json={"title": "x", "due_date": "2026-12-17"}).json()
    assert t["created_at"].endswith("Z") or t["created_at"].endswith("+00:00")


def test_status(auth_client):
    c = auth_client
    t = c.post("/api/v1/tasks", json={"title": "x", "due_date": "2026-12-17"}).json()
    assert t["status"] == "Backlog"
    c.post("/api/v1/tasks", json={"title": "y", "due_date": "2026-12-17", "status": "In Progress"})

    assert [t["title"] for t in c.get("/api/v1/tasks?status=In Progress").json()] == ["y"]
    assert c.get("/api/v1/tasks?status=Done").status_code == 422
    assert c.patch(f"/api/v1/tasks/{t['id']}", json={"status": "Cancelled"}).json()["status"] == (
        "Cancelled"
    )
    assert c.patch(f"/api/v1/tasks/{t['id']}", json={"status": "Done"}).status_code == 422
    assert c.patch(f"/api/v1/tasks/{t['id']}", json={"status": None}).status_code == 422
