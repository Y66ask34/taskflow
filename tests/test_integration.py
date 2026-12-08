"""Integration checks use FastAPI HTTP routing and a real isolated PostgreSQL."""
import pytest
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Task

pytestmark = pytest.mark.integration


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_empty_list(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "TaskFlow" in response.text
    assert 'action="/tasks/' not in response.text


def test_create_and_list_task(client):
    response = client.post("/tasks", data={"title": "  First  ", "description": "  Notes  "}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    page = client.get("/").text
    assert 'value="First"' in page
    assert "Notes" in page
    with SessionLocal() as session:
        task = session.scalars(select(Task)).one()
        assert (task.title, task.description, task.status) == ("First", "Notes", "new")
        assert task.created_at is not None


def test_update_content(client, db):
    task = Task(title="Before", description="Old", status="new")
    db.add(task)
    db.commit()
    response = client.post(f"/tasks/{task.id}/update", data={"title": "  After  ", "description": "  Updated  ", "status": "in_progress"}, follow_redirects=False)
    assert response.status_code == 303
    with SessionLocal() as session:
        updated = session.get(Task, task.id)
        assert (updated.title, updated.description, updated.status) == ("After", "Updated", "in_progress")


@pytest.mark.parametrize("status", ["new", "in_progress", "done"])
def test_allowed_statuses(client, db, status):
    task = Task(title="Status", description="", status="new")
    db.add(task)
    db.commit()
    response = client.post(f"/tasks/{task.id}/update", data={"title": "Status", "description": "", "status": status}, follow_redirects=False)
    assert response.status_code == 303
    with SessionLocal() as session:
        assert session.get(Task, task.id).status == status


def test_blank_create_does_not_write(client):
    response = client.post("/tasks", data={"title": "   ", "description": "Ignored"})
    assert response.status_code == 400
    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(Task)) == 0


def test_invalid_update_does_not_change_data(client, db):
    task = Task(title="Original", description="Original notes", status="new")
    db.add(task)
    db.commit()
    response = client.post(f"/tasks/{task.id}/update", data={"title": "Changed", "description": "Changed", "status": "invalid"})
    assert response.status_code == 400
    with SessionLocal() as session:
        saved = session.get(Task, task.id)
        assert (saved.title, saved.description, saved.status) == ("Original", "Original notes", "new")


@pytest.mark.parametrize("operation", ["update", "delete"])
def test_missing_task_is_404(client, operation):
    response = client.post(f"/tasks/999/{operation}", data={"title": "Missing", "description": "", "status": "new"})
    assert response.status_code == 404


def test_delete_keeps_other_tasks(client, db):
    first = Task(title="Remove", description="", status="new")
    second = Task(title="Keep", description="", status="new")
    db.add_all([first, second])
    db.commit()
    response = client.post(f"/tasks/{first.id}/delete", follow_redirects=False)
    assert response.status_code == 303
    with SessionLocal() as session:
        assert session.get(Task, first.id) is None
        assert session.get(Task, second.id).title == "Keep"


@pytest.mark.parametrize("status", ["new", "in_progress", "done"])
def test_filter_by_status(client, db, status):
    for candidate in ["new", "in_progress", "done"]:
        db.add(Task(title="Filter_" + candidate, description="", status=candidate))
    db.commit()
    response = client.get("/", params={"status": status})
    assert response.status_code == 200
    for candidate in ["new", "in_progress", "done"]:
        assert ('value="Filter_' + candidate + '"' in response.text) == (candidate == status)
    all_tasks = client.get("/").text
    assert all('value="Filter_' + candidate + '"' in all_tasks for candidate in ["new", "in_progress", "done"])


def test_invalid_filter_is_400(client):
    assert client.get("/", params={"status": "invalid"}).status_code == 400
