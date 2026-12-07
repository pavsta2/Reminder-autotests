"""
Загрузка результатов автотестов в Deviniti RTM через REST API.

Алгоритм:
1. Упаковывает report.xml (JUnit XML, сгенерированный pytest --junitxml)
   в ZIP-архив (требование Deviniti API).
2. Отправляет архив через POST /api/v2/automation/import-test-results
   с Bearer-токеном из .env (RTM_API_TOKEN).
3. RTM создаёт Test Execution в проекте RTM_PROJECT_KEY и привязывает
   результаты к существующим Test Case по совпадению ключа в nodeid
   (REMCL-XXXX в имени теста).

Требования:
- report.xml должен быть сгенерирован командой:
    pytest --junitxml=report.xml ...
- В .env заданы: RTM_API_TOKEN, RTM_API_BASE_URL, RTM_PROJECT_KEY.
- Токен должен иметь scope "Automation" (см. README / Project Instructions).
"""
from __future__ import annotations

import logging
import zipfile
from datetime import datetime
from pathlib import Path

import requests

from config.settings import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

JUNIT_XML_PATH = Path("report.xml")
ZIP_ARCHIVE_PATH = Path("report.zip")


def create_zip_archive() -> bool:
    """
    Упаковывает report.xml в ZIP-архив, как того требует RTM API.
    Возвращает True, если архив успешно создан, False — если report.xml
    не найден (в этом случае загрузку продолжать бессмысленно).
    """
    if not JUNIT_XML_PATH.exists():
        logger.error(
            f"Файл {JUNIT_XML_PATH} не найден. "
            "Сначала запусти тесты с флагом --junitxml=report.xml "
            "(или через 'make test-rtm' / 'make test-junit')."
        )
        return False

    with zipfile.ZipFile(ZIP_ARCHIVE_PATH, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(JUNIT_XML_PATH, arcname=JUNIT_XML_PATH.name)
    logger.info(f"✅ Архив {ZIP_ARCHIVE_PATH} успешно создан.")
    return True


def upload_to_rtm() -> None:
    """
    Основной флоу загрузки: упаковка → отправка → логирование результата.
    """
    # ВАЖНО: get_settings() возвращает ЕДИНСТВЕННЫЙ экземпляр Settings
    # (синглтон через @lru_cache), который читает .env и валидирует поля.
    # Обращаться к полям нужно через экземпляр (settings.field), а не
    # через класс (Settings.field) — иначе AttributeError.
    settings = get_settings()

    if not create_zip_archive():
        return

    # Endpoint импорта результатов. Базовый URL зависит от data residency
    # (rtm-us / rtm-eu / rtm-agc) — см. Apps → RTM → … → REST API authentication.
    url = (
        f"{settings.rtm_api_base_url.rstrip('/')}"
        "/api/v2/automation/import-test-results"
    )

    # Имя Test Execution, которое RTM создаст в Jira.
    execution_name = f"Automated Execution - {datetime.now().strftime('%Y-%m-%d %H:%M')}"

    with open(ZIP_ARCHIVE_PATH, "rb") as f:
        files = {"file": (ZIP_ARCHIVE_PATH.name, f, "application/zip")}
        data = {
            "projectKey": settings.rtm_project_key,
            "reportType": "JUNIT",
            "jobUrl": settings.rtm_job_url,
            "name": execution_name,
            # Опционально: можно добавить метки или другие поля Jira
            # для создаваемого Test Execution через testExecutionFields.
            # 'testExecutionFields': '{"fields": {"labels": ["automated", "ui-tests"]}}'
        }

        headers = {
            "Authorization": f"Bearer {settings.rtm_api_token}",
        }

        logger.info(f"Отправка результатов в Deviniti RTM ({url})...")
        logger.info(
            f"  projectKey={settings.rtm_project_key}, "
            f"reportType=JUNIT, name={execution_name!r}"
        )

        try:
            response = requests.post(
                url, headers=headers, files=files, data=data, timeout=60
            )
            response.raise_for_status()

            # API возвращает taskId (строка или JSON с taskId внутри).
            # Точный формат ответа зависит от версии RTM — логируем как есть.
            task_id = response.text.strip().strip('"')
            logger.info(
                f"✅ Задача импорта успешно создана в RTM. "
                f"Task ID: {task_id}"
            )
            logger.info(
                f"Test Execution появится в проекте "
                f"{settings.rtm_project_key} через несколько секунд."
            )
            logger.info(
                f"Ссылка на проект: "
                f"{settings.jira_host}/projects/{settings.rtm_project_key}/"
                f"test-executions"
            )

            # Примечание: при желании здесь можно добавить цикл опроса
            # статуса импорта через GET /api/v2/automation/import-status/{task_id},
            # но для локального запуска обычно достаточно факта успешного
            # приёма запроса сервером.

        except requests.exceptions.HTTPError as e:
            logger.error(f"❌ HTTP-ошибка при загрузке в RTM: {e}")
            if e.response is not None:
                logger.error(f"Статус: {e.response.status_code}")
                logger.error(f"Ответ сервера: {e.response.text}")
            logger.info(
                "Возможные причины: неверный токен, неверный projectKey, "
                "RTM не включён в проекте, нет прав на создание Test Execution."
            )
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Сетевая ошибка при загрузке в RTM: {e}")
        finally:
            # Очистка временного архива.
            if ZIP_ARCHIVE_PATH.exists():
                ZIP_ARCHIVE_PATH.unlink()
                logger.info("Временный архив удалён.")


if __name__ == "__main__":
    upload_to_rtm()
