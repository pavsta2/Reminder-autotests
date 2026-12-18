"""
LoginPage — страница авторизации Jira Cloud (id.atlassian.com).

Найдено при живом исследовании (сессия Claude in Chrome / built-in browser,
инстанс https://starshinov-release.atlassian.net, 2026-11-11):

1. Переход на {host}/browse/{issue_key} неавторизованным пользователем
   редиректит на https://id.atlassian.com (форма в два шага: email -> password).
2. После email+пароль Atlassian почти всегда присылает одноразовый код на
   почту пользователя («Вам отправлен код по электронной почте») — 6 отдельных
   однобуквенных/одноцифровых полей с accessible-name вида
   "Please enter OTP character N" (эти лейблы на английском независимо от
   локали интерфейса — удобно для устойчивого локатора).
3. Диалог предложения включить двухфакторную аутентификацию появляется для
   новых браузерных профилей/сессий (не появился в первой сессии разведки
   через browser-pane с уже знакомым Atlassian браузером, но появился при
   первом реальном прогоне через чистый Chrome-профиль). Текст кнопки
   отказа подтверждён реальным прогоном (headed, 2026-11-12):
   "Продолжить без двухфакторной аутентификации".

Дополнено по итогам первого реального прогона через Playwright (не через
browser-pane, настоящий Chrome): кнопка подтверждения OTP имеет стабильный
id `#otp-submit`. Важно: этот виджет в некоторых случаях САМ сабмитится,
как только заполнены все 6 полей (кнопка в этот момент может уже быть
disabled/удалена из DOM) — поэтому клик по ней не должен блокировать тест
надолго, если он не удался.
"""

from __future__ import annotations

import re

from playwright.sync_api import Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from config.settings import get_settings
from pages.base_page import BasePage

_settings = get_settings()
_OTP_LABEL_RE = re.compile(r"OTP character", re.IGNORECASE)

_DECLINE_2FA_TEXTS = [
    "Продолжить без двухфакторной аутентификации",
    "Not now",
    "Remind me later",
    "Skip for now",
    "Continue without two-factor authentication",
    "Не сейчас",
    "Напомнить позже",
    "Пропустить",
]


class LoginPage(BasePage):
    """Страница логина Atlassian ID (id.atlassian.com)."""

    def __init__(self, page: Page) -> None:
        super().__init__(page)

        # НАХОДКА (2026-12-16): ADS Text Field требует реальных клавиатурных событий.
        # Используем прямой CSS-селектор по data-testid (надёжнее, чем get_by_test_id).
        # .first гарантирует отсутствие Strict Mode Violation.
        self._email_input = page.locator('[data-testid="username"]').first
        self._password_input = page.locator('[data-testid="password"]').first
        self._submit_button = page.locator('[data-testid="login-submit-idf-testid"]').first
        self._otp_inputs = page.get_by_role("textbox", name=_OTP_LABEL_RE)

    def open(self) -> None:
        if "id.atlassian.com" not in self.page.url:
            self.goto(_settings.jira_host)
        self._email_input.wait_for(state="visible", timeout=15_000)

    def fill_email(self, email: str) -> None:
        # Диагностика: скриншот и дамп состояния элемента
        self.page.screenshot(path="debug_before_email.png")
        print(f"DEBUG: URL = {self.page.url}")
        print(f"DEBUG: Email input count = {self._email_input.count()}")
        print(f"DEBUG: Email input visible = {self._email_input.is_visible()}")
        print(f"DEBUG: Email input enabled = {self._email_input.is_enabled()}")

        # КРИТИЧНО: ADS Text Field не реагирует на fill(), нужна эмуляция реального ввода
        self._email_input.wait_for(state="visible", timeout=10_000)
        self._email_input.click()
        # press_sequentially эмулирует посимвольный ввод с задержкой,
        # что триггерит все необходимые React-события (onChange, onInput и т.д.)
        self._email_input.press_sequentially(email, delay=30)
        self._submit_button.click()

    def fill_password(self, password: str) -> None:
        self._password_input.wait_for(state="visible", timeout=10_000)
        self._password_input.click()
        self._password_input.press_sequentially(password, delay=30)
        self._submit_button.click()

    def login_with_password(self, email: str, password: str) -> None:
        self.fill_email(email)
        self.fill_password(password)

    def is_email_verification_required(self, timeout_ms: int = 5_000) -> bool:
        return self.is_visible(self._otp_inputs.first, timeout_ms=timeout_ms)

    def enter_email_verification_code(self, code: str) -> None:
        code = code.strip()
        boxes = self._otp_inputs
        count = boxes.count()
        if count == 0:
            raise AssertionError("Поля ввода email-кода не найдены на странице")
        if len(code) != count:
            raise ValueError(f"Код подтверждения должен содержать {count} символ(ов), получено: {len(code)!r}")

        for i in range(count):
            boxes.nth(i).fill(code[i])

        submit = self.page.locator("#otp-submit")
        if submit.count() == 0:
            submit = self._submit_button

        try:
            submit.first.click(timeout=5_000)
        except PlaywrightTimeoutError:
            pass

    def decline_two_factor_prompt_if_present(self, timeout_ms: int = 3_000) -> bool:
        for text in _DECLINE_2FA_TEXTS:
            button = self.page.get_by_role("button", name=text, exact=False)
            if self.click_if_visible(button, timeout_ms=timeout_ms):
                return True
        return False

    def is_logged_in(self, timeout_ms: int | None = None) -> bool:
        try:
            self.page.wait_for_url(
                re.compile(re.escape(_settings.jira_host)),
                timeout=timeout_ms or self.timeout,
            )
            return True
        except Exception:
            return _settings.jira_host in self.current_url
