import sqlite3

import pytest

from app import create_app


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture
def client(db_path):
    app = create_app(db_path)
    app.config["TESTING"] = True
    return app.test_client()


def add_job(client, **overrides):
    data = {
        "company": "Acme",
        "role": "SWE Intern",
        "status": "Applied",
        "date_applied": "2026-11-01",
        "link": "https://example.com/job",
        "notes": "",
    }
    data.update(overrides)
    return client.post("/add", data=data, follow_redirects=True)


def test_empty_list(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"No applications yet" in response.data


def test_add_job_shows_in_list(client):
    response = add_job(client)
    assert response.status_code == 200
    assert b"Acme" in response.data
    assert b"SWE Intern" in response.data


def test_add_requires_company(client):
    response = add_job(client, company="  ")
    assert response.status_code == 400
    assert b"Company is required" in response.data


def test_add_rejects_unsafe_link(client):
    response = add_job(client, link="javascript:alert(1)")
    assert response.status_code == 400
    assert b"Link must start with" in response.data


def test_add_rejects_bad_date(client):
    response = add_job(client, date_applied="not-a-date")
    assert response.status_code == 400


def test_edit_job(client):
    add_job(client)
    response = client.post(
        "/edit/1",
        data={"company": "Acme Corp", "role": "SWE Intern", "status": "Interview",
              "date_applied": "2026-11-01", "link": "", "notes": "Phone screen Monday"},
        follow_redirects=True,
    )
    assert b"Acme Corp" in response.data
    assert b"Acme Corp" in client.get("/?status=Interview").data


def test_edit_missing_job_returns_404(client):
    assert client.get("/edit/999").status_code == 404


def test_delete_job(client):
    add_job(client)
    response = client.post("/delete/1", follow_redirects=True)
    assert b"No applications yet" in response.data


def test_search_and_filter(client):
    add_job(client, company="Acme")
    add_job(client, company="Globex", status="Offer")
    searched = client.get("/?q=glob").data
    assert b"Globex" in searched and b"Acme" not in searched
    filtered = client.get("/?status=Applied").data
    assert b"Acme" in filtered and b"Globex" not in filtered


def test_status_api_updates_job(client):
    add_job(client)
    response = client.post("/api/jobs/1/status", json={"status": "Offer"})
    assert response.status_code == 200
    assert response.get_json() == {"id": 1, "status": "Offer"}
    assert b"Acme" in client.get("/?status=Offer").data


def test_status_api_rejects_invalid_status(client):
    add_job(client)
    assert client.post("/api/jobs/1/status", json={"status": "Hired!!"}).status_code == 400
    assert client.post("/api/jobs/1/status", data="not json").status_code == 400


def test_status_api_missing_job_returns_404(client):
    assert client.post("/api/jobs/42/status", json={"status": "Offer"}).status_code == 404


def test_stats_interview_rate(client):
    add_job(client, company="Acme", status="Applied")
    add_job(client, company="Globex", status="Interview")
    add_job(client, company="Initech", status="Wishlist")  # not sent yet, so not counted
    response = client.get("/stats")
    assert response.status_code == 200
    assert b"50%" in response.data


def test_board_groups_by_status(client):
    add_job(client, company="Acme", status="Interview")
    response = client.get("/board")
    assert response.status_code == 200
    assert b'data-status="Interview"' in response.data
    assert b"Acme" in response.data


def test_follow_up_flag_after_two_weeks(client, db_path):
    add_job(client)
    assert b"Follow up" not in client.get("/").data

    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE jobs SET updated_at = '2020-01-01'")
    assert b"Follow up" in client.get("/").data
