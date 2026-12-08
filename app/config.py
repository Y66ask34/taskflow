"""Настройки приложения."""
import os
from dotenv import load_dotenv

# Подгружаем локальную конфигурацию, если файл .env существует.
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./taskflow.db")
