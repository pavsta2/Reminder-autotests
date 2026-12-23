"""
Общие фикстуры фреймворка: конфигурация, переиспользование сессии браузера
(storage_state) и вложения в Allure при падении теста.
"""

from __future__ import annotations

import os
import re
import traceback
from collections.abc import Iterator
from pathlib import Path

import allure
import pytest
from playwright.sync_api import Browser, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from config.logger import get_logger, setup_logger
from config.settings import Settings, get_settings
from pages.components.child_reminders_modal import ChildRemindersModal
from pages.components.reminder_modal import ReminderModal
from pages.components.reminder_panel import Environment, ReminderPanel
from pages.issue_page import IssuePage
from pages.login_page import LoginPage
from scripts.generate_storage_state import login_and_save_storage_state
from utils.mail_client import MailClient


# ============================================================================
# Глобальная инициализация логгера — вызывается ОДИН РАЗ на сессию,
# ДО сбора тестов. Идеальное место для настройки loguru.
# ============================================================================
def pytest_configure(config: pytest.Config) -> None:
    """
    Хук pytest: вызывается один раз при старте сессии, до сбора тестов.
    Настраивает централизованный логгер (loguru) — вывод в консоль (INFO)
    и в файл logs/test_run.log (DEBUG с ротацией).
    """
    file_level = config.getoption("--custom-log-level", default=None)
    setup_logger(file_level=file_level)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--app-env",
        action="store",
        default="prod",
        choices=["prod", "stg", "dev"],
        help=(
            "Какую инсталляцию аппа Reminder использовать на инстансах с "
            "несколькими одновременно установленными окружениями "
            "(prod/stg/dev, см. ReminderPanel). По умолчанию: prod. "
        ),
    )
    parser.addoption(
        "--issue-key",
        action="store",
        default="CPR1-10",
        help=("Issue key задачи Jira, на странице которой тесты ищут секцию Reminder. По умолчанию: CPR1-10. "),
    )
    parser.addoption(
        "--custom-log-level",
        action="store",
        default=None,
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help=(
            "Уровень логирования для файла logs/test_run.log. "
            "Дефолт: DEBUG (пишется всё). Консоль всегда INFO, "
            "если не переопределено env CONSOLE_LOG_LEVEL."
        ),
    )


def pytest_make_parametrize_id(config: pytest.Config, val: object, argname: str) -> str | None:
    if argname == "case_id" and isinstance(val, str) and val.startswith("REMCL-"):
        return val
    return None


# ============================================================================
# Фикстуры конфигурации
# ============================================================================
@pytest.fixture(scope="session")
def settings() -> Settings:
    return get_settings()


@pytest.fixture(scope="session")
def app_env(request: pytest.FixtureRequest) -> Environment:
    return request.config.getoption("--app-env")


@pytest.fixture(scope="session")
def issue_key(request: pytest.FixtureRequest) -> str:
    return request.config.getoption("--issue-key")


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args: dict, settings: Settings) -> dict:
    args = dict(browser_type_launch_args)
    if settings.browser_channel:
        args["channel"] = settings.browser_channel
    return args


# ============================================================================
# УЛУЧШЕННАЯ функция проверки валидности storage_state.
# Проверяет НЕ ТОЛЬКО URL, но и наличие формы логина на странице.
# ============================================================================
def _storage_state_is_valid(browser: Browser, storage_state_path: Path, *, target_url: str) -> bool:
    """
    Проверяет валидность storage_state, открывая target_url и ожидая
    завершения всех JS-редиректов.
    Проверка идёт в три этапа:
     1. Ждём 3 секунды появления id.atlassian.com в URL (стандартный редирект).
     2. Проверяем, что URL не содержит признаков страницы логина.
     3. Проверяем наличие формы логина на странице (для SSO-инстансов).
    """
    if not storage_state_path.exists():
        return False

    context = browser.new_context(storage_state=str(storage_state_path))
    try:
        page = context.new_page()
        page.goto(target_url, wait_until="domcontentloaded", timeout=20_000)

        # Этап 1: Ждём 3 секунды — достаточно для JS-редиректа на логин.
        try:
            page.wait_for_url(
                re.compile(r"id\.atlassian\.com"),
                timeout=3_000,
            )
            # wait_for_url завершился успешно → редирект на логин произошёл
            return False
        except PlaywrightTimeoutError:
            # Таймаут → редиректа на id.atlassian.com НЕ произошло
            pass

        # Этап 2: Проверяем, что URL не содержит признаков страницы логина
        if "id.atlassian.com" in page.url:
            return False

        # Этап 3: Проверяем наличие формы логина на странице
        # ВАЖНО: если страница начала навигацию (редирект) в момент evaluate(),
        # Playwright выбросит ошибку "Execution context was destroyed".
        # Это явный признак того, что сессия невалидна.
        try:
            has_login_form = page.evaluate("""
                () => {
                    const emailInput = document.querySelector(
                        'input[type="email"], input[name="username"], input[name="email"]'
                    );
                    const passwordInput = document.querySelector('input[type="password"]');
                    const loginForm = document.querySelector(
                        'form[action*="login"], form[action*="auth"], form[id*="login"]'
                    );
                    return !!(emailInput || passwordInput || loginForm);
                }
            """)
            if has_login_form:
                return False
        except Exception:
            # Если evaluate() упал из-за навигации (редиректа) или другой ошибки —
            # это явный признак того, что сессия невалидна
            return False

        # Если ни один признак проблемы не обнаружен — сессия валидна
        return True
    finally:
        context.close()


def _session_is_valid(browser: Browser, settings: Settings) -> bool:
    """Sanity-проверка сессии ОБЫЧНОГО тестового пользователя."""
    return _storage_state_is_valid(browser, settings.storage_state_path, target_url=settings.my_reminders_url)


def _session_is_valid_for_issue(browser: Browser, settings: Settings, issue_key: str) -> bool:
    """
    Проверка сессии на странице ЗАДАЧИ (а не My Reminders).
    ВАЖНО (2026-12-19): страница My Reminders при протухшей сессии может
    зависнуть на белом экране без редиректа на id.atlassian.com, что даёт
    ложноположительный результат. Проверка на странице задачи надёжнее,
    потому что именно на странице задачи тест будет работать.
    """
    return _storage_state_is_valid(browser, settings.storage_state_path, target_url=settings.issue_url(issue_key))


@pytest.fixture(scope="session")
def _ensured_storage_state(browser: Browser, settings: Settings, issue_key: str) -> Path:
    """
    Гарантирует валидный storage_state. Проверка валидности выполняется
    на странице задачи (а не My Reminders), потому что именно на странице
    задачи тест будет работать.
    """
    if _session_is_valid_for_issue(browser, settings, issue_key):
        return settings.storage_state_path

    if os.environ.get("SKIP_AUTO_LOGIN"):
        pytest.fail(
            "storage_state отсутствует или протух "
            f"({settings.storage_state_path}), а SKIP_AUTO_LOGIN=1 — "
            "автологин отключён. Сгенерируйте сессию вручную: "
            "python -m scripts.generate_storage_state (см. README)."
        )

    login_and_save_storage_state(settings, browser=browser)

    if not _session_is_valid_for_issue(browser, settings, issue_key):
        pytest.fail(
            "Не удалось автоматически получить валидную сессию "
            f"({settings.storage_state_path}) даже после попытки логина. "
            "Проверьте креды в .env и попробуйте запустить вручную: "
            "python -m scripts.generate_storage_state (см. README)."
        )
    return settings.storage_state_path


@pytest.fixture(scope="session")
def browser_context_args(
    browser_context_args: dict,
    settings: Settings,
    _ensured_storage_state: Path,
) -> dict:
    return {
        **browser_context_args,
        "locale": "ru-RU",
        "timezone_id": "Europe/Moscow",
        "storage_state": str(_ensured_storage_state),
    }


# ============================================================================
# Фикстуры страниц
# ============================================================================
@pytest.fixture
def issue_page(page: Page, app_env: Environment) -> IssuePage:
    return IssuePage(page, environment=app_env)


@pytest.fixture
def login_page(page: Page) -> LoginPage:
    return LoginPage(page)


@pytest.fixture
def fresh_page(browser: Browser, browser_context_args: dict) -> Iterator[Page]:
    args = dict(browser_context_args)
    args.pop("storage_state", None)
    context = browser.new_context(**args)
    page = context.new_page()
    yield page
    context.close()


# ============================================================================
# Второй тестовый пользователь: БЕЗ права 'Ability to create reminders
# for groups or roles' (см. REMCL-1076/1079/1065)
# ============================================================================
@pytest.fixture(scope="session")
def _ensured_without_group_reminder_permission_storage_state(
    browser: Browser, settings: Settings, issue_key: str
) -> Path | None:
    if not settings.has_user_without_group_reminder_permission_credentials():
        return None

    state_path = settings.without_group_reminder_permission_storage_state_path
    target_url = settings.issue_url(issue_key)  # ← используем метод settings

    if _storage_state_is_valid(browser, state_path, target_url=target_url):
        return state_path

    login_and_save_storage_state(
        settings,
        browser=browser,
        email=settings.jira_user_without_group_reminder_permission_email,
        password=(settings.jira_user_without_group_reminder_permission_password.get_secret_value()),
        storage_state_path=state_path,
        account_label="пользователя без права на групповые ремайндеры",
    )

    if not _storage_state_is_valid(browser, state_path, target_url=target_url):
        pytest.fail(
            "Не удалось автоматически получить валидную сессию пользователя "
            f"без права на групповые ремайндеры ({state_path}) даже после "
            "попытки логина. Проверьте JIRA_USER_WITHOUT_GROUP_REMINDER"
            "_PERMISSION_EMAIL/_PASSWORD в .env и попробуйте запустить вручную: "
            "python -m scripts.generate_storage_state "
            "--as=without_group_reminder_permission (см. README)."
        )
    return state_path


@pytest.fixture
def user_without_group_reminder_permission_page(
    browser: Browser,
    _ensured_without_group_reminder_permission_storage_state: Path | None,
) -> Iterator[Page]:
    if _ensured_without_group_reminder_permission_storage_state is None:
        pytest.skip(
            "JIRA_USER_WITHOUT_GROUP_REMINDER_PERMISSION_EMAIL/_PASSWORD не "
            "заданы в .env — тест, которому нужна отдельная сессия "
            "пользователя без права на групповые ремайндеры, пропущен "
            "(см. REMCL-1076/1079/1065 и .env.example)."
        )

    context = browser.new_context(
        locale="ru-RU",
        timezone_id="Europe/Moscow",
        storage_state=str(_ensured_without_group_reminder_permission_storage_state),
    )
    page = context.new_page()
    yield page
    context.close()


@pytest.fixture
def issue_page_as_user_without_group_reminder_permission(
    user_without_group_reminder_permission_page: Page, app_env: Environment
) -> IssuePage:
    """
    IssuePage, открываемый пользователем без права на групповые ремайндеры.
    ДОБАВЛЕНА диагностика: если браузер попал на страницу авторизации,
     сразу выбрасываем понятную ошибку, а не позволяем тесту искать секцию
     Reminder на странице логина и падать с непонятным AssertionError.
    """
    # ДОБАВЛЕНО: Диагностика URL перед возвратом IssuePage
    current_url = user_without_group_reminder_permission_page.url
    if "id.atlassian.com" in current_url:
        raise RuntimeError(
            f"Браузер попал на страницу авторизации ({current_url}) "
            "под вторым пользователем. Storage state второго пользователя "
            "протух или не используется. Фикстура "
            "_ensured_without_group_reminder_permission_storage_state "
            "должна была это исправить. Если ошибка повторяется, удалите "
            "файл auth/user_without_group_reminder_permission_state.json "
            "вручную и запустите тест снова."
        )
    return IssuePage(user_without_group_reminder_permission_page, environment=app_env)


# ============================================================================
# Почта: проверка РЕАЛЬНОЙ доставки письма (REMCL-1114 и т.п.)
# ============================================================================
@pytest.fixture
def mail_client(settings: Settings) -> MailClient:
    if not settings.has_mail_imap_credentials():
        pytest.skip(
            "MAIL_IMAP_HOST/_LOGIN/_PASSWORD не заданы в .env — тест, "
            "которому нужна проверка реальной доставки письма по IMAP, "
            "пропущен (см. README)."
        )
    return MailClient(settings)


# ============================================================================
# Allure: скриншот и HTML-дамп страницы при падении теста
# ============================================================================
def _get_page_even_if_setup_failed(item) -> Page | None:
    page = item.funcargs.get("page")
    if page is not None:
        return page

    fixturedefs = item._fixtureinfo.name2fixturedefs.get("page")
    if not fixturedefs:
        return None

    for fixturedef in reversed(fixturedefs):
        cached = getattr(fixturedef, "cached_result", None)
        if cached is not None:
            return cached[0]
    return None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    Хук pytest: при падении теста/фикстуры:
      1) Логирует ошибку в test_run.log (компактный traceback только из проекта).
      2) Прикладывает к Allure скриншот, HTML-дамп и URL страницы.
    """
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)

    if report.when not in ("setup", "call") or not report.failed:
        return

    page = _get_page_even_if_setup_failed(item)

    # ====================================================================
    # 1. Логируем падение теста в test_run.log (компактный формат)
    # ====================================================================
    error_log = get_logger("PytestHook")

    error_parts = [
        f"❌ ТЕСТ УПАЛ [{report.when}]",
        f"  Тест: {item.nodeid}",
    ]

    if call.excinfo is not None:
        exc_type = call.excinfo.typename
        exc_value = call.excinfo.value

        # Убираем ANSI escape-последовательности и берём только первую строку
        import re as _re

        clean_message = _re.sub(r"\x1b\[[0-9;]*m", "", str(exc_value))
        first_line = clean_message.split("\n")[0].strip()

        error_parts.append(f"  Тип: {exc_type}")
        error_parts.append(f"  Сообщение: {first_line}")

        # Компактный traceback: ТОЛЬКО кадры из проекта
        tb_lines = traceback.format_exception(call.excinfo.type, call.excinfo.value, call.excinfo.tb)

        # Жёсткие маркеры "это НЕ наш код" — отсекаем всё, что их содержит
        _EXCLUDE_MARKERS = (".venv/", "site-packages/", "/lib/python", "<frozen ")

        # Маркеры "это наш код" — путь должен содержать хотя бы один
        _PROJECT_MARKERS = (
            "/pages/",
            "/tests/",
            "/fixtures/",
            "/config/",
            "/utils/",
            "/scripts/",
            "/conftest.py",
        )

        short_tb = []
        last_was_project_file = False

        for line in tb_lines:
            stripped = line.rstrip()
            if not stripped:
                continue

            # Убираем ANSI escape-последовательности
            clean_line = _re.sub(r"\x1b\[[0-9;]*m", "", stripped)

            # Строка "File ..." — извлекаем путь и проверяем
            if clean_line.lstrip().startswith("File "):
                # Отсекаем site-packages / .venv / stdlib
                if any(marker in clean_line for marker in _EXCLUDE_MARKERS):
                    last_was_project_file = False
                    continue
                # Оставляем только если путь содержит маркер проекта
                if any(marker in clean_line for marker in _PROJECT_MARKERS):
                    short_tb.append(clean_line)
                    last_was_project_file = True
                else:
                    last_was_project_file = False
            # Строка кода (не "File ...") — добавляем только если предыдущая File была из проекта
            elif last_was_project_file:
                short_tb.append(clean_line)

        if short_tb:
            error_parts.append("  Traceback (проект):")
            for line in short_tb[-10:]:  # Ограничиваем 10 строками
                error_parts.append(f"    {line}")

    error_message = "\n".join(error_parts)
    error_log.error(error_message)

    # ====================================================================
    # 2. Allure: скриншот + HTML-дамп + URL страницы при падении
    # ====================================================================
    if page is None:
        return

    try:
        allure.attach(
            page.screenshot(full_page=True),
            name="screenshot",
            attachment_type=allure.attachment_type.PNG,
        )
    except Exception:
        pass

    try:
        allure.attach(
            page.content(),
            name="page-source",
            attachment_type=allure.attachment_type.HTML,
        )
    except Exception:
        pass

    try:
        allure.attach(page.url, name="url", attachment_type=allure.attachment_type.TEXT)
    except Exception:
        pass


# ============================================================================
# Фикстура модалки Reminder с диагностикой URL
# ============================================================================
@pytest.fixture
def reminder_modal(issue_page: IssuePage, issue_key: str) -> ReminderModal:
    """
    Открывает страницу задачи, разворачивает секцию Reminder и открывает
    модалку создания ремайндера.
    ДОБАВЛЕНА диагностика: если браузер попал на страницу авторизации,
     сразу выбрасываем понятную ошибку, а не позволяем тесту искать секцию
     Reminder на странице логина и падать с таймаутом.
    """
    issue_page.open(issue_key)

    # ДОБАВЛЕНО: Диагностика URL
    current_url = issue_page.page.url
    if "id.atlassian.com" in current_url:
        raise RuntimeError(
            f"Браузер попал на страницу авторизации ({current_url}). "
            "Storage state протух или не используется. Фикстура "
            "_ensured_storage_state должна была это исправить. "
            "Если ошибка повторяется, удалите файл auth/user_state.json "
            "вручную и запустите тест снова."
        )

    issue_page.reminder_panel.expand()
    modal = issue_page.reminder_panel.open_create_modal()
    return modal


@pytest.fixture
def reminder_panel(issue_page: IssuePage, issue_key: str) -> ReminderPanel:
    """
    Открывает страницу задачи, разворачивает секцию Reminder и возвращает
    компонент ReminderPanel (без открытия какой-либо модалки).

    Используется для тестов, которым нужен доступ к секции Reminder
    (например, проверка состояния кнопки Child Rems, tooltip и т.п.),
    но не требуется модалка создания/редактирования ремайндера.

    ДОБАВЛЕНА диагностика: если браузер попал на страницу авторизации,
    сразу выбрасываем понятную ошибку, а не позволяем тесту искать секцию
    Reminder на странице логина и падать с таймаутом.
    """
    issue_page.open(issue_key)

    # Диагностика URL
    current_url = issue_page.page.url
    if "id.atlassian.com" in current_url:
        raise RuntimeError(
            f"Браузер попал на страницу авторизации ({current_url}). "
            "Storage state протух или не используется. Фикстура "
            "_ensured_storage_state должна была это исправить. "
            "Если ошибка повторяется, удалите файл auth/user_state.json "
            "вручную и запустите тест снова."
        )

    issue_page.reminder_panel.expand()
    return issue_page.reminder_panel


# ============================================================================
# Фикстура модалки Child Reminders
# ============================================================================
@pytest.fixture
def child_reminders_modal(issue_page: IssuePage, issue_key: str) -> ChildRemindersModal:
    """
    Открывает страницу задачи, разворачивает секцию Reminder и открывает
    форму Child Reminders.
    ДОБАВЛЕНА диагностика: если браузер попал на страницу авторизации,
    сразу выбрасываем понятную ошибку, а не позволяем тесту искать секцию
    Reminder на странице логина и падать с таймаутом.
    """
    issue_page.open(issue_key)

    # Диагностика URL
    current_url = issue_page.page.url
    if "id.atlassian.com" in current_url:
        raise RuntimeError(
            f"Браузер попал на страницу авторизации ({current_url}). "
            "Storage state протух или не используется. Фикстура "
            "_ensured_storage_state должна была это исправить. "
            "Если ошибка повторяется, удалите файл auth/user_state.json "
            "вручную и запустите тест снова."
        )

    issue_page.reminder_panel.expand()
    modal = issue_page.reminder_panel.open_child_reminders_modal()
    return modal
