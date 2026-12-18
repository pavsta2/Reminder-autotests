"""
ReminderPanel — контекстная секция плагина "Reminder for Jira Cloud"
на странице задачи (issue glance / web panel в сайдбаре "Details").
Кнопка Create в этой секции открывает модалку "New reminder" — это
ОТДЕЛЬНЫЙ компонент, см. pages/components/reminder_modal.py. Используйте
open_create_modal() ниже, чтобы получить Page Object модалки.

НАХОДКИ ПО ВЁРСТКЕ (сохранять при рефакторинге — на них опираются локаторы)

Нет role="region" у САМОЙ app-секции. Секция — это <section> БЕЗ
aria-label/aria-labelledby, поэтому implicit role="region" у неё не
появляется (ARIA spec) — page.get_by_role("region") её не найдёт.
Контейнер ищется как ближайший <section>-предок заголовка:
heading.locator("xpath=ancestor::section[1]").
(Не путать с ОБЁРТКОЙ Apps — у неё role="region" aria-label="Apps section"
ЕСТЬ, см. п.8.)

Заголовок — обычный <h2 data-testid="issue-view-layout-group.common.ui.
collapsible-group-factory.title">. Подтверждено повторно 2026-11-25.

У секции стабильный data-testid с зашитым ARI инсталляции:
"...collapsible-group-factory.context-group-ari:cloud:ecosystem::extension/
<extension_id>/<env_id>/static/issue-context".

Содержимое секции (Create / Tomorrow / In a week / Child Rems / No reminders)
рендерится Forge в <iframe>, который НЕ является потомком <section>: он
лежит в СОСЕДНЕМ div[data-testid="issue-view-layout-group.animated-body"].
Поэтому section.frame_locator("iframe") ничего не находит. iframe ищется
по title="Embedded app content for <extension_id>" + подстроке env_id в src.
Подтверждено повторно 2026-11-25 (в разметке iframe также имеет
data-testid="hosted-resources-iframe" и data-forge-iframe="true", но они
НЕ различают окружения — для этого нужны именно title+src).

Содержимое cross-origin iframe недоступно инструменту живой разведки —
точные role/name кнопок внутри подтверждены только скриншотом/реальным
прогоном Playwright.

МНОЖЕСТВЕННЫЕ ОКРУЖЕНИЯ (2026-11-15, PKP-5; повторно 2026-11-25,
starshinov-dev): на одном инстансе может быть несколько deployment-
окружений аппа. STG/DEV помечены lozenge-бейджем
<span data-testid="forge-ui-extension-title.ui.environment-lozenge.lozenge">
внутри того же <h2> (не aria-hidden) → входит в accessible name.
extension_id у окружений может СОВПАДАТЬ, различается только env_id —
поэтому заголовок матчится ТОЧНО по окружению, а iframe фильтруется
И по title, И по env_id в src. Атрибут id iframe (iFrameResizer0/1/...) —
порядковый номер монтирования, НЕ идентификатор окружения.
На starshinov-dev (2026-11-25) наблюдалось ровно два окружения:
env 63da55c4-... → "Reminder DEV" (раскрыта),
env d58d1f3d-... → "Reminder" (PROD, свёрнута, подзаголовок
"Follow Up Work Items").

has_reminder_with_text() (2026-11-16, REMCL-1038) — подтверждает создание
ремайндера прямо в этой секции, без My reminders/Queue. Разметка строки
созданного ремайндера вживую не снята — ищем по вхождению текста.

ДОБАВЛЕНО (2026-11-25, по обеим присланным разметкам правого сайдбара):
ОБЁРТКА "Apps". В части проектов app-секции лежат не прямо в сайдбаре, а
внутри дополнительной сворачиваемой обёртки Apps:
wrapper: data-testid="work-item-layout.layout-sidebar.ecosystem-apps-wrapper"
тоггл:   data-testid="issue.views.common.collapsible-section.
         ECOSYSTEM_CONTEXT_PANELS.toggle" (aria-expanded / aria-label
         "Expand Apps" ↔ "Collapse Apps")
тело:    при свёрнутой обёртке — <div inert=""> ПУСТОЙ, секций аппов
         в DOM вообще нет; при раскрытой — появляется
         <div role="region" aria-label="Apps section"> с секциями.

ВАЖНО (отдельно подчёркнуто пользователем): обёртка Apps есть НЕ ВО ВСЕХ
проектах. Поэтому expand_apps_wrapper_if_present() — условный и
идемпотентный: нет обёртки → это норма, возвращаем False и ищем секцию
напрямую; обёртка уже раскрыта → не кликаем (повторный клик свернёт).
Вызывается из is_present() и expand(), поэтому существующие фикстуры и
тесты менять не нужно.

ИСПРАВЛЕНО (2026-12-03, по жалобе пользователя на долгие прогоны): таймауты
в expand_apps_wrapper_if_present/is_present/expand пересмотрены.
expand_apps_wrapper_if_present — это ПРОБА наличия обёртки, а не ожидание
её появления. Если тоггла Apps нет на странице (большинство проектов),
мы должны узнать об этом за 500мс, а не за 1500мс. Аналогично, ожидание
монтирования region после клика сокращено с 5с до 2с — содержимое
монтируется быстро, 2с с запасом.

ИСПРАВЛЕНО (2026-12-10, по ручной диагностике пользователя): на инстансах
С обёрткой Apps наблюдается гонка гидратации React. Фокус может установиться
на заголовок секции, но первый клик не срабатывает, так как обработчики
событий ещё не навешаны. Второй клик через ~1 секунду успешно раскрывает
секцию. РЕШЕНИЕ:
1. Дефолтные таймауты is_present()/expand() увеличены с 7000 до 10000 мс.
2. В методе expand() добавлена логика повторного клика: если после первого
клика секция не раскрылась, ждём 800 мс и кликаем второй раз. Это не
замедляет инстансы БЕЗ Apps (там первый клик срабатывает мгновенно), но
гарантирует стабильность на инстансах С Apps.

НАХОДКА 1 (2026-11-25, КРИТИЧНО, исправлено в pages/base_page.py): наш
же BasePage.dismiss_onboarding_overlays() содержал угаданный кандидат
role_button с regex "collapse|minimize|свернуть". В актуальной разметке
тогглы секций имеют aria-label "Collapse Details" / "Collapse Apps" /
"Collapse", поэтому этот кандидат матчил их и КЛИКАЛ — то есть
IssuePage.open() сам сворачивал Details и Apps, а затем тест не находил
секцию Reminder. Кандидат удалён. Это была вторая, более коварная
причина поломки помимо изначально свёрнутой обёртки Apps.

ИСПРАВЛЕНО (2026-11-25): внутри <section> теперь ДВА элемента с ролью
button, а не один:
a) div[role="button"][tabindex="0"][aria-expanded] — обёртка заголовка
   (кликабельная область, видна всегда, является grandparent для <h2>);
b) button[data-testid="issue-view-layout-group.context-panel-chevron"]
   с data-chevron-state="expanded|collapsed" и
   data-chevron-visible="true|false".
Локаторы скоуплены явно. Кликаем по (a), а не по шеврону: у раскрытой
секции шеврон имеет data-chevron-visible="false" (показывается только
по hover), клик по нему нестабилен.

Подзаголовок секции (напр. "Follow Up Work Items", "Linked Objects")
обёрнут в aria-hidden="true" → в accessible name заголовка НЕ входит,
точные regex заголовков им не ломаются. Подтверждено 2026-11-25.
"""

from __future__ import annotations

import re
from typing import Literal

from playwright.sync_api import FrameLocator, Locator, Page

from pages.components.reminder_modal import ReminderModal

Environment = Literal["prod", "stg", "dev"]

# Точное совпадение заголовка секции по окружению.
_ENVIRONMENT_HEADING_RE: dict[Environment, re.Pattern[str]] = {
    "prod": re.compile(r"^Reminder$", re.IGNORECASE),
    "stg": re.compile(r"^Reminder\s+STG$", re.IGNORECASE),
    "dev": re.compile(r"^Reminder\s+DEV$", re.IGNORECASE),
}

# Извлекает И extension id, И env id из data-testid секции.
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

        heading_re = _ENVIRONMENT_HEADING_RE[environment]
        self._heading: Locator = page.get_by_role("heading", name=heading_re)
        self._section: Locator = self._heading.locator("xpath=ancestor::section[1]")

        # (a) Кликабельная обёртка заголовка (grandparent <h2>), видна всегда.
        self._header_toggle: Locator = self._section.locator('[role="button"][aria-expanded]').first

        # (b) Шеврон — несёт data-chevron-state (надёжный признак состояния).
        self._chevron: Locator = self._section.locator(f'[data-testid="{_SECTION_CHEVRON_TESTID}"]').first

        # Тоггл обёртки Apps (может отсутствовать — это норма).
        self._apps_toggle: Locator = page.locator(f'[data-testid="{_APPS_TOGGLE_TESTID}"]')

    # --- Обёртка Apps (условно, есть не во всех проектах) ---

    def expand_apps_wrapper_if_present(self, timeout_ms: int = 500) -> bool:
        """
        Раскрывает обёртку Apps, если она ЕСТЬ и свёрнута.
        Возвращает True, если обёртка присутствует, False — если её нет.
        """
        try:
            self._apps_toggle.wait_for(state="visible", timeout=timeout_ms)
        except Exception:
            return False

        try:
            expanded = self._apps_toggle.get_attribute("aria-expanded", timeout=500)
        except Exception:
            expanded = None

        # Если уже раскрыта — ничего не делаем и НЕ ждём.
        if expanded == "true":
            return True

        # Раскрываем
        try:
            self._apps_toggle.click(timeout=timeout_ms)
        except Exception:
            return True

        # Ждём монтирования region
        try:
            self.page.get_by_role("region", name=_APPS_REGION_NAME_RE).wait_for(state="visible", timeout=2_000)
        except Exception:
            pass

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
            return True
        except Exception:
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
        self.expand_apps_wrapper_if_present()
        # Ждём, пока тоггл станет видимым и интерактивным
        self._header_toggle.wait_for(state="visible", timeout=timeout_ms)

        if self._is_section_expanded():
            return

        # Retry-механизм против гонки гидратации React.
        # max_attempts=3 — этого достаточно для 99% случаев (обычно хватает 2).
        # Если после 3 попыток секция не раскрылась — это реальный баг, и тест
        # должен упасть с понятным сообщением, а не висеть 30 секунд.
        max_attempts = 3
        for _attempt in range(1, max_attempts + 1):
            self._header_toggle.click()
            self.page.wait_for_timeout(800)

            if self._is_section_expanded():
                return
        # Все попытки исчерпаны — явное падение с контекстом
        raise TimeoutError(
            f"Секция Reminder не раскрылась после {max_attempts} попыток клика. "
            f"Возможные причины: баг приложения, React не гидратировался, "
            f"элемент перекрыт оверлеем. Текущее состояние шеврона: "
            f"{self._chevron.get_attribute('data-chevron-state', timeout=500)}"
        )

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
            return self.page.frame_locator(
                f'iframe[title="Embedded app content for {extension_id}"][src*="/{env_id}/"]'
            )
        return self._section.frame_locator("iframe")

    def has_no_reminders_message(self, timeout_ms: int = 5_000) -> bool:
        locator = self.frame.get_by_text("No reminders", exact=False)
        try:
            locator.wait_for(state="visible", timeout=timeout_ms)
            return True
        except Exception:
            return False

    def has_reminder_with_text(self, text: str, timeout_ms: int = 10_000) -> bool:
        locator = self.frame.get_by_text(text, exact=False)
        try:
            locator.first.wait_for(state="visible", timeout=timeout_ms)
            return True
        except Exception:
            return False

    def count_elements(self, css: str) -> int:
        return self.frame.locator(css).count()

    def click_create(self) -> None:
        self.frame.get_by_role("button", name=re.compile("Create", re.IGNORECASE)).click()

    def open_create_modal(self) -> ReminderModal:
        self.click_create()
        modal = ReminderModal(self.page)
        modal.wait_until_ready()
        return modal

    def click_quick_preset(self, label: str) -> None:
        self.frame.get_by_role("button", name=re.compile(re.escape(label), re.IGNORECASE)).click()

    def click_child_reminders(self) -> None:
        self.frame.get_by_role("button", name=re.compile("Child Rem", re.IGNORECASE)).click()
