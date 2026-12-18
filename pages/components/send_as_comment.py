from playwright.sync_api import FrameLocator, Page


class SendAsCommentComponent:
    """Компонент чекбокса 'Send as a comment' в модалке создания напоминания."""

    def __init__(self, page: Page, root: Page | FrameLocator):
        self._page = page
        self._root = root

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
        return self.input.is_checked()

    def is_disabled(self) -> bool:
        # Playwright is_disabled() автоматически проверяет и атрибут 'disabled' на input,
        # и 'aria-disabled="true"' на родительских обёртках (НАХОДКА 2026-11-27)
        return self.input.is_disabled()

    def toggle(self, state: bool) -> None:
        """Устанавливает чекбокс в заданное состояние."""
        if self.is_checked() != state:
            # Кликаем по контейнеру, а не по маленькому input, для надёжности срабатывания
            self.container.click()
            self._page.wait_for_timeout(200)  # Небольшая задержка для завершения анимации MUI

    def press_space(self) -> None:
        """Эмулирует нажатие клавиши Space на сфокусированном чекбоксе."""
        self.input.focus()
        self._page.keyboard.press("Space")
        self._page.wait_for_timeout(200)

    def get_tooltip_text(self) -> str:
        """Возвращает текст тултипа. Best-effort проверка с коротким таймаутом."""
        # НАХОДКА 2026-12-03: get_attribute без timeout= ждёт 30с, если элемента нет.
        # Используем count() > 0 и явный короткий таймаут, чтобы не тормозить тест.
        if self.tooltip_container.count() > 0:
            return self.tooltip_container.get_attribute("aria-label", timeout=1000) or ""
        return ""
