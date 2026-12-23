"""
Тесты формы Child Reminders (модальное окно дочерних напоминаний).
Источник test-кейсов: rtm-issues-export.csv, RTM Node "Child rem form open (v.2.X.X)"

СТРУКТУРА ТЕСТОВ (разделение по предусловиям):
==============================================
Класс TestChildRemsButtonDisabledState (задача БЕЗ дочерних задач):
  ✅ REMCL-1294: Кнопка Child Rems disabled, если у задачи нет дочерних задач
  ✅ REMCL-2144: Tooltip на disabled-кнопке содержит определенный текст
  ✅ REMCL-2151: Клик по disabled-кнопке не открывает окно

Класс TestChildRemsFormOpening (задача С дочерними задачами + Advanced подписка):
  ✅ REMCL-1295: Кнопка Child Rems активна, если у задачи есть дочерние задачи
  ✅ REMCL-1296: Клик по активной кнопке открывает модальное окно
  ✅ REMCL-1390: Заголовок формы - "Child Reminders"

КЛЮЧ ЗАДАЧИ:
============
Передаётся через CLI-опцию --issue-key (см. conftest.py).
- Для TestChildRemsButtonDisabledState: нужен ключ задачи БЕЗ дочерних задач
- Для TestChildRemsFormOpening: нужен ключ задачи С дочерними задачами

ИЗМЕНЕНО (2026-12-24):
- Все тесты параметризованы по case_id (Путь Б из Project Instructions)
  для корректной привязки ключей в Deviniti RTM.
- Тесты разделены на 2 класса по предусловиям (задача с детьми / без детей),
  чтобы можно было запускать их независимо с разными ключами задачи.
- ИСПРАВЛЕНО (2026-12-24): REMCL-2144 и REMCL-2151 теперь используют фикстуру
  reminder_panel вместо child_reminders_modal, так как эти тесты проверяют
  состояние кнопки Child Rems ДО открытия формы (когда она disabled).
"""

from __future__ import annotations

import allure
import pytest
from playwright.sync_api import Page

from pages.components.child_reminders_modal import ChildRemindersModal
from pages.components.reminder_panel import ReminderPanel

pytestmark = [
    pytest.mark.ui,
    pytest.mark.child_reminders,
    pytest.mark.issue_panel,
]


# ============================================================================
# Группа 1. Задача БЕЗ дочерних задач
# Кейсы: REMCL-1294, REMCL-2144, REMCL-2151
# Требуется: --issue-key=<задача без детей>
# ============================================================================


@allure.feature("Child Reminders Form")
@allure.story("Button disabled state (no child issues)")
class TestChildRemsButtonDisabledState:
    """
    Тесты состояния кнопки Child Rems, когда у задачи НЕТ дочерних задач.

    ПРЕДУСЛОВИЕ: запускайте с --issue-key=<задача без дочерних задач>
    """

    @allure.title("REMCL-1294: кнопка Child Rems disabled, если у задачи нет дочерних задач")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1294")
    @pytest.mark.functional
    @pytest.mark.negative
    @pytest.mark.parametrize("case_id", ["REMCL-1294"])
    def test_child_rems_button_disabled_when_no_child_issues(
        self,
        reminder_panel: ReminderPanel,
        case_id: str,
    ) -> None:
        """
        REMCL-1294: Кнопка disabled при отсутствии дочерних задач.
        """
        with allure.step(f"{case_id}: проверка, что кнопка Child Rems disabled"):
            is_disabled = reminder_panel.is_child_rems_button_disabled()

            allure.attach(
                str(is_disabled),
                name="Кнопка disabled?",
                attachment_type=allure.attachment_type.TEXT,
            )

            assert is_disabled, "Кнопка Child Rems должна быть disabled при отсутствии дочерних задач"

    @allure.title("REMCL-2151: клик по disabled-кнопке Child Rems не открывает окно")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-2151")
    @pytest.mark.functional
    @pytest.mark.negative
    @pytest.mark.parametrize("case_id", ["REMCL-2151"])
    def test_child_rems_disabled_button_click_does_not_open_modal(
        self,
        page: Page,
        reminder_panel: ReminderPanel,
        case_id: str,
    ) -> None:
        """
        REMCL-2151: Клик по disabled-кнопке не открывает окно.
        """
        with allure.step(f"{case_id}: клик по disabled-кнопке не открывает окно"):
            with allure.step("Убедиться, что кнопка disabled"):
                assert reminder_panel.is_child_rems_button_disabled(), (
                    "Кнопка Child Rems должна быть disabled для этого теста"
                )

            with allure.step("Попытаться кликнуть по disabled-кнопке"):
                # Playwright не позволяет кликнуть по disabled элементу —
                # это ожидаемое поведение. Ловим исключение.
                child_rems_btn = reminder_panel.frame.get_by_role("button", name="Child Rems", exact=True)
                try:
                    child_rems_btn.click(timeout=1_000)
                except Exception:
                    pass  # Ожидаемое поведение

            with allure.step("Проверить, что модалка НЕ открылась"):
                modal = ChildRemindersModal(page, reminder_panel.frame)
                is_open = modal.is_open()

                allure.attach(
                    str(is_open),
                    name="Модалка открыта?",
                    attachment_type=allure.attachment_type.TEXT,
                )

                assert not is_open, "Модальное окно Child Reminders не должно открываться при клике по disabled-кнопке"

    @allure.title(
        "REMCL-2144: tooltip на disabled-кнопке содержит текст "
        "'Available only for work items with at least one child issue'"
    )
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-2144")
    @pytest.mark.ui
    @pytest.mark.parametrize("case_id", ["REMCL-2144"])
    def test_child_rems_disabled_button_tooltip_text(
        self,
        reminder_panel: ReminderPanel,
        case_id: str,
    ) -> None:
        """
        REMCL-2144: Проверка текста tooltip на disabled-кнопке.
        """
        expected_tooltip_text = "Available only for work items with at least one child work item"

        with allure.step(f"{case_id}: проверка текста tooltip"):
            with allure.step("Убедиться, что кнопка disabled"):
                assert reminder_panel.is_child_rems_button_disabled(), (
                    "Кнопка Child Rems должна быть disabled для проверки tooltip"
                )

            with allure.step("Навести курсор на кнопку и получить tooltip"):
                tooltip_text = reminder_panel.get_child_rems_button_tooltip()

                allure.attach(
                    tooltip_text,
                    name="Текст tooltip",
                    attachment_type=allure.attachment_type.TEXT,
                )

                assert tooltip_text, "Tooltip не появился при наведении на disabled-кнопку"

                assert expected_tooltip_text in tooltip_text, (
                    f"Ожидался текст '{expected_tooltip_text}', получено: '{tooltip_text}'"
                )


# ============================================================================
# Группа 2. Задача С дочерними задачами (+ Advanced подписка)
# Кейсы: REMCL-1295, REMCL-1296, REMCL-1390
# Требуется: --issue-key=<задача с детьми>
# ============================================================================


@allure.feature("Child Reminders Form")
@allure.story("Form opening (child issues exist)")
class TestChildRemsFormOpening:
    """
    Тесты открытия формы Child Reminders, когда у задачи ЕСТЬ дочерние задачи.

    ПРЕДУСЛОВИЕ: запускайте с --issue-key=<задача с дочерними задачами>
    Также требуется Advanced подписка на инстансе.
    """

    @allure.title("REMCL-1295: кнопка Child Rems активна, если у задачи есть дочерние задачи")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1295")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1295"])
    def test_child_rems_button_enabled_when_child_issues_exist(
        self,
        reminder_panel: ReminderPanel,
        case_id: str,
    ) -> None:
        """
        REMCL-1295: Кнопка активна при наличии дочерних задач.
        """
        with allure.step(f"{case_id}: проверка, что кнопка Child Rems активна"):
            is_disabled = reminder_panel.is_child_rems_button_disabled()

            allure.attach(
                str(is_disabled),
                name="Кнопка disabled?",
                attachment_type=allure.attachment_type.TEXT,
            )

            assert not is_disabled, "Кнопка Child Rems должна быть активна при наличии дочерних задач"

    @allure.title("REMCL-1296: клик по активной кнопке Child Rems открывает модальное окно")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1296")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1296"])
    def test_child_rems_button_click_opens_modal(
        self,
        child_reminders_modal: ChildRemindersModal,
        case_id: str,
    ) -> None:
        """
        REMCL-1296: Клик открывает модальное окно.
        """
        with allure.step(f"{case_id}: форма Child Reminders открыта"):
            modal = child_reminders_modal
            is_open = modal.is_open()

            allure.attach(
                str(is_open),
                name="Форма открыта?",
                attachment_type=allure.attachment_type.TEXT,
            )

            assert is_open, "Модальное окно Child Reminders не открылось"

    @allure.title("REMCL-1390: заголовок формы Child Reminders = 'Child Reminders'")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1390")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1390"])
    def test_child_reminders_form_header_text(
        self,
        child_reminders_modal: ChildRemindersModal,
        case_id: str,
    ) -> None:
        """
        REMCL-1390: Заголовок формы - "Child Reminders".
        """
        expected_header = "Child reminders"

        with allure.step(f"{case_id}: проверка заголовка формы"):
            modal = child_reminders_modal

            with allure.step("Проверить, что форма открылась"):
                assert modal.is_open(), "Модальное окно Child Reminders не открылось"

            with allure.step(f"Проверить заголовок формы = '{expected_header}'"):
                header_text = modal.get_header_text()

                allure.attach(
                    header_text,
                    name="Заголовок формы",
                    attachment_type=allure.attachment_type.TEXT,
                )

                assert header_text.lower() == expected_header.lower(), (
                    f"Ожидался заголовок '{expected_header}', получено: '{header_text}'"
                )
