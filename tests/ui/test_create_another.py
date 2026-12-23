"""
Тесты чекбокса "Create another" в форме создания ремайндера (модалка "New reminder").
Источник test-кейсов: rtm-issues-export.csv, RTM Node "Creation - Create another (v.2.X.X)".

НАХОДКИ ПО ВЁРСТКЕ (2026-12-16):
У чекбокса "Create another" тег <label> НЕ имеет атрибута `for`/`htmlFor`.
Поэтому get_by_role("checkbox", name="Create another") ненадежен.
Рабочий паттерн: найти label по тексту "Create another" -> xpath=.. -> input[type='checkbox'].
При включенном чекбоксе и нажатии Create форма НЕ закрывается, а поля сбрасываются
к дефолтным значениям, при этом состояние самого чекбокса "Create another" СОХРАНЯЕТСЯ.

ОБНОВЛЕНО (2026-12-16):
- Добавлены REMCL-1035 (дубль REMCL-1341) и REMCL-1036 (дубль REMCL-1346/1347/1349).
- REMCL-1350/1351 уточнены: первый Space → Checked, второй Space → Unchecked.
"""

from __future__ import annotations

import json

import allure
import pytest
from playwright.sync_api import Page, expect

from pages.components.reminder_modal import ReminderModal

pytestmark = [
    pytest.mark.ui,
    pytest.mark.creation_form,
    pytest.mark.issue_panel,
]

EDGE_TOLERANCE_PX = 2
ROW_Y_TOLERANCE_PX = 30

# Словарь для параметризации REMCL-1350/1351: разное количество нажатий Space
_TOGGLE_CASES = {
    "REMCL-1350": {"spaces": 1, "expected_state": True, "description": "первое нажатие Space → Checked"},
    "REMCL-1351": {"spaces": 2, "expected_state": False, "description": "повторное нажатие Space → Unchecked"},
}


# ============================================================================
# Группа 1. Видимость и дефолты
# REMCL-1341, 1343, 1344, 1035
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Create another — defaults & visibility")
class TestCreateAnotherDefaults:
    @allure.title("REMCL-1341/1343/1035: чекбокс 'Create another' присутствует в форме с корректным текстом")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1341", "REMCL-1343", "REMCL-1035")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1341", "REMCL-1343", "REMCL-1035"])
    def test_create_another_is_present_with_correct_label(self, reminder_modal: ReminderModal, case_id: str) -> None:
        """
        REMCL-1341/1343: чекбокс присутствует и имеет корректный текст.
        REMCL-1035 — ДУБЛЬ по смыслу (наличие чекбокса в форме), второй тег, а не копия теста.
        """
        modal = reminder_modal
        with allure.step("Открыта форма New reminder"):
            assert modal.is_create_another_visible(), "Чекбокс 'Create another' не найден в форме"

        with allure.step("Рядом с чекбоксом отображается текст 'Create another'"):
            label_text = modal._create_another_container_locator().locator("label").text_content()
            assert "Create another" in (label_text or ""), f"Текст лейбла не совпадает: {label_text!r}"

    @allure.title("REMCL-1344: чекбокс 'Create another' по умолчанию находится в состоянии Unchecked")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1344")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1344"])
    def test_create_another_is_unchecked_by_default(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        with allure.step("Проверка состояния чекбокса"):
            assert not modal.is_create_another_checked(), "Чекбокс 'Create another' должен быть Unchecked по умолчанию"


# ============================================================================
# Группа 2. Позиционирование
# REMCL-1342
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Create another — layout")
class TestCreateAnotherLayout:
    @allure.title("REMCL-1342: чекбокс расположен в нижней строке слева от кнопок Cancel и Create")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1342")
    @pytest.mark.parametrize("case_id", ["REMCL-1342"])
    def test_create_another_position_relative_to_buttons(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        with allure.step("Получить координаты чекбокса и кнопки Create"):
            checkbox_box = modal.get_create_another_bounding_box()
            create_button_box = modal.create_button_locator().bounding_box()

            allure.attach(
                json.dumps(
                    {"create_another": checkbox_box, "create_button": create_button_box},
                    ensure_ascii=False,
                    indent=2,
                ),
                name="Координаты Create another / Create button",
                attachment_type=allure.attachment_type.JSON,
            )
            assert checkbox_box and create_button_box, "Не удалось получить размеры элементов"

        with allure.step("Чекбокс находится левее кнопки Create"):
            assert checkbox_box["x"] + checkbox_box["width"] <= create_button_box["x"] + EDGE_TOLERANCE_PX, (
                f"Чекбокс (right={checkbox_box['x'] + checkbox_box['width']}) "
                f"должен быть ЛЕВЕЕ кнопки Create (left={create_button_box['x']})"
            )

        with allure.step("Чекбокс и кнопка находятся примерно на одной высоте (в одной строке)"):
            y_diff = abs(checkbox_box["y"] - create_button_box["y"])
            assert y_diff < ROW_Y_TOLERANCE_PX, (
                f"Чекбокс и кнопка Create должны быть в одной строке, разница Y={y_diff}px"
            )


# ============================================================================
# Группа 3. Клавиатурная навигация (accessibility)
# REMCL-1345, 1350, 1351
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Create another — keyboard / a11y")
class TestCreateAnotherAccessibility:
    @allure.title("REMCL-1345: чекбокс 'Create another' получает видимый focus-индикатор при переходе по Tab")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1345")
    @pytest.mark.parametrize("case_id", ["REMCL-1345"])
    def test_create_another_receives_focus_by_tab(
        self, page: Page, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        with allure.step("Tab от начала формы до чекбокса 'Create another'"):
            modal.frame.get_by_role("combobox").first.focus()
            reached = False
            for _ in range(25):
                page.keyboard.press("Tab")
                if modal.is_create_another_focused():
                    reached = True
                    break

            assert reached, "Чекбокс 'Create another' не получил фокус по Tab за 25 нажатий"

        with allure.step("Скриншот чекбокса в фокусе (focus state)"):
            allure.attach(
                modal._create_another_container_locator().screenshot(),
                name="Чекбокс 'Create another' в фокусе",
                attachment_type=allure.attachment_type.PNG,
            )

    @allure.title("REMCL-1350/1351: чекбокс переключается клавишей Space (Checked <-> Unchecked)")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1350", "REMCL-1351")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", list(_TOGGLE_CASES.keys()))
    def test_create_another_toggles_by_space(self, page: Page, reminder_modal: ReminderModal, case_id: str) -> None:
        """
        REMCL-1350: первое нажатие Space переводит чекбокс из Unchecked в Checked.
        REMCL-1351: повторное нажатие Space переводит чекбокс из Checked в Unchecked.
        """
        modal = reminder_modal
        test_case = _TOGGLE_CASES[case_id]
        spaces_count = test_case["spaces"]
        expected_state = test_case["expected_state"]
        description = test_case["description"]

        with allure.step("Перейти к чекбоксу по Tab"):
            modal.frame.get_by_role("combobox").first.focus()
            for _ in range(25):
                page.keyboard.press("Tab")
                if modal.is_create_another_focused():
                    break
            assert modal.is_create_another_focused(), "Чекбокс не получил фокус по Tab"

        with allure.step(f"{case_id}: {description}"):
            # Нажимаем Space нужное количество раз
            for _ in range(spaces_count):
                page.keyboard.press("Space")
                page.wait_for_timeout(300)

            actual_state = modal.is_create_another_checked()
            assert actual_state == expected_state, (
                f"[{case_id}] После {spaces_count} нажатий Space ожидалось состояние "
                f"{expected_state}, получено {actual_state}"
            )


# ============================================================================
# Группа 4. Функциональное поведение при создании
# REMCL-1346, 1347, 1348, 1349, 1036
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Create another — functional behavior")
class TestCreateAnotherBehavior:
    @allure.title("REMCL-1348: при Unchecked форма закрывается после нажатия Create")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1348")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1348"])
    def test_form_closes_when_unchecked(self, page: Page, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        with allure.step("Предусловие: заполнить минимально необходимые поля"):
            modal.fill_message("Test reminder")
            assert not modal.is_create_another_checked(), "Чекбокс должен быть Unchecked"

        with allure.step("Нажать Create"):
            modal.submit(settle_timeout_ms=1000)

        with allure.step("Форма New Reminder закрывается"):
            expect(modal.frame.locator("h2", has_text="New reminder")).to_be_hidden(timeout=5_000)

    @allure.title(
        "REMCL-1346/1347/1349/1036: при Checked форма не закрывается, поля сбрасываются, "
        "состояние чекбокса сохраняется, форма открывается снова в дефолтном виде"
    )
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1346", "REMCL-1347", "REMCL-1349", "REMCL-1036")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1346", "REMCL-1347", "REMCL-1349", "REMCL-1036"])
    def test_form_stays_open_and_resets_when_checked(
        self, page: Page, reminder_modal: ReminderModal, case_id: str, settings
    ) -> None:
        """
        REMCL-1346: форма не закрывается после Create.
        REMCL-1347: все поля сбрасываются до дефолтных значений (Recipients = текущий пользователь,
                    When = Specific date, Message пуст).
        REMCL-1349: состояние чекбокса 'Create another' сохраняется.
        REMCL-1036 — ДУБЛЬ по смыслу (форма открывается снова в дефолтном виде),
                     второй тег, а не копия теста.
        """
        modal = reminder_modal
        with allure.step("Предусловие: заполнить поля нестандартными значениями"):
            modal.fill_message("Test message to be reset")
            modal.toggle_create_another(on=True)
            assert modal.is_create_another_checked(), "Не удалось включить чекбокс"

        with allure.step("Нажать Create"):
            modal.submit(settle_timeout_ms=1000)

        with allure.step("REMCL-1346/1036: форма New Reminder остаётся открытой"):
            expect(modal.frame.locator("h2", has_text="New reminder")).to_be_visible(timeout=5_000)

        with allure.step("REMCL-1347/1036: поле Message сброшено до пустого значения"):
            message_text = modal.get_message_text()
            assert not message_text or message_text.strip() == "", (
                f"Поле Message не было сброшено, осталось: {message_text!r}"
            )

        with allure.step("REMCL-1347: поле Recipients сброшено до дефолтного значения (текущий пользователь)"):
            # По умолчанию Recipients содержит тег текущего пользователя (создателя ремайндера)
            selected_tags = modal.selected_tags()
            assert len(selected_tags) == 1, (
                f"Ожидался ровно 1 тег в Recipients (текущий пользователь), "
                f"найдено: {len(selected_tags)}: {selected_tags}"
            )
            # Проверяем, что тег соответствует текущему пользователю
            if settings.jira_user_display_name:
                assert selected_tags[0] == settings.jira_user_display_name, (
                    f"Ожидался тег текущего пользователя '{settings.jira_user_display_name}', "
                    f"найден: '{selected_tags[0]}'"
                )

        with allure.step("REMCL-1347: поле When сброшено до дефолтного значения 'Specific date'"):
            # Проверяем, что выбран "Specific date" (дефолтное значение)
            when_value = modal.get_when_value()
            assert when_value == "Specific date", (
                f"Поле When не было сброшено до 'Specific date', текущее значение: {when_value!r}"
            )

        with allure.step("REMCL-1349: состояние чекбокса 'Create another' сохраняется (остаётся Checked)"):
            assert modal.is_create_another_checked(), (
                "Состояние чекбокса 'Create another' не сохранилось после создания ремайндера"
            )
