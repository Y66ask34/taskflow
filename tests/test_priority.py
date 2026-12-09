"""Regression coverage for the versioned priority column."""
import pytest
from sqlalchemy import func, select
from app.database import SessionLocal
from app.models import Task

pytestmark = pytest.mark.integration

@pytest.mark.parametrize("priority", [0, 1, 2])
def test_create_priority(client, priority):
    response = client.post("/tasks", data={"title": "Priority", "priority": priority}, follow_redirects=False)
    assert response.status_code == 303
    with SessionLocal() as session:
        task = session.scalars(select(Task)).one()
        assert task.priority == priority
        assert task.description == ""
    assert "Приоритет" in client.get("/").text

@pytest.mark.parametrize("priority", [-1, 3])
def test_invalid_priority_does_not_write(client, priority):
    assert client.post("/tasks", data={"title": "Invalid", "priority": priority}).status_code == 400
    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(Task)) == 0

def test_update_priority(client, db):
    task = Task(title="Update", description="", status="new", priority=0)
    db.add(task)
    db.commit()
    response = client.post(f"/tasks/{task.id}/update", data={"title": "Update", "status": "new", "priority": 2}, follow_redirects=False)
    assert response.status_code == 303
    with SessionLocal() as session:
        assert session.get(Task, task.id).priority == 2
