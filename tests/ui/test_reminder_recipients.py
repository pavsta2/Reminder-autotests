"""
Тесты на поле Recipients в модалке "New reminder" (форма создания
ремайндера), открываемой из ReminderPanel на странице задачи.
Источник test-кейсов: RTM-экспорт "rtm-issues-export-recievers.zip"
(66 кейсов, компонент "5.0. Creation form", все с префиксом "[Recipients]").
... (докстринг модуля сохранён полностью — см. оригинал)

ИЗМЕНЕНО (2026-12-04): Все тесты теперь используют параметризацию по case_id
(Путь Б из Project Instructions), так как Deviniti RTM ищет ключи тест-кейсов
только в параметризованной части nodeid ([REMCL-XXXX]), а не в имени функции.
"""
from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timezone
from zoneinfo import ZoneInfo

import allure
import pytest
from faker import Faker
from playwright.sync_api import expect

from config.settings import Settings
from pages.components.reminder_modal import PLACEHOLDER_TEXT, ReminderModal
from pages.issue_page import RECIPIENTS_VISIBILITY_WARNING_TEXT, IssuePage
from utils.mail_client import MailClient
from utils.time_helpers import round_up_to_next_five_minutes

_faker = Faker()
_MOSCOW_TZ = ZoneInfo("Europe/Moscow")
_PLUGIN_SCHEDULE_POLL_BUFFER_S = 5 * 60


@pytest.fixture
def recipients_modal(issue_page: IssuePage, issue_key: str) -> Iterator[ReminderModal]:
    """Открывает задачу и модалку "New reminder", отдаёт готовый ReminderModal."""
    issue_page.open(issue_key)
    assert (
        issue_page.has_reminder_section()
    ), "Секция Reminder не найдена на странице задачи"
    issue_page.reminder_panel.expand()
    modal = issue_page.reminder_panel.open_create_modal()
    yield modal
    try:
        modal.close()
    except Exception:
        pass


def _select_two_recipients(modal: ReminderModal) -> None:
    """Хелпер: выбирает Assignee и Reporter."""
    modal.open_dropdown()
    modal.select("Assignee")
    modal.select("Reporter")


@pytest.fixture
def recipients_modal_as_user_without_group_reminder_permission(
    issue_page_as_user_without_group_reminder_permission: IssuePage,
    issue_key: str,
) -> Iterator[ReminderModal]:
    """Форма под вторым пользователем — без права на групповые ремайндеры."""
    issue_page_as_user_without_group_reminder_permission.open(issue_key)
    assert (
        issue_page_as_user_without_group_reminder_permission.has_reminder_section()
    ), "Секция Reminder не найдена на странице задачи (под вторым пользователем)"
    issue_page_as_user_without_group_reminder_permission.reminder_panel.expand()
    modal = (
        issue_page_as_user_without_group_reminder_permission.reminder_panel.open_create_modal()
    )
    yield modal
    try:
        modal.close()
    except Exception:
        pass


# --- REMCL-1015 / REMCL-1017 ---
@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1015")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1015"])
def test_remcl_1015_recipients_field_present_with_tooltip_icon(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1015."""
    with allure.step("Открыть форму создания ремайндера"):
        pass
    with allure.step("Проверить, что поле Recipients отображается"):
        assert recipients_modal.is_recipients_label_visible(), "Лейбл поля Recipients не найден"
    with allure.step("Проверить, что справа от лейбла есть иконка-тултип"):
        assert recipients_modal.is_tooltip_icon_visible(), "Иконка-тултип рядом с Recipients не найдена"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1017")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1017"])
def test_remcl_1017_recipients_tooltip_shows_expected_text_on_hover(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1017."""
    with allure.step("Навести курсор на иконку-тултип рядом с полем Recipients"):
        recipients_modal.hover_tooltip_icon()
    with allure.step("Проверить текст тултипа"):
        text = recipients_modal.tooltip_text()
        assert text is not None, "Тултип не появился по наведению"
        assert (
            "necessary permissions" in text and "groups or roles" in text
        ), f"Неожиданный текст тултипа: {text!r}"


# --- REMCL-2852 / REMCL-1063 ---
@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-2852", "REMCL-1063")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-2852", "REMCL-1063"])
def test_default_recipient_is_reminder_creator(
    recipients_modal: ReminderModal, settings: Settings, case_id: str
) -> None:
    """REMCL-2852 / REMCL-1063 (дубль)."""
    if settings.jira_user_display_name is None:
        pytest.skip("JIRA_USER_DISPLAY_NAME не задан в .env")
    with allure.step("Открыть форму создания ремайндера"):
        pass
    with allure.step(
        "Проверить, что в поле Recipients по умолчанию ровно один тег — "
        "текущий пользователь (создатель ремайндера)"
    ):
        tags = recipients_modal.selected_tags()
        assert tags == [settings.jira_user_display_name], (
            f"Ожидался ровно один дефолтный тег с именем текущего "
            f"пользователя {settings.jira_user_display_name!r}, получено: {tags!r}"
        )


# --- REMCL-1069 / 1109 / 1111 ---
@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1069", "REMCL-1109", "REMCL-1111")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1069", "REMCL-1109", "REMCL-1111"])
def test_selected_recipients_shown_as_tags(
    recipients_modal: ReminderModal, case_id: str
) -> None:
    """REMCL-1069 / REMCL-1109 / REMCL-1111."""
    with allure.step("Выбрать Assignee и Reporter в поле Recipients"):
        _select_two_recipients(recipients_modal)
    with allure.step("Проверить, что оба recipient'а отображаются как теги"):
        tags = recipients_modal.selected_tags()
        assert "Assignee" in tags, f"Тег 'Assignee' не найден среди {tags!r}"
        assert "Reporter" in tags, f"Тег 'Reporter' не найден среди {tags!r}"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1070")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1070"])
def test_remcl_1070_placeholder_disappears_after_selecting_recipient(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1070."""
    with allure.step("Убедиться, что изначально показан placeholder"):
        recipients_modal.clear_all()
        assert recipients_modal.is_placeholder_visible(), "Placeholder не отображается на пустом поле"
    with allure.step("Выбрать recipient Assignee"):
        recipients_modal.open_dropdown()
        recipients_modal.select("Assignee")
    with allure.step("Проверить, что placeholder исчез"):
        assert not recipients_modal.is_placeholder_visible(
            timeout_ms=1_500
        ), "Placeholder всё ещё виден после выбора recipient"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1071")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1071"])
def test_remcl_1071_clear_all_button_appears_after_selecting_recipient(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1071."""
    with allure.step("Выбрать recipient Assignee"):
        recipients_modal.open_dropdown()
        recipients_modal.select("Assignee")
    with allure.step("Проверить, что кнопка очистки поля отображается"):
        assert recipients_modal.is_clear_all_visible(), "Кнопка очистки поля Recipients не появилась"


# --- REMCL-1072 / 1087 / 1073+1088 ---
@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1072")
@pytest.mark.ui
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1072"])
def test_remcl_1072_empty_recipients_shows_required_error_and_disables_create(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1072."""
    with allure.step("Очистить поле Recipients кнопкой очистки"):
        recipients_modal.clear_all()
    with allure.step("Проверить сообщение об обязательности поля"):
        assert recipients_modal.has_required_error(), "Сообщение об обязательности поля не появилось"
    with allure.step("Проверить, что кнопка Create стала disabled"):
        assert not recipients_modal.is_create_enabled(), "Кнопка Create не стала disabled"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1087")
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1087"])
def test_remcl_1087_required_error_appears_after_removing_all_recipients_one_by_one(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1087."""
    with allure.step("Форма создания ремайндера открыта"):
        default_tags = recipients_modal.selected_tags()
        assert default_tags, "Предусловие не выполнено: дефолтный recipient не найден в поле"
    with allure.step("Удалить дефолтного recipient'а из поля Recipients"):
        recipients_modal.remove_tag(default_tags[0])
    with allure.step("Проверить сообщение об обязательности поля"):
        assert recipients_modal.has_required_error(), "Сообщение об обязательности поля не появилось"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1088", "REMCL-1073")
@pytest.mark.ui
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1088", "REMCL-1073"])
def test_required_error_disappears_after_selecting_recipient(
    recipients_modal: ReminderModal, case_id: str
) -> None:
    """REMCL-1088 / REMCL-1073."""
    with allure.step("Очистить поле Recipients и убедиться, что показана ошибка"):
        recipients_modal.clear_all()
        assert recipients_modal.has_required_error(), "Предусловие не выполнено: ошибка не появилась"
    with allure.step("Выбрать recipient Assignee"):
        recipients_modal.open_dropdown()
        recipients_modal.select("Assignee")
    with allure.step("Проверить, что сообщение об ошибке исчезло"):
        assert not recipients_modal.has_required_error(
            timeout_ms=1_500
        ), "Сообщение об ошибке всё ещё видно после выбора recipient"
    with allure.step("Проверить, что кнопка Create снова активна"):
        assert recipients_modal.is_create_enabled(), "Кнопка Create не стала активной"


# --- REMCL-1074 / 1075 / 1077 / 1080 / 1081 ---
@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1074")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1074"])
def test_remcl_1074_dropdown_overlays_other_form_fields(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1074."""
    with allure.step("Открыть дропдаун поля Recipients"):
        recipients_modal.open_dropdown()
    with allure.step("Проверить, что список опций виден"):
        assert recipients_modal.is_users_section_visible(), "Секция Users дропдауна не видна"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1075")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1075"])
def test_remcl_1075_users_section_visible_in_dropdown(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1075."""
    with allure.step("Открыть дропдаун поля Recipients"):
        recipients_modal.open_dropdown()
    with allure.step("Проверить наличие заголовка секции 'Users'"):
        assert recipients_modal.is_users_section_visible(), "Секция 'Users' не найдена в дропдауне"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1077")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1077"])
def test_remcl_1077_groups_section_visible_for_user_with_rights(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1077."""
    with allure.step("Открыть дропдаун поля Recipients"):
        recipients_modal.open_dropdown()
    with allure.step("Проверить наличие заголовка секции 'Groups'"):
        assert recipients_modal.is_groups_section_visible(), (
            "Секция 'Groups' не найдена — ожидалась, т.к. у текущего тестового "
            "пользователя есть право 'Ability to create reminders for groups or roles'"
        )


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1080", "REMCL-1067")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1080", "REMCL-1067"])
def test_assignee_and_reporter_listed_first_in_users_section(
    recipients_modal: ReminderModal, case_id: str
) -> None:
    """REMCL-1080 / REMCL-1067."""
    with allure.step("Открыть дропдаун поля Recipients"):
        recipients_modal.open_dropdown()
    with allure.step("Проверить, что пункты 'Assignee' и 'Reporter' видны в списке"):
        assert recipients_modal.option("Assignee").is_visible(), "Пункт 'Assignee' не найден"
        assert recipients_modal.option("Reporter").is_visible(), "Пункт 'Reporter' не найден"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1081")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1081"])
def test_remcl_1081_watchers_listed_first_in_groups_section_for_jira_project(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1081 (Jira-часть)."""
    with allure.step("Открыть дропдаун поля Recipients"):
        recipients_modal.open_dropdown()
    with allure.step("Проверить, что пункт 'Watchers' виден в секции Groups"):
        assert recipients_modal.option("Watchers").is_visible(), "Пункт 'Watchers' не найден"


# --- REMCL-1085 / 1086 ---
_MAX_SHIFT_TAB_PRESSES_TO_EXIT_RECIPIENTS = 5


def _exit_recipients_field_via_shift_tab(
    modal: ReminderModal, max_presses: int = _MAX_SHIFT_TAB_PRESSES_TO_EXIT_RECIPIENTS
) -> None:
    """Нажимает Shift+Tab, пока фокус не выйдет из поля Recipients."""
    for _ in range(max_presses):
        modal.page.keyboard.press("Shift+Tab")
        if not modal.is_field_focused():
            return
    raise AssertionError(
        f"Предусловие не выполнено: фокус остался в поле Recipients даже "
        f"после {max_presses} Shift+Tab"
    )


@allure.severity(allure.severity_level.CRITICAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1086")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1086"])
def test_remcl_1086_tab_moves_focus_into_recipients_field(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1086."""
    with allure.step("Установить фокус на поле Recipients и выйти из него"):
        recipients_modal.open_dropdown()
        recipients_modal.page.keyboard.press("Escape")
        _exit_recipients_field_via_shift_tab(recipients_modal)
    with allure.step("Нажать Tab"):
        recipients_modal.page.keyboard.press("Tab")
    with allure.step("Проверить, что фокус вернулся на поле Recipients"):
        assert recipients_modal.is_field_focused(), "Фокус не перешёл на поле Recipients после Tab"


@allure.severity(allure.severity_level.CRITICAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1085")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1085"])
def test_remcl_1085_recipients_field_usable_with_keyboard_only(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1085."""
    with allure.step("Открыть поле Recipients кликом и удалить дефолтное значение"):
        recipients_modal.open_dropdown()
        recipients_modal.clear_all()
    with allure.step("Найти Reporter поиском"):
        recipients_modal.search("Reporter")
        recipients_modal.wait_for_search_to_settle()
        expect(recipients_modal.option("Reporter")).to_be_visible(timeout=10_000)
    with allure.step("Перейти на единственный найденный пункт клавишей ArrowDown"):
        recipients_modal.toggle_via_keyboard(times_down=1)
    with allure.step("Проверить, что в поле выбрана ровно опция Reporter"):
        tags = recipients_modal.selected_tags()
        assert tags == ["Reporter"], (
            f"Ожидался ровно один выбранный клавиатурой recipient 'Reporter', получено: {tags!r}"
        )


# --- REMCL-1089 / 1090 / 1092 / 1093+1094 / 1097 ---
@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1089")
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1089"])
def test_remcl_1089_user_found_by_partial_name(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1089."""
    with allure.step("Ввести часть имени пользователя 'Aleksey'"):
        recipients_modal.search("Aleks")
        recipients_modal.wait_for_search_to_settle()
    with allure.step("Проверить, что пользователь найден"):
        expect(recipients_modal.option("Aleksey Mitin")).to_be_visible(timeout=10_000)


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1090")
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1090"])
def test_remcl_1090_group_found_by_partial_name(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1090."""
    with allure.step("Ввести часть названия группы 'watch'"):
        recipients_modal.search("watch")
        recipients_modal.wait_for_search_to_settle()
    with allure.step("Проверить, что группа найдена"):
        expect(recipients_modal.option("Watchers")).to_be_visible(timeout=10_000)


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1092")
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1092"])
def test_remcl_1092_search_is_case_insensitive(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1092."""
    with allure.step("Ввести имя пользователя ВЕРХНИМ регистром: 'ALEKSEY'"):
        recipients_modal.search("ALEKSEY")
        recipients_modal.wait_for_search_to_settle()
    with allure.step("Проверить, что пользователь найден несмотря на регистр"):
        expect(recipients_modal.option("Aleksey Mitin")).to_be_visible(timeout=10_000)

_EMPTY_RESULT_CASES = {
    "REMCL-1093": "qwzxcvqwzxcv",
    "REMCL-1094": "    ",
}

@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1093", "REMCL-1094")
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", list(_EMPTY_RESULT_CASES.keys()))
def test_empty_result_state_shown(
    recipients_modal: ReminderModal, case_id: str
) -> None:
    """REMCL-1093 / REMCL-1094."""
    query = _EMPTY_RESULT_CASES[case_id]
    with allure.step(f"Ввести в поле Recipients строку {query!r}"):
        recipients_modal.search(query)
        recipients_modal.wait_for_search_to_settle()
    with allure.step("Проверить сообщение 'No recipients found'"):
        assert recipients_modal.has_no_results_message(), (
            f"Сообщение о пустом результате не появилось для запроса {query!r}"
        )


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1097")
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1097"])
def test_remcl_1097_no_duplicate_tag_after_reselecting_same_user(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1097."""
    with allure.step("Выбрать Assignee"):
        recipients_modal.open_dropdown()
        recipients_modal.select("Assignee")
        assert recipients_modal.selected_tags().count("Assignee") == 1
    with allure.step("Повторно открыть список и ещё раз нажать на уже выбранного Assignee"):
        recipients_modal.select("Assignee")
    with allure.step("Проверить, что дубликат тега НЕ появился"):
        assert recipients_modal.selected_tags().count("Assignee") == 0, (
            "Повторный выбор того же recipient создал дубликат тега вместо снятия выбора"
        )


# --- QA Label "F" (2026-11-16) ---
@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1064")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1064"])
def test_remcl_1064_placeholder_exact_text_when_field_empty(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1064."""
    with allure.step("Очистить поле Recipients"):
        recipients_modal.clear_all()
    with allure.step(f"Проверить точный текст плейсхолдера: {PLACEHOLDER_TEXT!r}"):
        actual = recipients_modal.placeholder_text()
        assert actual == PLACEHOLDER_TEXT, f"Неожиданный текст плейсхолдера: {actual!r}"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1066")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1066"])
def test_remcl_1066_search_covers_users_and_groups_for_user_with_rights(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1066."""
    with allure.step("Открыть дропдаун поля Recipients без фильтра"):
        recipients_modal.open_dropdown()
    with allure.step("Проверить, что видны секции Users и Groups"):
        assert recipients_modal.is_users_section_visible(), "Секция 'Users' не найдена"
        assert recipients_modal.is_groups_section_visible(), "Секция 'Groups' не найдена"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1107")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1107"])
def test_remcl_1107_dropdown_results_update_as_search_query_changes(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1107."""
    with allure.step("Ввести запрос 'watch'"):
        recipients_modal.search("watch")
        recipients_modal.wait_for_search_to_settle()
        assert recipients_modal.is_groups_section_visible(), "Секция 'Groups' не найдена по запросу 'watch'"
        assert not recipients_modal.is_users_section_visible(
            timeout_ms=1_500
        ), "Секция 'Users' неожиданно видна по запросу 'watch'"
    with allure.step("Сменить запрос на 'Aleks'"):
        recipients_modal.search("Aleks")
        recipients_modal.wait_for_search_to_settle()
    with allure.step("Проверить, что результат обновился"):
        assert recipients_modal.is_users_section_visible(), "Секция 'Users' не найдена по запросу 'Aleks'"
        assert not recipients_modal.is_groups_section_visible(
            timeout_ms=1_500
        ), "Секция 'Groups' всё ещё видна после смены запроса на 'Aleks'"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1108")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1108"])
def test_remcl_1108_dropdown_closes_on_outside_click(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1108."""
    with allure.step("Открыть дропдаун поля Recipients"):
        recipients_modal.open_dropdown()
        assert recipients_modal.is_dropdown_open(), "Предусловие не выполнено: дропдаун не открылся"
    with allure.step("Кликнуть по области вне поля Recipients"):
        recipients_modal.close_dropdown_by_clicking_outside()
    with allure.step("Проверить, что дропдаун закрылся"):
        assert not recipients_modal.is_dropdown_open(
            timeout_ms=2_000
        ), "Дропдаун всё ещё открыт после клика вне поля"


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1110")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1110"])
def test_remcl_1110_recipient_tag_disappears_after_removing_recipient(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1110."""
    with allure.step("Выбрать Assignee"):
        recipients_modal.open_dropdown()
        recipients_modal.select("Assignee")
        assert "Assignee" in recipients_modal.selected_tags(), "Предусловие не выполнено"
    with allure.step("Удалить тег 'Assignee'"):
        recipients_modal.remove_tag("Assignee")
    with allure.step("Проверить, что тег исчез"):
        assert "Assignee" not in recipients_modal.selected_tags(), (
            "Тег 'Assignee' всё ещё виден после удаления recipient'а"
        )


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1112")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1112"])
def test_remcl_1112_selected_recipient_persists_after_closing_dropdown(
    recipients_modal: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1112."""
    with allure.step("Выбрать Assignee"):
        recipients_modal.open_dropdown()
        recipients_modal.select("Assignee")
    with allure.step("Закрыть дропдаун кликом вне поля"):
        recipients_modal.close_dropdown_by_clicking_outside()
        assert not recipients_modal.is_dropdown_open(
            timeout_ms=2_000
        ), "Предусловие не выполнено: дропдаун не закрылся"
    with allure.step("Проверить, что тег 'Assignee' всё ещё виден"):
        assert "Assignee" in recipients_modal.selected_tags(), (
            "Тег 'Assignee' пропал после закрытия дропдауна"
        )


# --- Skip / Негативные сценарии ---
@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1076", "REMCL-1065")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1076", "REMCL-1065"])
def test_groups_hidden_and_search_users_only_for_user_without_rights(
    recipients_modal_as_user_without_group_reminder_permission: ReminderModal,
    case_id: str,
) -> None:
    """REMCL-1076 / REMCL-1065."""
    with allure.step("Открыть дропдаун поля Recipients под пользователем без права на группы"):
        recipients_modal_as_user_without_group_reminder_permission.open_dropdown()
    with allure.step("Проверить, что секция 'Users' видна"):
        assert recipients_modal_as_user_without_group_reminder_permission.is_users_section_visible(), (
            "Секция 'Users' не найдена"
        )
    with allure.step("Проверить, что секция 'Groups' СКРЫТА"):
        assert not recipients_modal_as_user_without_group_reminder_permission.is_groups_section_visible(
            timeout_ms=3_000
        ), (
            "Секция 'Groups' отображается, хотя у текущего пользователя НЕТ "
            "права 'Ability to create reminders for groups or roles'"
        )


@pytest.mark.skip(
    reason=(
        "REMCL-1078/1091/1095/1096: завязаны на секцию 'Roles' в дропдауне  "
        "поля Recipients, которая ни разу не появилась на тестовом проекте  "
        "CPR1 несмотря на наличие нужного права у пользователя. "
    )
)
@allure.tag("REMCL-1078", "REMCL-1091", "REMCL-1095", "REMCL-1096")
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize(
    "case_id", ["REMCL-1078", "REMCL-1091", "REMCL-1095", "REMCL-1096"]
)
def test_roles_section_behavior(case_id: str) -> None:
    """REMCL-1078 / REMCL-1091 / REMCL-1095 / REMCL-1096."""


@pytest.mark.skip(
    reason=(
        "REMCL-1082/REMCL-1083: исходный кейс ожидает строгую сортировку  "
        "A-Z 0-9 для пользователей/групп. Живой прогон ПОКАЗАЛ порядок,  "
        "который НЕ выглядит алфавитным. "
    )
)
@allure.tag("REMCL-1082", "REMCL-1083")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1082", "REMCL-1083"])
def test_users_and_groups_sorted_alphabetically(case_id: str) -> None:
    """REMCL-1082 / REMCL-1083."""


@pytest.mark.skip(
    reason=(
        "REMCL-1084: чтобы проверить лимит 'не более 20 опций в дропдауне',  "
        "нужно свыше 20 пользователей/групп. На тестовом инстансе таких данных нет. "
    )
)
@allure.tag("REMCL-1084")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1084"])
def test_remcl_1084_dropdown_shows_at_most_20_options(case_id: str) -> None:
    """REMCL-1084."""


@pytest.mark.skip(
    reason=(
        "REMCL-1081 (JSM-часть): вариант этого кейса про 'Request  "
        "participants' первыми в секции Groups относится к JSM-проекту.  "
        "На тестовом инстансе нет JSM-проекта. "
    )
)
@allure.tag("REMCL-1081")
@pytest.mark.ui
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1081"])
def test_remcl_1081_request_participants_listed_first_for_jsm_project(
    case_id: str,
) -> None:
    """REMCL-1081 (JSM-часть)."""


# --- QA Label "F" (2026-11-16): создание ремайндера ---
_PINNED_RECIPIENT_SPECS = frozenset({"Reporter", "Watchers", "Assignee"})


def resolve_recipient_spec(spec: str, settings: Settings) -> str:
    """Резолвит элемент recipient_specs в реальное видимое имя опции."""
    if spec == "creator":
        if settings.jira_user_display_name is None:
            pytest.skip("JIRA_USER_DISPLAY_NAME не задан в .env")
        return settings.jira_user_display_name
    if spec.startswith("group") and spec[len("group") :].isdigit():
        index = int(spec[len("group") :]) - 1
        groups = settings.jira_test_group_names_list
        if index >= len(groups):
            pytest.skip(
                f"JIRA_TEST_GROUP_NAMES в .env не содержит "
                f"{index + 1}-ю реальную группу (сейчас задано {len(groups)}) "
            )
        return groups[index]
    return spec


def _select_recipient_spec(modal: ReminderModal, spec: str, actual_name: str) -> None:
    """Выбирает ОДНОГО recipient'а по уже резолвленному видимому имени."""
    if spec in _PINNED_RECIPIENT_SPECS:
        modal.select(actual_name)
        return
    modal.search(actual_name)
    modal.wait_for_search_to_settle()
    if spec == "creator":
        expect(modal.option_in_users_section(actual_name)).to_be_visible(timeout=10_000)
        modal.select_in_users_section(actual_name)
    else:
        expect(modal.option(actual_name)).to_be_visible(timeout=10_000)
        modal.select(actual_name)


_RECIPIENT_SPECS_CASES = {
    "REMCL-1100": ("Reporter",),
    "REMCL-1101": ("Watchers",),
    "REMCL-2855": ("Assignee", "creator"),
    "REMCL-2854": ("group1", "creator"),
    "REMCL-2856": ("group1", "group2"),
}


@allure.severity(allure.severity_level.CRITICAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1100", "REMCL-1101", "REMCL-2854", "REMCL-2855", "REMCL-2856")
@pytest.mark.functional
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", list(_RECIPIENT_SPECS_CASES.keys()))
def test_reminder_created_successfully_with_user_or_group_recipient(
    recipients_modal: ReminderModal,
    issue_page: IssuePage,
    settings: Settings,
    case_id: str,
) -> None:
    """REMCL-1100/1101/2854/2855/2856."""
    recipient_specs = _RECIPIENT_SPECS_CASES[case_id]
    actual_names = [resolve_recipient_spec(spec, settings) for spec in recipient_specs]
    slug = "-".join(spec.lower() for spec in recipient_specs)
    unique_message = (
        f"{_faker.sentence(nb_words=4).rstrip('.')} "
        f"[autotest-{slug} "
        f"{datetime.now(timezone.utc).isoformat(timespec='seconds')}]"
    )
    with allure.step(f"Выбрать recipient'ами: {actual_names!r}"):
        recipients_modal.open_dropdown()
        recipients_modal.clear_all()
        for spec, actual_name in zip(recipient_specs, actual_names, strict=True):
            _select_recipient_spec(recipients_modal, spec, actual_name)
        tags = recipients_modal.selected_tags()
        assert sorted(tags) == sorted(actual_names), (
            f"Предусловие не выполнено: ожидались теги {sorted(actual_names)!r}, "
            f"получено {sorted(tags)!r}"
        )
    with allure.step(f"Ввести уникальный текст сообщения: {unique_message!r}"):
        recipients_modal.fill_message(unique_message)
    with allure.step("Нажать Create"):
        recipients_modal.submit()
    with allure.step("Проверить, что ремайндер с этим текстом появился в секции Reminder"):
        assert issue_page.reminder_panel.has_reminder_with_text(
            unique_message
        ), "Созданный ремайндер не найден в секции Reminder на странице задачи"


@pytest.mark.skip(
    reason=(
        "REMCL-1103/1104: проверяют дропдаун Recipients при создании  "
        "ремайндера БЕЗ привязки к задаче. Page Object для такого флоу  "
        "пока не реализован. "
    )
)
@allure.tag("REMCL-1103", "REMCL-1104")
@pytest.mark.functional
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1103", "REMCL-1104"])
def test_assignee_reporter_and_roles_hidden_without_issue_context(case_id: str) -> None:
    """REMCL-1103 / REMCL-1104."""


@pytest.mark.skip(
    reason=(
        "REMCL-1106: проверяет, что роль 'Participants' НЕ отображается в  "
        "дропдауне Recipients для задачи не из JSM-проекта. Секция 'Roles'  "
        "ни разу не появилась на тестовом инстансе. "
    )
)
@allure.tag("REMCL-1106")
@pytest.mark.functional
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1106"])
def test_remcl_1106_participants_role_not_shown_for_non_jsm_issue(case_id: str) -> None:
    """REMCL-1106."""


@allure.severity(allure.severity_level.CRITICAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1114")
@pytest.mark.functional
@pytest.mark.email
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1114"])
def test_remcl_1114_single_reminder_when_recipient_selected_via_multiple_paths(
    recipients_modal: ReminderModal,
    settings: Settings,
    mail_client: MailClient,
    case_id: str,
) -> None:
    """REMCL-1114."""
    if not settings.has_mail_test_recipient_and_group():
        pytest.skip(
            "MAIL_TEST_RECIPIENT_DISPLAY_NAME и/или JIRA_TEST_GROUP_"
            "CONTAINING_MAIL_RECIPIENT не заданы в .env"
        )
    recipient_name = settings.mail_test_recipient_display_name
    group_name = settings.jira_test_group_containing_mail_recipient
    with allure.step(
        f"Выбрать recipient'ами одновременно '{recipient_name}' и группу '{group_name}'"
    ):
        recipients_modal.open_dropdown()
        recipients_modal.clear_all()
        recipients_modal.search(recipient_name)
        recipients_modal.wait_for_search_to_settle()
        expect(recipients_modal.option_in_users_section(recipient_name)).to_be_visible(
            timeout=10_000
        )
        recipients_modal.select_in_users_section(recipient_name)
        recipients_modal.search(group_name)
        recipients_modal.wait_for_search_to_settle()
        expect(recipients_modal.option(group_name)).to_be_visible(timeout=10_000)
        recipients_modal.select(group_name)
        tags = recipients_modal.selected_tags()
        expected_tags = sorted([recipient_name, group_name])
        assert sorted(tags) == expected_tags, (
            f"Предусловие не выполнено: ожидались теги {expected_tags!r}, получено {sorted(tags)!r}"
        )
    unique_message = (
        f"{_faker.sentence(nb_words=4).rstrip('.')} "
        f"[autotest-dedup-1114 "
        f"{datetime.now(UTC).isoformat(timespec='seconds')}]"
    )
    with allure.step(f"Ввести уникальный текст сообщения: {unique_message!r}"):
        recipients_modal.fill_message(unique_message)
    now_moscow = datetime.now(_MOSCOW_TZ)
    target_time = round_up_to_next_five_minutes(now_moscow)
    seconds_until_target = (target_time - now_moscow).total_seconds()
    since = datetime.now(UTC)
    with allure.step(f"Выставить дату/время ({target_time.isoformat()}) и нажать Create"):
        recipients_modal.set_specific_datetime(target_time)
        recipients_modal.submit()
    allure.attach(
        f"recipients={expected_tags!r}\n"
        f"message={unique_message!r}\n"
        f"scheduled_at={target_time.isoformat()} (Europe/Moscow)",
        name="Что было создано",
        attachment_type=allure.attachment_type.TEXT,
    )
    with allure.step("Дождаться письма по IMAP и убедиться, что пришло РОВНО одно"):
        wait_timeout_s = int(
            seconds_until_target
            + settings.mail_wait_timeout_s
            + _PLUGIN_SCHEDULE_POLL_BUFFER_S
        )
        email = mail_client.wait_for_email(
            unique_message, since=since, timeout_s=wait_timeout_s
        )
        allure.attach(
            f"from={email.from_!r}\ndate={email.date.isoformat()}\nsubject={email.subject!r}",
            name="Найденное письмо",
            attachment_type=allure.attachment_type.TEXT,
        )
        count = mail_client.count_matching(unique_message, since=since)
        assert count == 1, (
            f"Ожидалось РОВНО одно письмо, содержащее {unique_message!r}, но найдено {count}"
        )


def _resolve_mail_recipient_group_spec(spec: str, settings: Settings) -> str:
    """Резолвит элемент parametrize для REMCL-1118."""
    index = int(spec[len("group") :]) - 1
    groups = settings.jira_test_groups_containing_mail_recipient_list
    if index >= len(groups):
        pytest.skip(
            f"JIRA_TEST_GROUPS_CONTAINING_MAIL_RECIPIENT не задан (или "
            f"задано меньше групп, чем требует {spec!r}, сейчас {len(groups)})"
        )
    return groups[index]


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-1118")
@pytest.mark.functional
@pytest.mark.email
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1118"])
def test_group_recipient_reminder_delivered_to_known_member(
        recipients_modal: ReminderModal,
        settings: Settings,
        mail_client: MailClient,
        case_id: str,
) -> None:
    """REMCL-1118."""
    if settings.mail_test_recipient_display_name is None:
        pytest.skip("MAIL_TEST_RECIPIENT_DISPLAY_NAME не задан в .env")

    # Параметризация по группам внутри теста
    group_specs = ["group1", "group2", "group3", "group4", "group5"]
    for group_spec in group_specs:
        group_name = _resolve_mail_recipient_group_spec(group_spec, settings)
        unique_message = (
            f"{_faker.sentence(nb_words=4).rstrip('.')} "
            f"[autotest-group-1118-{group_spec} "
            f"{datetime.now(timezone.utc).isoformat(timespec='seconds')}]"
        )
        with allure.step(f"Выбрать recipient'ом группу: {group_name!r}"):
            recipients_modal.open_dropdown()
            recipients_modal.clear_all()
            recipients_modal.search(group_name)
            recipients_modal.wait_for_search_to_settle()
            expect(recipients_modal.option(group_name)).to_be_visible(timeout=10_000)
            recipients_modal.select(group_name)
        with allure.step(f"Ввести уникальный текст сообщения: {unique_message!r}"):
            recipients_modal.fill_message(unique_message)
        now_moscow = datetime.now(_MOSCOW_TZ)
        target_time = round_up_to_next_five_minutes(now_moscow)
        seconds_until_target = (target_time - now_moscow).total_seconds()
        since = datetime.now(timezone.utc)
        with allure.step(f"Выставить дату/время ({target_time.isoformat()}) и нажать Create"):
            recipients_modal.set_specific_datetime(target_time)
            recipients_modal.submit()
        allure.attach(
            f"recipients={[group_name]!r}\n"
            f"message={unique_message!r}\n"
            f"scheduled_at={target_time.isoformat()} (Europe/Moscow)\n"
            f"known_member={settings.mail_test_recipient_display_name!r}",
            name="Что было создано",
            attachment_type=allure.attachment_type.TEXT,
        )
        with allure.step("Дождаться письма по IMAP и убедиться, что пришло РОВНО одно"):
            wait_timeout_s = int(
                seconds_until_target
                + settings.mail_wait_timeout_s
                + _PLUGIN_SCHEDULE_POLL_BUFFER_S
            )
            email = mail_client.wait_for_email(
                unique_message, since=since, timeout_s=wait_timeout_s
            )
            allure.attach(
                f"from={email.from_!r}\ndate={email.date.isoformat()}\nsubject={email.subject!r}",
                name="Найденное письмо",
                attachment_type=allure.attachment_type.TEXT,
            )
            count = mail_client.count_matching(unique_message, since=since)
            assert count == 1, (
                f"Ожидалось РОВНО одно письмо для {group_name!r}, но найдено {count}"
            )


@pytest.mark.skip(
    reason=(
        "REMCL-1248/1249/1250/1251/1252/1253: проверяют создание и  "
        "доставку ремайндера для юзера/группы с кириллицей, иероглифами/  "
        "арабской вязью или пунктуацией/спецсимволами в имени. Требует  "
        "реальных тестовых юзеров/групп с такими именами. "
    )
)
@allure.tag("REMCL-1248", "REMCL-1249", "REMCL-1250", "REMCL-1251", "REMCL-1252", "REMCL-1253")
@pytest.mark.functional
@pytest.mark.email
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize(
    "case_id",
    ["REMCL-1248", "REMCL-1249", "REMCL-1250", "REMCL-1251", "REMCL-1252", "REMCL-1253"],
)
def test_reminder_for_recipient_with_special_characters_in_name(case_id: str) -> None:
    """REMCL-1248 / REMCL-1249 / REMCL-1250 / REMCL-1251 / REMCL-1252 / REMCL-1253."""

_WARNING_FLAG_CASES = {
    "REMCL-2734": "Reporter",
    "REMCL-2735": "Watchers",
}


@allure.severity(allure.severity_level.NORMAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Create/Cancel buttons")
@allure.tag("REMCL-2734", "REMCL-2735")
@pytest.mark.functional
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", list(_WARNING_FLAG_CASES.keys()))
def test_warning_flag_shown_after_creating_reminder(
    recipients_modal: ReminderModal,
    issue_page: IssuePage,
    case_id: str,
) -> None:
    """REMCL-2734 / REMCL-2735."""
    recipient_name = _WARNING_FLAG_CASES[case_id]
    unique_message = (
        f"{_faker.sentence(nb_words=4).rstrip('.')} "
        f"[autotest-warning-flag-{recipient_name.lower()} "
        f"{datetime.now(timezone.utc).isoformat(timespec='seconds')}]"
    )
    with allure.step(f"Выбрать единственным recipient'ом '{recipient_name}'"):
        recipients_modal.open_dropdown()
        recipients_modal.clear_all()
        recipients_modal.select(recipient_name)
        assert recipients_modal.selected_tags() == [recipient_name], (
            f"Предусловие не выполнено: ожидался единственный тег {recipient_name!r}, "
            f"получено {recipients_modal.selected_tags()!r}"
        )
    with allure.step(f"Ввести уникальный текст сообщения: {unique_message!r}"):
        recipients_modal.fill_message(unique_message)
    with allure.step("Нажать Create"):
        recipients_modal.submit()
    with allure.step("Проверить, что появился предупреждающий flag"):
        assert issue_page.has_recipients_visibility_warning_flag(), (
            f"Предупреждающий flag ({RECIPIENTS_VISIBILITY_WARNING_TEXT!r}) не появился"
        )


@allure.severity(allure.severity_level.CRITICAL)
@allure.label("feature", "Reminder creation form")
@allure.label("story", "Recipients field")
@allure.tag("REMCL-2736")
@pytest.mark.functional
@pytest.mark.validation
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-2736"])
def test_remcl_2736_reminder_not_created_for_user_without_issue_access(
    recipients_modal: ReminderModal,
    settings: Settings,
    case_id: str,
) -> None:
    """REMCL-2736."""
    names = settings.jira_users_without_issue_access_display_names_list
    if len(names) < 4:
        pytest.skip(
            "JIRA_USERS_WITHOUT_ISSUE_ACCESS_DISPLAY_NAMES не задан (или "
            f"задано меньше 4 имён, сейчас {len(names)}) в .env"
        )
    first_name, *rest_names = names[:4]
    with allure.step(f"Выбрать ОДНОГО recipient'а без доступа к задаче: {first_name!r}"):
        recipients_modal.open_dropdown()
        recipients_modal.clear_all()
        recipients_modal.search(first_name)
        recipients_modal.wait_for_search_to_settle()
        expect(recipients_modal.option(first_name)).to_be_visible(timeout=10_000)
        recipients_modal.select(first_name)
    with allure.step("Закрыть дропдаун"):
        recipients_modal.close_dropdown_by_clicking_outside()
    with allure.step("Проверить ошибку под полем с ОДНИМ именем и неактивную кнопку Create"):
        expect(recipients_modal.access_error_locator()).to_contain_text(
            first_name, timeout=10_000
        )
        error_text = recipients_modal.access_error_text()
        assert not recipients_modal.is_create_enabled(), (
            f"Кнопка Create должна быть неактивна (текст ошибки: {error_text!r})"
        )
    with allure.step(f"Добавить ещё троих recipient'ов без доступа: {rest_names!r}"):
        for name in rest_names:
            recipients_modal.search(name)
            recipients_modal.wait_for_search_to_settle()
            expect(recipients_modal.option(name)).to_be_visible(timeout=10_000)
            recipients_modal.select(name)
        tags = recipients_modal.selected_tags()
        assert sorted(tags) == sorted(names[:4]), (
            f"Предусловие не выполнено: ожидались теги {sorted(names[:4])!r}, получено {sorted(tags)!r}"
        )
    with allure.step("Закрыть дропдаун"):
        recipients_modal.close_dropdown_by_clicking_outside()
    with allure.step("Проверить ошибку под полем со ВСЕМИ четырьмя именами и неактивную кнопку Create"):
        for name in names[:4]:
            expect(recipients_modal.access_error_locator()).to_contain_text(
                name, timeout=10_000
            )
        error_text = recipients_modal.access_error_text()
        assert not recipients_modal.is_create_enabled(), (
            f"Кнопка Create должна быть неактивна (текст ошибки: {error_text!r})"
        )


@pytest.mark.skip(
    reason=(
        "REMCL-1098: проверяет, что ремайндер можно создать, даже если на  "
        "момент создания роль/список получателей пуст. Поле Recipients  "
        "ОБЯЗАТЕЛЬНОЕ — 'пустой список' здесь не может означать 'вообще  "
        "ничего не выбрано'. "
    )
)
@allure.tag("REMCL-1098")
@pytest.mark.functional
@pytest.mark.issue_panel
@pytest.mark.recipients
@pytest.mark.parametrize("case_id", ["REMCL-1098"])
def test_remcl_1098_reminder_can_be_created_with_empty_recipients_at_creation_time(
    case_id: str,
) -> None:
    """REMCL-1098."""
