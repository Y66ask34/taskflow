"""Unit checks invoke application functions with a mocked persistence boundary."""
from datetime import datetime, timezone
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app import database
from app.main import create_task, delete_task, update_task
from app.models import Task, utc_now

pytestmark = pytest.mark.unit


def test_utc_now_is_aware_utc():
    before = datetime.now(timezone.utc)
    value = utc_now()
    assert value.tzinfo == timezone.utc
    assert before <= value <= datetime.now(timezone.utc)


def test_create_trims_text_and_sets_new_status():
    db = Mock()
    response = create_task(title="  Report  ", description="  Notes  ", db=db)
    task = db.add.call_args.args[0]
    assert (task.title, task.description, task.status) == ("Report", "Notes", "new")
    db.commit.assert_called_once_with()
    assert response.status_code == 303


@pytest.mark.parametrize("title", ["", " ", "\t"])
def test_create_rejects_blank_title(title):
    db = Mock()
    with pytest.raises(HTTPException) as error:
        create_task(title=title, description="", db=db)
    assert error.value.status_code == 400
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_update_missing_task_is_404():
    db = Mock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as error:
        update_task(999, title="Updated", description="", status="new", db=db)
    assert error.value.status_code == 404
    db.commit.assert_not_called()


def test_update_rejects_invalid_status_without_commit():
    db = Mock()
    db.get.return_value = Task(id=1, title="Original", description="", status="new")
    with pytest.raises(HTTPException) as error:
        update_task(1, title="Updated", description="", status="invalid", db=db)
    assert error.value.status_code == 400
    assert db.get.return_value.title == "Original"
    db.commit.assert_not_called()


def test_delete_missing_task_is_404():
    db = Mock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as error:
        delete_task(999, db=db)
    assert error.value.status_code == 404
    db.delete.assert_not_called()


def test_delete_removes_selected_task_and_commits():
    db = Mock()
    task = Task(id=1, title="Remove", description="", status="new")
    db.get.return_value = task
    assert delete_task(1, db=db).status_code == 303
    db.delete.assert_called_once_with(task)
    db.commit.assert_called_once_with()


def test_get_db_closes_session_on_error(monkeypatch):
    session = Mock()
    monkeypatch.setattr(database, "SessionLocal", lambda: session)
    generator = database.get_db()
    assert next(generator) is session
    with pytest.raises(RuntimeError):
        generator.throw(RuntimeError("simulated request failure"))
    session.close.assert_called_once_with()
