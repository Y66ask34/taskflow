"""Маршруты веб-приложения TaskFlow."""
from pathlib import Path
from typing import Annotated
from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Task

APP_DIR = Path(__file__).resolve().parent
STATUSES = {"new", "in_progress", "done"}
app = FastAPI(title="TaskFlow", description="Минимальный сервис управления задачами", version="0.3.0")
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

# Schema changes are applied explicitly through versioned Liquibase migrations.

@app.get("/", response_class=HTMLResponse)
def show_tasks(request: Request, status: str = "", db: Session = Depends(get_db)):
    if status and status not in STATUSES:
        raise HTTPException(status_code=400, detail="Недопустимый статус фильтра")
    query = select(Task).order_by(Task.created_at.desc())
    if status:
        query = query.where(Task.status == status)
    tasks = db.scalars(query).all()
    return templates.TemplateResponse(
        request=request, name="index.html",
        context={"tasks": tasks, "selected_status": status},
    )

@app.post("/tasks")
def create_task(title: str = Form(...), description: str = Form(""), priority: Annotated[int, Form()] = 0, db: Session = Depends(get_db)):
    clean_title = title.strip()
    if not clean_title:
        raise HTTPException(status_code=400, detail="Название задачи обязательно")
    if priority not in {0, 1, 2}:
        raise HTTPException(status_code=400, detail="Недопустимый приоритет")
    db.add(Task(title=clean_title, description=description.strip(), status="new", priority=priority))
    db.commit()
    return RedirectResponse(url="/", status_code=303)

@app.post("/tasks/{task_id}/update")
def update_task(task_id: int, title: str = Form(...), description: str = Form(""),
                status: str = Form("new"), priority: Annotated[int, Form()] = 0, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    clean_title = title.strip()
    if not clean_title:
        raise HTTPException(status_code=400, detail="Название задачи обязательно")
    if status not in STATUSES:
        raise HTTPException(status_code=400, detail="Недопустимый статус задачи")
    if priority not in {0, 1, 2}:
        raise HTTPException(status_code=400, detail="Недопустимый приоритет")
    task.priority = priority
    task.title = clean_title
    task.description = description.strip()
    task.status = status
    db.commit()
    return RedirectResponse(url="/", status_code=303)

@app.post("/tasks/{task_id}/delete")
def delete_task(task_id: int, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    db.delete(task)
    db.commit()
    return RedirectResponse(url="/", status_code=303)

@app.get("/health")
def health_check():
    return {"status": "ok"}
