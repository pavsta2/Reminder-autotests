"""
Page Object Component для работы с формой Child Reminders.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from playwright.sync_api import FrameLocator, Page

from config.logger import get_logger

if TYPE_CHECKING:
    pass


class ChildRemindersModal:
    """Компонент модального окна/формы Child Reminders."""

    def __init__(self, page: Page, frame: FrameLocator) -> None:
        self.page = page
        self.frame = frame  # ← Принимаем готовый FrameLocator от ReminderPanel
        self.log = get_logger(type(self).__name__)

        # =====================================================================
        # ЛОКАТОРЫ
        # =====================================================================
        self._header = self.frame.locator("h2").filter(has_text=re.compile(r"child\s*reminders", re.IGNORECASE)).first
        self._empty_state_text = self.frame.get_by_text("There are no child reminders so far")
        self._table = self.frame.locator("table.MuiTable-root")

        self._work_items_input = self.frame.get_by_role("combobox", name="Work items")
        self._recipients_input = self.frame.get_by_role("combobox", name="Recipients")
        self._add_button = self.frame.locator('[data-testid="child-add"] button')

        self._when_mode_select = self.frame.get_by_role("combobox", name="When")
        self._date_time_input = self.frame.get_by_placeholder("dd/MMM/yy HH:mm")
        self._repeat_toggle = self.frame.locator('[data-testid="when-repeat"] input[type="checkbox"]')

        self._send_as_comment_checkbox = self.frame.get_by_role("checkbox", name="Send as a comment")

        self._cancel_button = self.frame.get_by_role("button", name="Cancel")
        self._submit_button = self.frame.locator('[data-testid="child-save"] button')

        self.log.debug("ChildRemindersModal: инициализация завершена")

    # ... (остальные методы is_open, get_header_text и т.д. остаются без изменений) ...

    def is_open(self) -> bool:
        try:
            self._header.wait_for(state="visible", timeout=3_000)
            self.log.debug("is_open → True")
            return True
        except Exception:
            self.log.debug("is_open → False")
            return False

    def get_header_text(self) -> str:
        text = self._header.text_content(timeout=3_000) or ""
        self.log.debug(f"get_header_text → {text!r}")
        return text
