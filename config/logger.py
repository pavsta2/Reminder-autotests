"""
Централизованная настройка логгера (loguru).

Уровни логирования:
  - Файл (logs/test_run.log): настраивается через CLI --log-level или env LOG_LEVEL.
    Дефолт: DEBUG (пишется всё).
  - Консоль (stderr): настраивается через env CONSOLE_LOG_LEVEL.
    Дефолт: INFO (чтобы не засорять pytest-вывод).

Примеры использования:
  pytest                              # файл=DEBUG, консоль=INFO
  pytest --log-level=INFO             # файл=INFO,  консоль=INFO
  pytest --log-level=WARNING          # файл=WARNING, консоль=INFO
  LOG_LEVEL=DEBUG pytest              # то же, что дефолт
  CONSOLE_LOG_LEVEL=DEBUG pytest ...  # отладка: всё и в консоли тоже
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from loguru import logger

# Базовый формат: время | уровень | класс PO | сообщение
_CONSOLE_FMT = (
    "<green>{time:HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{extra[class_name]:<25}</cyan> | "
    "<level>{message}</level>"
)

_FILE_FMT = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {extra[class_name]:<25} | {name}:{function}:{line} | {message}"
)

# Валидные уровни loguru (верхний регистр)
_VALID_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def _normalize_level(value: str | None, default: str) -> str:
    """Приводит строку уровня к верхнему регистру и валидирует."""
    if not value:
        return default
    level = value.strip().upper()
    if level not in _VALID_LEVELS:
        raise ValueError(
            f"Недопустимый уровень логирования {value!r}. Допустимые значения: {', '.join(sorted(_VALID_LEVELS))}"
        )
    return level


def setup_logger(
    file_level: str | None = None,
    console_level: str | None = None,
    log_dir: str | Path = "logs",
    log_file: str = "test_run.log",
) -> None:
    """
    Настраивает loguru один раз на сессию.

    Параметры (приоритет: аргумент > env > дефолт):
      file_level    — уровень для файла. Дефолт: DEBUG.
      console_level — уровень для консоли. Дефолт: INFO.
      log_dir       — директория для логов.
      log_file      — имя файла лога.

    Env-переменные:
      LOG_LEVEL          — fallback для file_level.
      CONSOLE_LOG_LEVEL  — fallback для console_level.
    """
    logger.remove()  # убираем дефолтный stderr-handler

    # Разрешаем уровни: аргумент > env > дефолт
    resolved_file_level = _normalize_level(
        file_level or os.environ.get("LOG_LEVEL"),
        default="DEBUG",
    )
    resolved_console_level = _normalize_level(
        console_level or os.environ.get("CONSOLE_LOG_LEVEL"),
        default="INFO",
    )

    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # Консоль — по умолчанию INFO, чтобы не засорять pytest-вывод
    logger.add(
        sys.stderr,
        level=resolved_console_level,
        format=_CONSOLE_FMT,
        colorize=True,
    )

    # Файл — настраиваемый уровень, с ротацией
    logger.add(
        log_path / log_file,
        level=resolved_file_level,
        format=_FILE_FMT,
        rotation="10 MB",
        retention="7 days",
        encoding="utf-8",
    )

    # Короткое сообщение о конфигурации — чтобы в начале прогона было видно,
    # с какими уровнями мы работаем
    logger.bind(class_name="Logger").info(
        f"Логгер настроен: файл={resolved_file_level}, консоль={resolved_console_level}, путь={log_path / log_file}"
    )


def get_logger(class_name: str = "—"):
    """
    Возвращает логгер, привязанный к имени класса Page Object.
    Использование в BasePage:
        self.log = get_logger(type(self).__name__)
    """
    return logger.bind(class_name=class_name)
