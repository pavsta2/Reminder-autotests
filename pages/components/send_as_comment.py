"""
Компонент чекбокса "Send as a comment" в модалке создания напоминания.
"""

from __future__ import annotations

from playwright.sync_api import FrameLocator, Page

from config.logger import get_logger


class SendAsCommentComponent:
    """Компонент чекбокса 'Send as comment' в модалке создания напоминания."""

    def __init__(self, page: Page, root: Page | FrameLocator):
        self._page = page
        self._root = root
        self.log = get_logger("SendAsComment")

        # Основной контейнер по data-testid (самый устойчивый локатор)
        self.container = self._root.locator('[data-testid="send-as-comment"]')
        # Сам input чекбокса внутри контейнера
        self.input = self.container.locator('input[type="checkbox"]')
        # Текстовый лейбл рядом с чекбоксом
        self.label = self.container.locator("label")
        # Контейнер тултипа является следующим соседним элементом (following-sibling)
        # и содержит искомый текст в атрибуте aria-label (НАХОДКА 2026-11-27)
        self.tooltip_container = self.container.locator("xpath=following-sibling::div[@aria-label]")
        self.tooltip_icon = self.tooltip_container.locator("svg").first

    def is_checked(self) -> bool:
        """Проверяет, отмечен ли чекбокс."""
        result = self.input.is_checked()
        self.log.debug(f"is_checked → {result}")
        return result

    def is_disabled(self) -> bool:
        """
        Проверяет, задизейблен ли чекбокс.
        Playwright is_disabled() автоматически проверяет и атрибут 'disabled' на input,
        и 'aria-disabled="true"' на родительских обёртках (НАХОДКА 2026-11-27).
        """
        result = self.input.is_disabled()
        self.log.debug(f"is_disabled → {result}")
        return result

    def toggle(self, state: bool) -> None:
        """Устанавливает чекбокс в заданное состояние."""
        self.log.info(f"toggle → state={state}")
        if self.is_checked() != state:
            # Кликаем по контейнеру, а не по маленькому input, для надёжности срабатывания
            self.container.click()
            self._page.wait_for_timeout(200)  # Небольшая задержка для завершения анимации MUI
            self.log.debug("toggle → клик по контейнеру выполнен")
        else:
            self.log.debug("toggle → состояние уже целевое, клик пропущен")

    def press_space(self) -> None:
        """Эмулирует нажатие клавиши Space на сфокусированном чекбоксе."""
        self.log.info("press_space → фокус на input + Space")
        self.input.focus()
        self._page.keyboard.press("Space")
        self._page.wait_for_timeout(200)

    def get_tooltip_text(self) -> str:
        """
        Возвращает текст тултипа. Best-effort проверка с коротким таймаутом.
        НАХОДКА 2026-12-03: get_attribute без timeout= ждёт 30с, если элемента нет.
        Используем count() > 0 и явный короткий таймаут, чтобы не тормозить тест.
        """
        if self.tooltip_container.count() > 0:
            text = self.tooltip_container.get_attribute("aria-label", timeout=1000) or ""
            self.log.debug(f"get_tooltip_text → {text!r}")
            return text
        self.log.debug("get_tooltip_text → контейнер тултипа не найден, возвращаю ''")
        return ""
