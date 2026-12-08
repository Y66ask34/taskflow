"""Подключение к БД и управление сессиями SQLAlchemy."""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import DATABASE_URL

# Для SQLite отключаем проверку потока соединения, как требуется FastAPI.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    """Выдаёт сессию БД для запроса и закрывает её после обработки."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
