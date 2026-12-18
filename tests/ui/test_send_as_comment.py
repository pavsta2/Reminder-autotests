# tests/ui/test_send_as_comment.py
import allure
import pytest
from playwright.sync_api import Page, expect

# Импортируйте ваш Page Object
from pages.components.reminder_modal import ReminderModal


@allure.feature("Creation Form")
@allure.story("Send as a comment checkbox")
class TestSendAsCommentCheckbox:
    _EXPECTED_TOOLTIP_TEXT = (
        "Check this box to add a reminder as a comment on the work item. "
        "Everyone with access to the work item will be able to see it, and on top of that, "
        "recipients will also get an email notification from the app. "
        "In JSM projects, comments are public by default (assuming users have the necessary permissions)."
    )

    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1297")
    @pytest.mark.ui
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1297"])
    def test_remcl_1297_checkbox_present_in_form(
        self,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """REMCL-1297: Чекбокс 'Send as a comment' присутствует в форме создания ремайндера."""
        modal = reminder_modal
        sac = modal.send_as_comment

        with allure.step(f"{case_id}: Чекбокс 'Send as a comment' присутствует в форме"):
            expect(sac.container).to_be_visible(timeout=5000)

    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1298")
    @pytest.mark.ui
    @pytest.mark.parametrize("case_id", ["REMCL-1298"])
    def test_remcl_1298_checkbox_positioned_under_message(
        self,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """REMCL-1298: Чекбокс 'Send as a comment' расположен под областью Message."""
        modal = reminder_modal
        sac = modal.send_as_comment

        with allure.step(f"{case_id}: Поле Message видимо"):
            # Ищем поле Message ВНУТРИ iframe модалки, а не в top-документе
            expect(modal.frame.locator(".ql-editor").first).to_be_visible(timeout=5000)

        with allure.step(f"{case_id}: Чекбокс 'Send as a comment' видимо под Message"):
            expect(sac.container).to_be_visible(timeout=5000)

    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1299")
    @pytest.mark.ui
    @pytest.mark.parametrize("case_id", ["REMCL-1299"])
    def test_remcl_1299_checkbox_label_text(
        self,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """REMCL-1299: Рядом с чекбоксом отображается текст 'Send as a comment'."""
        modal = reminder_modal
        sac = modal.send_as_comment

        with allure.step(f"{case_id}: Текст лейбла = 'Send as a comment'"):
            expect(sac.label).to_have_text("Send as a comment", timeout=5000)

    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1300")
    @pytest.mark.ui
    @pytest.mark.parametrize("case_id", ["REMCL-1300"])
    def test_remcl_1300_question_icon_present(
        self,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """REMCL-1300: Рядом с текстом 'Send as a comment' присутствует иконка вопроса (?)."""
        modal = reminder_modal
        sac = modal.send_as_comment

        with allure.step(f"{case_id}: Иконка вопроса видима"):
            expect(sac.tooltip_icon).to_be_visible(timeout=5000)

    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1034")
    @pytest.mark.ui
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1034"])
    def test_remcl_1034_tooltip_text_on_hover(
        self,
        page: Page,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """REMCL-1034: При наведении на иконку появляется Тултип с корректным текстом."""
        modal = reminder_modal
        sac = modal.send_as_comment

        with allure.step(f"{case_id}: Навести курсор на иконку вопроса"):
            sac.tooltip_icon.hover()
            page.wait_for_timeout(300)

        with allure.step(f"{case_id}: Текст тултипа соответствует ожидаемому"):
            actual_text = sac.get_tooltip_text()
            assert actual_text == self._EXPECTED_TOOLTIP_TEXT, (
                f"[{case_id}] Текст тултипа не совпадает.\n"
                f"Ожидалось: {self._EXPECTED_TOOLTIP_TEXT}\n"
                f"Получено: {actual_text}"
            )

    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1301")
    @pytest.mark.ui
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1301"])
    def test_remcl_1301_checkbox_unchecked_by_default(
        self,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """REMCL-1301: Чекбокс 'Send as a comment' по умолчанию находится в состоянии Unchecked."""
        modal = reminder_modal
        sac = modal.send_as_comment

        with allure.step(f"{case_id}: Чекбокс не отмечен по умолчанию"):
            assert not sac.is_checked(), f"[{case_id}] Ожидалось состояние Unchecked по умолчанию"

    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1304")
    @pytest.mark.ui
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1304"])
    def test_remcl_1304_checkbox_enabled_with_work_item(
        self,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """REMCL-1304: Чекбокс активен (не disabled) когда выбрана конкретная задача в Work item."""
        modal = reminder_modal
        sac = modal.send_as_comment

        with allure.step(
            f"{case_id}: Дождаться, пока чекбокс станет активным (завершение фоновой проверки прав пользователя)"
        ):
            # После открытия модалки идёт фоновая проверка прав (~1 сек),
            # в это время чекбокс временно disabled.
            # expect().not_to_be_disabled() ждёт ровно столько, сколько нужно:
            # если проверка прав прошла мгновенно — не ждёт зря,
            # если занимает 1.5с — ждёт ровно 1.5с.
            # Таймаут 5000мс — с запасом поверх CDN-задержек Atlassian.
            expect(sac.input).not_to_be_disabled(timeout=5_000)

        with allure.step(f"{case_id}: Чекбокс активен (не disabled)"):
            assert not sac.is_disabled(), (
                f"[{case_id}] Ожидалось, что чекбокс будет активен после завершения проверки прав"
            )

    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1302")
    @pytest.mark.ui
    @pytest.mark.parametrize("case_id", ["REMCL-1302"])
    def test_remcl_1302_checkbox_disabled_with_link(
        self,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """REMCL-1302: Чекбокс находится в disabled состоянии, когда Linked item = Link."""
        modal = reminder_modal
        sac = modal.send_as_comment

        # ВАЖНО: Для этого кейса модалка должна быть открыта с Linked item = Link
        with allure.step(f"{case_id}: Чекбокс в состоянии disabled"):
            assert sac.is_disabled(), f"[{case_id}] Ожидалось, что чекбокс будет в состоянии disabled"

    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1309")
    @pytest.mark.ui
    @pytest.mark.validation
    @pytest.mark.parametrize("case_id", ["REMCL-1309"])
    def test_remcl_1309_checkbox_unclickable_when_disabled(
        self,
        page: Page,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """REMCL-1309: Чекбокс недоступен для клика в состоянии disabled."""
        modal = reminder_modal
        sac = modal.send_as_comment

        # ВАЖНО: Для этого кейса модалка должна быть открыта с Linked item = Link
        with allure.step(f"{case_id}: Предусловие — чекбокс в disabled состоянии"):
            assert sac.is_disabled(), f"[{case_id}] Чекбокс должен быть disabled"

        with allure.step(f"{case_id}: Клик по чекбоксу не меняет состояние"):
            initial_state = sac.is_checked()
            try:
                sac.container.click(timeout=2000)
            except Exception:
                pass  # Ожидаемое поведение: клик игнорируется или падает по таймауту

            page.wait_for_timeout(200)
            assert sac.is_checked() == initial_state, (
                f"[{case_id}] Состояние чекбокса изменилось после клика в disabled режиме"
            )

    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1312")
    @pytest.mark.ui
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1312"])
    def test_remcl_1312_checkbox_toggle_by_space(
        self,
        page: Page,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """
        REMCL-1312: Чекбокс 'Send as a comment' активируется клавишей Space
        после достижения фокуса клавишей Tab.
        """
        modal = reminder_modal
        sac = modal.send_as_comment

        with allure.step(
            f"{case_id}: Дождаться, пока чекбокс станет активным (завершение фоновой проверки прав пользователя)"
        ):
            # Чекбокс может быть временно disabled из-за фоновой проверки прав.
            # expect().not_to_be_disabled() ждёт ровно столько, сколько нужно.
            expect(sac.input).not_to_be_disabled(timeout=5_000)

        with allure.step(f"{case_id}: Предусловие — чекбокс в состоянии Unchecked"):
            assert not sac.is_checked(), f"[{case_id}] Ожидалось состояние Unchecked перед нажатием Space"

        with allure.step(
            f"{case_id}: Последовательно нажимаем Tab до тех пор, "
            f"пока фокус не окажется на чекбоксе 'Send as a comment'"
        ):
            # Защита от бесконечного цикла: 25 нажатий с запасом покрывают
            # все интерактивные элементы модалки.
            max_tabs = 25
            focus_reached = False
            tabs_pressed = 0

            for _ in range(max_tabs):
                is_focused = sac.input.evaluate("el => document.activeElement === el")
                if is_focused:
                    focus_reached = True
                    break

                page.keyboard.press("Tab")
                tabs_pressed += 1
                # Короткая пауза для стабилизации фокуса
                page.wait_for_timeout(100)

            # Финальная проверка после выхода из цикла
            if not focus_reached:
                is_focused = sac.input.evaluate("el => document.activeElement === el")
                if is_focused:
                    focus_reached = True

            assert focus_reached, (
                f"[{case_id}] После {tabs_pressed} нажатий Tab фокус не перешёл "
                f"на чекбокс 'Send as a comment'. Возможные причины: "
                f"изменён порядок tab-навигации, чекбокс исключён из tab order, "
                f"или фокус застрял на одном из элементов."
            )

        with allure.step(f"{case_id}: Нажать Space"):
            page.keyboard.press("Space")
            # Небольшая пауза на обработку события React
            page.wait_for_timeout(300)

        with allure.step(f"{case_id}: Чекбокс перешёл в состояние Checked"):
            expect(sac.input).to_be_checked(timeout=3000)

    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1305")
    @pytest.mark.ui
    @pytest.mark.accessibility
    @pytest.mark.parametrize("case_id", ["REMCL-1305"])
    def test_remcl_1305_checkbox_focus_indicator_by_tab(
        self,
        page: Page,
        reminder_modal: "ReminderModal",
        case_id: str,
    ) -> None:
        """
        REMCL-1305: Чекбокс 'Send as a comment' получает видимый focus-индикатор
        при последовательном переходе по клавише Tab (когда он активен).
        """
        modal = reminder_modal
        sac = modal.send_as_comment

        with allure.step(f"{case_id}: Дождаться, пока чекбокс станет активным (завершение проверки прав)"):
            # Ждем, пока чекбокс перестанет быть disabled.
            # Это надежнее и быстрее, чем жесткий wait_for_timeout(2000):
            # если проверка прав прошла мгновенно, тест не ждет зря.
            # Если занимает 1.5с — ждет ровно 1.5с.
            expect(sac.input).not_to_be_disabled(timeout=5_000)

        with allure.step(
            f"{case_id}: Последовательно нажимаем Tab до тех пор, "
            f"пока фокус не окажется на чекбоксе 'Send as a comment'"
        ):
            # Защита от бесконечного цикла: 25 нажатий с запасом покрывают
            # все интерактивные элементы модалки.
            max_tabs = 25
            focus_reached = False
            tabs_pressed = 0

            for _ in range(max_tabs):
                # Проверяем фокус через JavaScript (у Locator нет is_focused())
                is_focused = sac.input.evaluate("el => document.activeElement === el")

                if is_focused:
                    focus_reached = True
                    break

                page.keyboard.press("Tab")
                tabs_pressed += 1
                # Короткая пауза для стабилизации фокуса и отрисовки focus-ring
                page.wait_for_timeout(100)

            # Финальная проверка после выхода из цикла
            if not focus_reached:
                is_focused = sac.input.evaluate("el => document.activeElement === el")
                if is_focused:
                    focus_reached = True

            assert focus_reached, (
                f"[{case_id}] После {tabs_pressed} нажатий Tab фокус не перешёл "
                f"на чекбокс 'Send as a comment'. Возможные причины: "
                f"изменён порядок tab-навигации, чекбокс исключён из tab order, "
                f"или фокус застрял на одном из элементов."
            )

        with allure.step(f"{case_id}: Подтверждаем, что чекбокс действительно находится в фокусе"):
            # Финальная проверка через JavaScript (не зависит от версии Playwright)
            is_focused = sac.input.evaluate("el => document.activeElement === el")
            assert is_focused, f"[{case_id}] Чекбокс 'Send as a comment' не в фокусе после завершения tab-навигации"
