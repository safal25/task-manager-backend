TODAY = "2026-12-18"


def _mk(c, title, due, status="Backlog"):
    r = c.post("/api/v1/tasks", json={"title": title, "due_date": due, "status": status})
    assert r.status_code == 201
    return r.json()


def _titles(tasks):
    return [t["title"] for t in tasks]


def _groups(page):
    return [(g["date"], _titles(g["tasks"])) for g in page["groups"]]


def test_home_filters_and_sorts(auth_client):
    c = auth_client
    _mk(c, "today-cancelled", TODAY, "Cancelled")
    _mk(c, "today-done", TODAY, "Completed")
    _mk(c, "today-backlog", TODAY)
    _mk(c, "today-wip", TODAY, "In Progress")
    _mk(c, "past2-backlog", "2026-12-16")
    _mk(c, "past1-wip", "2026-12-17", "In Progress")
    _mk(c, "past-done", "2026-12-17", "Completed")
    _mk(c, "past-cancelled", "2026-12-15", "Cancelled")
    _mk(c, "future", "2026-12-19")

    r = c.get(f"/api/v1/tasks/home?today={TODAY}")
    assert r.status_code == 200
    assert _titles(r.json()) == [
        "past2-backlog",
        "past1-wip",
        "today-backlog",
        "today-wip",
        "today-done",
        "today-cancelled",
    ]


def test_upcoming_groups_and_pagination(auth_client):
    c = auth_client
    _mk(c, "today", TODAY)
    _mk(c, "d3", "2026-12-21")
    _mk(c, "d1a", "2026-12-19")
    _mk(c, "d2", "2026-12-20", "Completed")
    _mk(c, "d1b", "2026-12-19")

    p1 = c.get(f"/api/v1/tasks/upcoming?today={TODAY}&limit=2").json()
    assert _groups(p1) == [("2026-12-19", ["d1a", "d1b"]), ("2026-12-20", ["d2"])]
    assert p1["next_cursor"] == "2026-12-20"

    p2 = c.get(f"/api/v1/tasks/upcoming?today={TODAY}&limit=2&cursor={p1['next_cursor']}").json()
    assert _groups(p2) == [("2026-12-21", ["d3"])]
    assert p2["next_cursor"] is None

    # Exactly `limit` dates left: no further page.
    p = c.get(f"/api/v1/tasks/upcoming?today={TODAY}&limit=3").json()
    assert len(p["groups"]) == 3 and p["next_cursor"] is None


def test_upcoming_search(auth_client):
    c = auth_client
    _mk(c, "Buy Milk", "2026-12-19")
    _mk(c, "buy bread", "2026-12-22")
    _mk(c, "100% done", "2026-12-20")
    _mk(c, "1000 things", "2026-12-20")
    _mk(c, "buy past", "2026-12-10")

    r = c.get(f"/api/v1/tasks/upcoming?today={TODAY}&q=BUY").json()
    assert _groups(r) == [("2026-12-19", ["Buy Milk"]), ("2026-12-22", ["buy bread"])]

    r = c.get(f"/api/v1/tasks/upcoming?today={TODAY}&q=100%25").json()
    assert _groups(r) == [("2026-12-20", ["100% done"])]

    r = c.get(f"/api/v1/tasks/upcoming?today={TODAY}&date=2026-12-20").json()
    assert _groups(r) == [("2026-12-20", ["100% done", "1000 things"])]

    # Dates that aren't in the future are out of scope.
    r = c.get(f"/api/v1/tasks/upcoming?today={TODAY}&date=2026-12-10").json()
    assert r == {"groups": [], "next_cursor": None}


def test_past_groups_descending(auth_client):
    c = auth_client
    _mk(c, "today", TODAY)
    _mk(c, "d-3", "2026-12-15", "Completed")
    _mk(c, "d-1", "2026-12-17")
    _mk(c, "d-2", "2026-12-16")
    _mk(c, "future", "2026-12-20")

    p1 = c.get(f"/api/v1/tasks/past?today={TODAY}&limit=2").json()
    assert _groups(p1) == [("2026-12-17", ["d-1"]), ("2026-12-16", ["d-2"])]
    assert p1["next_cursor"] == "2026-12-16"

    p2 = c.get(f"/api/v1/tasks/past?today={TODAY}&limit=2&cursor=2026-12-16").json()
    assert _groups(p2) == [("2026-12-15", ["d-3"])]
    assert p2["next_cursor"] is None


def test_view_routes_validation(auth_client):
    c = auth_client
    assert c.get("/api/v1/tasks/home").status_code == 200  # today defaults to server date
    assert c.get("/api/v1/tasks/upcoming?limit=0").status_code == 422
    assert c.get("/api/v1/tasks/past?today=bad").status_code == 422
    t = _mk(c, "x", TODAY)
    assert c.get(f"/api/v1/tasks/{t['id']}").status_code == 200


def test_views_require_auth(client):
    for path in ("home", "upcoming", "past"):
        assert client.get(f"/api/v1/tasks/{path}").status_code == 401
