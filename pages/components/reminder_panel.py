"""
ReminderPanel — контекстная секция плагина "Reminder for Jira Cloud"
на странице задачи (issue glance / web panel в сайдбаре "Details").
Кнопка Create в этой секции открывает модалку "New reminder" — это
ОТДЕЛЬНЫЙ компонент, см. pages/components/reminder_modal.py. Используйте
open_create_modal() ниже, чтобы получить Page Object модалки.

НАХОДКИ ПО ВЁРСТКЕ (сохранять при рефакторинге — на них опираются локаторы)
[... весь существующий docstring без изменений ...]
"""

from __future__ import annotations

import re
import time
from typing import Literal

from playwright.sync_api import FrameLocator, Locator, Page

from config.logger import get_logger
from pages.components.child_reminders_modal import ChildRemindersModal
from pages.components.reminder_modal import ReminderModal

Environment = Literal["prod", "stg", "dev"]

# Точное совпадение заголовка секции по окружению.
_ENVIRONMENT_HEADING_RE: dict[Environment, re.Pattern[str]] = {
    "prod": re.compile(r"^Reminder$", re.IGNORECASE),
    "stg": re.compile(r"^Reminder\s+STG$", re.IGNORECASE),
    "dev": re.compile(r"^Reminder\s+DEV$", re.IGNORECASE),
}

# Извлекает И extension_id, И env_id из data-testid секции.
_SECTION_TESTID_IDS_RE = re.compile(r"extension/([0-9a-fA-F-]+)/([0-9a-fA-F-]+)/")

# --- Обёртка Apps ---
_APPS_TOGGLE_TESTID = "issue.views.common.collapsible-section.ECOSYSTEM_CONTEXT_PANELS.toggle"
_APPS_REGION_NAME_RE = re.compile(r"^Apps section$", re.IGNORECASE)
_SECTION_CHEVRON_TESTID = "issue-view-layout-group.context-panel-chevron"


class ReminderPanel:
    """
    Компонент: контекстная секция Reminder в сайдбаре Details страницы задачи.
    """

    def __init__(self, page: Page, environment: Environment = "prod") -> None:
        self.page = page
        self.environment = environment
        self.log = get_logger("ReminderPanel")

        heading_re = _ENVIRONMENT_HEADING_RE[environment]
        self._heading: Locator = page.get_by_role("heading", name=heading_re)
        self._section: Locator = self._heading.locator("xpath=ancestor::section[1]")

        # (a) Кликабельная обёртка заголовка (grandparent <h2>), видна всегда.
        self._header_toggle: Locator = self._section.locator('[role="button"][aria-expanded]').first
        # (b) Шеврон — несёт data-chevron-state (надёжный признак состояния).
        self._chevron: Locator = self._section.locator(f'[data-testid="{_SECTION_CHEVRON_TESTID}"]').first
        # Тоггл обёртки Apps (может отсутствовать — это норма).
        self._apps_toggle: Locator = page.locator(f'[data-testid="{_APPS_TOGGLE_TESTID}"]')

        self.log.debug(f"ReminderPanel: инициализация (environment={environment!r})")

    # --- Обёртка Apps (условно, есть не во всех проектах) ---
    def expand_apps_wrapper_if_present(self, timeout_ms: int = 500) -> bool:
        """
        Раскрывает обёртку Apps, если она ЕСТЬ и свёрнута.
        Возвращает True, если обёртка присутствует, False — если её нет.
        """
        try:
            self._apps_toggle.wait_for(state="visible", timeout=timeout_ms)
        except Exception:
            self.log.debug("expand_apps_wrapper_if_present → обёртка Apps отсутствует")
            return False

        try:
            expanded = self._apps_toggle.get_attribute("aria-expanded", timeout=500)
        except Exception:
            expanded = None

        # Если уже раскрыта — ничего не делаем и НЕ ждём.
        if expanded == "true":
            self.log.debug("expand_apps_wrapper_if_present → обёртка Apps уже раскрыта")
            return True

        # Раскрываем
        try:
            self._apps_toggle.click(timeout=timeout_ms)
            self.log.info("expand_apps_wrapper_if_present → клик по тогглу Apps (раскрытие)")
        except Exception:
            self.log.debug("expand_apps_wrapper_if_present → клик не удался, возвращаем True")
            return True

        # Ждём монтирования region
        try:
            self.page.get_by_role("region", name=_APPS_REGION_NAME_RE).wait_for(state="visible", timeout=2_000)
            self.log.debug("expand_apps_wrapper_if_present → region 'Apps section' смонтирован")
        except Exception:
            self.log.debug("expand_apps_wrapper_if_present → region не появился за 2с")

        return True

    # --- Базовое наличие / разворот секции ---
    def is_present(self, timeout_ms: int = 10_000) -> bool:
        """
        Есть ли контекстная секция Reminder на странице задачи.
        ИСПРАВЛЕНО (2026-12-10): таймаут увеличен с 7000 до 10000 мс для
        компенсации задержек гидратации React на инстансах с обёрткой Apps.
        """
        self.expand_apps_wrapper_if_present()
        try:
            self._heading.first.wait_for(state="visible", timeout=timeout_ms)
            self.log.debug(f"is_present → True (environment={self.environment!r})")
            return True
        except Exception:
            self.log.debug(f"is_present → False (environment={self.environment!r})")
            return False

    def _is_section_expanded(self) -> bool:
        """Раскрыта ли сама секция Reminder."""
        try:
            if self._chevron.count() > 0:
                state = self._chevron.get_attribute("data-chevron-state", timeout=500)
                if state in ("expanded", "collapsed"):
                    return state == "expanded"
        except Exception:
            pass

        try:
            return self._header_toggle.get_attribute("aria-expanded", timeout=500) == "true"
        except Exception:
            return False

    def expand(self, timeout_ms: int = 10_000) -> None:
        """
        Разворачивает секцию Reminder, если она ещё свёрнута.
        ИСПРАВЛЕНО (2026-12-10):
        1. Таймаут увеличен с 7000 до 10000 мс.
        2. Добавлена логика повторного клика: если после первого клика секция
        не раскрылась (гонка гидратации React на инстансах с Apps), ждём 800 мс
        и кликаем второй раз. На инстансах без Apps первый клик срабатывает
        мгновенно, и повторный не выполняется.
        """
        self.log.info(f"expand → начало (environment={self.environment!r})")
        self.expand_apps_wrapper_if_present()

        # Ждём, пока тоггл станет видимым и интерактивным
        self._header_toggle.wait_for(state="visible", timeout=timeout_ms)

        if self._is_section_expanded():
            self.log.debug("expand → секция уже раскрыта, клик не нужен")
            return

        # Retry-механизм против гонки гидратации React.
        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            self.log.debug(f"expand → попытка клика {attempt}/{max_attempts}")
            self._header_toggle.click()
            self.page.wait_for_timeout(800)

            if self._is_section_expanded():
                self.log.info(f"expand → секция раскрыта (попытка {attempt})")
                return

        # Все попытки исчерпаны — явное падение с контекстом
        try:
            chevron_state = self._chevron.get_attribute("data-chevron-state", timeout=500)
        except Exception:
            chevron_state = "unknown"

        error_msg = (
            f"Секция Reminder не раскрылась после {max_attempts} попыток клика. "
            f"Возможные причины: баг приложения, React не гидратировался, "
            f"элемент перекрыт оверлеем. Текущее состояние шеврона: {chevron_state}"
        )
        self.log.error(f"expand → {error_msg}")
        raise TimeoutError(error_msg)

    # --- Содержимое внутри iframe ---
    def _extension_and_env_id(self) -> tuple[str, str] | None:
        try:
            test_id = self._section.get_attribute("data-testid", timeout=1_000) or ""
        except Exception:
            return None

        match = _SECTION_TESTID_IDS_RE.search(test_id)
        return (match.group(1), match.group(2)) if match else None

    @property
    def frame(self) -> FrameLocator:
        ids = self._extension_and_env_id()
        if ids:
            extension_id, env_id = ids
            # ИСПРАВЛЕНО (2026-12-24): используем .locator().first.content_frame
            # вместо .frame_locator(), чтобы избежать strict mode violation,
            # когда Forge оставляет "призрачный" preloading iframe с тем же title и src.
            # ВАЖНО: content_frame — это СВОЙСТВО (property), а не метод! Скобки () НЕ нужны.
            return self.page.locator(
                f'iframe[title="Embedded app content for {extension_id}"][src*="/{env_id}/"]'
            ).first.content_frame
        return self._section.frame_locator("iframe")

    def has_no_reminders_message(self, timeout_ms: int = 5_000) -> bool:
        locator = self.frame.get_by_text("No reminders", exact=False)
        try:
            locator.wait_for(state="visible", timeout=timeout_ms)
            self.log.debug("has_no_reminders_message → True")
            return True
        except Exception:
            self.log.debug("has_no_reminders_message → False")
            return False

    def has_reminder_with_text(self, text: str, timeout_ms: int = 10_000) -> bool:
        locator = self.frame.get_by_text(text, exact=False)
        try:
            locator.first.wait_for(state="visible", timeout=timeout_ms)
            self.log.debug(f"has_reminder_with_text → True (text={text!r})")
            return True
        except Exception:
            self.log.debug(f"has_reminder_with_text → False (text={text!r})")
            return False

    def count_elements(self, css: str) -> int:
        return self.frame.locator(css).count()

    def click_create(self) -> None:
        self.log.info("click_create → клик по кнопке Create")
        self.frame.get_by_role("button", name=re.compile("Create", re.IGNORECASE)).click()

    def open_create_modal(self) -> ReminderModal:
        self.log.info("open_create_modal → открытие модалки New reminder")
        self.click_create()
        modal = ReminderModal(self.page)
        modal.wait_until_ready()
        self.log.debug("open_create_modal ← модалка готова")
        return modal

    def click_quick_preset(self, label: str) -> None:
        self.log.info(f"click_quick_preset → {label!r}")
        self.frame.get_by_role("button", name=re.compile(re.escape(label), re.IGNORECASE)).click()

    # =========================================================================
    # КНОПКА CHILD REMS — с асинхронной стабилизацией состояния
    # =========================================================================
    # ИСПРАВЛЕНО (2026-12-24): после раскрытия секции кнопка Child Rems
    # сначала рендерится в состоянии disabled, затем в течение 1-2 секунд
    # происходит асинхронная проверка наличия дочерних задач (API-запрос
    # внутри iframe), и только потом кнопка переключается в финальное
    # состояние (enabled если есть дочерние задачи, disabled если нет).
    #
    # Если тест проверяет состояние кнопки сразу после раскрытия секции,
    # он может поймать промежуточное disabled-состояние и сделать ложный
    # вывод о том, что у задачи нет дочерних задач.
    #
    # МЕТОД _wait_for_child_rems_button_state_stable():
    # 1. Начальная пауза 500мс — даём UI время на рендер кнопки.
    # 2. Polling с интервалом 200мс.
    # 3. Состояние считается стабильным, когда оно не меняется в течение
    #    2 секунд непрерывного наблюдения (10 проверок по 200мс).
    # 4. Максимальный таймаут 5 секунд.
    # =========================================================================

    def _wait_for_child_rems_button_state_stable(self, timeout_ms: int = 5_000) -> None:
        """
        Ждёт стабилизации состояния кнопки Child Rems.

        ПОЧЕМУ ЭТО НУЖНО (2026-12-24):
        После раскрытия секции Reminder кнопка Child Rems сначала рендерится
        в состоянии disabled, затем в течение 1-2 секунд происходит асинхронная
        проверка наличия дочерних задач (API-запрос внутри iframe), и только
        потом кнопка переключается в финальное состояние (enabled если есть
        дочерние задачи, disabled если нет).

        Если тест проверяет состояние кнопки сразу после раскрытия секции,
        он может поймать промежуточное disabled-состояние и сделать ложный
        вывод о том, что у задачи нет дочерних задач.

        МЕТОД:
        1. Начальная пауза 500мс — даём UI время на рендер кнопки.
        2. Polling с интервалом 200мс.
        3. Состояние считается стабильным, когда оно не меняется в течение
           2 секунд непрерывного наблюдения (10 проверок по 200мс).
        4. Максимальный таймаут 5 секунд.

        Это гарантирует, что мы не вернём управление prematurely, пока
        асинхронная проверка наличия дочерних задач ещё не завершилась.
        """
        self.log.debug("_wait_for_child_rems_button_state_stable → начало")

        child_rems_btn = self.frame.get_by_role("button", name="Child Rems", exact=True)
        child_rems_btn.wait_for(state="visible", timeout=5_000)

        # Начальная пауза перед polling.
        # Даём UI время на рендер кнопки и начало асинхронной проверки.
        self.page.wait_for_timeout(500)

        start_time = time.monotonic()
        timeout_sec = timeout_ms / 1000.0

        last_state: bool | None = None
        stable_count = 0
        # 10 проверок × 200мс = 2 секунды непрерывного наблюдения
        required_stable_checks = 10
        poll_interval_ms = 200

        while (time.monotonic() - start_time) < timeout_sec:
            try:
                current_state = child_rems_btn.is_enabled()
            except Exception:
                current_state = None

            if current_state == last_state:
                stable_count += 1
                if stable_count >= required_stable_checks:
                    elapsed_ms = int((time.monotonic() - start_time) * 1000)
                    self.log.debug(
                        f"_wait_for_child_rems_button_state_stable → "
                        f"состояние стабилизировалось: enabled={current_state} "
                        f"(за {elapsed_ms}мс, {stable_count} проверок)"
                    )
                    return
            else:
                # Состояние изменилось — сбрасываем счётчик
                stable_count = 1
                last_state = current_state
                self.log.debug(
                    f"_wait_for_child_rems_button_state_stable → состояние изменилось: enabled={current_state}"
                )

            self.page.wait_for_timeout(poll_interval_ms)

        elapsed_ms = int((time.monotonic() - start_time) * 1000)
        self.log.warning(
            f"_wait_for_child_rems_button_state_stable → "
            f"таймаут {timeout_ms}мс (прошло {elapsed_ms}мс), "
            f"последнее состояние: enabled={last_state}, "
            f"стабильных проверок: {stable_count}/{required_stable_checks}"
        )

    def open_child_reminders_modal(self) -> ChildRemindersModal:
        self.log.info("open_child_reminders_modal → начало")
        self.expand()
        self._wait_for_child_rems_button_state_stable()

        child_rems_btn = self.frame.get_by_role("button", name="Child Rems", exact=True)
        child_rems_btn.wait_for(state="visible", timeout=5_000)

        if not child_rems_btn.is_enabled():
            raise RuntimeError("Кнопка Child Rems disabled")

        # ЗАПОМИНАЕМ количество iframe ДО клика
        iframes_before = self.page.locator('iframe[title^="Embedded app content for "]').count()
        self.log.debug(f"open_child_reminders_modal → iframe до клика: {iframes_before}")

        self.log.info("open_child_reminders_modal → клик по кнопке 'Child Rems'")
        child_rems_btn.click()

        # ЖДЁМ появления НОВОГО iframe (количество увеличилось)
        self.page.wait_for_timeout(1_000)  # Даём время на рендер

        iframes_after = self.page.locator('iframe[title^="Embedded app content for "]').count()
        self.log.debug(f"open_child_reminders_modal → iframe после клика: {iframes_after}")

        if iframes_after <= iframes_before:
            raise RuntimeError(
                "Новый iframe не появился после клика по кнопке Child Rems. "
                "Возможно, модалка открывается в том же iframe (inline-форма)."
            )

        # НОВЫЙ iframe — это последний в списке (индекс iframes_after - 1)
        new_iframe = self.page.locator('iframe[title^="Embedded app content for "]').nth(iframes_after - 1)
        new_frame = new_iframe.content_frame

        # Проверяем, что в новом iframe есть заголовок "Child reminders"
        header = new_frame.locator("h2").filter(has_text=re.compile(r"child\s*reminders", re.IGNORECASE)).first

        try:
            header.wait_for(state="visible", timeout=5_000)
            self.log.info("open_child_reminders_modal ← форма найдена в новом iframe")
            return ChildRemindersModal(self.page, new_frame)
        except Exception:
            raise RuntimeError(
                "Новый iframe появился, но не содержит заголовок 'Child reminders'. Возможно, это не тот iframe."
            ) from None

    def is_child_rems_button_disabled(self) -> bool:
        """
        Проверяет, заблокирована ли кнопка Child Rems.
        Возвращает True, если кнопка disabled.

        ИСПРАВЛЕНО (2026-12-24): добавлен вызов _wait_for_child_rems_button_state_stable()
        перед проверкой состояния, чтобы избежать ложного срабатывания на промежуточном
        disabled-состоянии во время асинхронной проверки наличия дочерних задач.
        """
        self.expand()
        self._wait_for_child_rems_button_state_stable()

        child_rems_btn = self.frame.get_by_role("button", name="Child Rems", exact=True)
        child_rems_btn.wait_for(state="visible", timeout=5_000)

        is_disabled = not child_rems_btn.is_enabled()
        self.log.debug(f"is_child_rems_button_disabled → {is_disabled}")
        return is_disabled

    def get_child_rems_button_tooltip(self) -> str:
        """
        Наводит курсор на кнопку Child Rems и возвращает текст tooltip.
        Используется для проверки tooltip на disabled-кнопке.

        ИСПРАВЛЕНО (2026-12-24): добавлен вызов _wait_for_child_rems_button_state_stable()
        перед наведением курсора, чтобы tooltip появился для финального состояния кнопки.
        """
        self.expand()
        self._wait_for_child_rems_button_state_stable()

        child_rems_btn = self.frame.get_by_role("button", name="Child Rems", exact=True)
        child_rems_btn.wait_for(state="visible", timeout=5_000)

        self.log.info("get_child_rems_button_tooltip → наведение курсора")
        child_rems_btn.hover()

        # Ждем появления tooltip (MUI Tooltip рендерится в портал)
        tooltip = self.frame.get_by_role("tooltip")
        try:
            tooltip.wait_for(state="visible", timeout=2_000)
            text = tooltip.text_content(timeout=2_000) or ""
            self.log.debug(f"get_child_rems_button_tooltip → {text!r}")
            return text
        except Exception:
            self.log.debug("get_child_rems_button_tooltip → tooltip не найден")
            return ""
