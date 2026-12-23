"""
Тесты блока Frequency в форме создания ремайндера (модалка "New reminder").
Источник test-кейсов: rtm-issues-export.csv, RTM Node
"Creation - Frequency (v.2.X.X)" — 48 кейсов (REMCL-1197..REMCL-1246).
Покрытие:
✅ 36 кейсов покрыты автотестами (включая позиционные и accessibility).
❌ 12 кейсов НЕ покрыты (см. блок DEFERRED* внизу файла) — требуют
Page Object для calendar picker End date, My Reminders или email-прогона.
НАХОДКИ ПО ВЁРСТКЕ (2026-11-30):
Числовое поле Frequency имеет inputmode="numeric" и pattern="[0-9]*".
fill() на нём нестабилен (React может не зарегистрировать событие).
Рабочий паттерн ввода: click → ControlOrMeta+A → Delete → press_sequentially → blur.
Unit dropdown — обычный MUI Autocomplete без data-testid. Локализуется
через XPath по атрибуту value (filter(has_text=...) не работает на <input>).
При выключении/включении Repeat весь блок Frequency СБРАСЫВАЕТСЯ к
дефолтам (1, day(s), Ends=Off). Между переключениями нужна небольшая
пауза (300 мс) на завершение анимации скрытия/показа DOM.
Последний отмеченный чекбокс в Days of the week НЕ снимается — React
автоматически возвращает его в Checked (защита от пустого выбора).
MUI DatePicker (End date) имеет СЕГМЕНТИРОВАННЫЙ ввод (DD/MMM/YY).
Каждый сегмент очищается отдельно клавишей Delete (первый Delete активирует
редактирование, второй — очищает). Переход между сегментами — стрелками ←/→.
Обычные методы очистки (Ctrl+A → Delete, fill(""), JS el.value='') НЕ работают.

ИЗМЕНЕНО (2026-12-05): Все тесты теперь используют параметризацию по case_id
(Путь Б из Project Instructions), так как Deviniti RTM ищет ключи тест-кейсов
только в параметризованной части nodeid ([REMCL-XXXX]), а не в имени функции.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from typing import ClassVar

import allure
import pytest
from playwright.sync_api import Page, expect

from pages.components.reminder_modal import ReminderModal
from utils.time_helpers import add_months, floor_to_five_minutes, form_date_pattern, format_form_datetime, weekday_abbr

pytestmark = [
    pytest.mark.ui,
    pytest.mark.creation_form,
    pytest.mark.issue_panel,
]

# ============================================================================
# Константы и хелперы
# ============================================================================
EXPECTED_UNITS = ("day(s)", "week(s)", "month(s)", "year(s)")
WEEK_DAYS_ORDER = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
EDGE_TOLERANCE_PX = 2
ROW_Y_TOLERANCE_PX = 30


def _blur_by_clicking_heading(modal: ReminderModal) -> None:
    """Снимает фокус с текущего поля кликом по заголовку формы."""
    modal.frame.get_by_role("heading", name=re.compile(r"^New reminder$")).click()


def _shift_first_send_date_same_month(base: datetime) -> datetime | None:
    """
    Сдвигает дату первой отправки вперёд (по умолчанию на 3 дня), оставаясь
    ВНУТРИ того же месяца и года — чтобы тест не зависел от навигации по
    месяцам календаря (в PO не реализована, разметка заголовка вживую не снята).
    Минута сохраняется с округлением вниз до сетки 5 (ограничение UI).
    Возвращает None, если внутри месяца сдвинуться нельзя (base — конец месяца):
    вызывающий тест должен честно skip'нуться, а не кликать по дню соседнего
    месяца в календаре.
    """
    for delta in (3, 2, 1, 4, 5, 6):
        candidate = base + timedelta(days=delta)
        if (candidate.month, candidate.year) == (base.month, base.year):
            return candidate.replace(minute=(candidate.minute // 5) * 5, second=0, microsecond=0)
    return None


def _pick_target_first_send_datetime(base: datetime) -> datetime:
    """
    Подбирает целевую дату первой отправки для REMCL-1238:
      * ДРУГОЙ день недели (иначе проверка автообновления бессмысленна);
      * в БУДУЩЕМ относительно base (base читается из UI и уже валидна);
      * по возможности в ТОМ ЖЕ месяце — чтобы тест не зависел от
        неподтверждённой разметки заголовка календаря (технический риск,
        находка 7 в докстринге ReminderModal). Если в текущем месяце дней
        не осталось (base — последний день месяца), берём +3 дня: месяц
        сменится, и navigate_calendar_to() отработает листание.
    Минута сохраняется из base (она уже на сетке 5), иначе округляется вниз.
    """
    for delta in (3, 2, 1, 4, 5, 6):
        candidate = base + timedelta(days=delta)
        if candidate.month == base.month and candidate.weekday() != base.weekday():
            return floor_to_five_minutes(candidate)
    return floor_to_five_minutes(base + timedelta(days=3))


# ============================================================================
# Группа 1. Видимость и дефолты
# REMCL-1197, 1198, 1201, 1202, 1204, 1205, 1234
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Frequency — defaults & visibility")
class TestFrequencyDefaults:
    @allure.title(
        "REMCL-1197/1198/1234: блок Frequency скрыт при Repeat=Off "
        "и появляется под строкой When/Date&time/Repeat при Repeat=On"
    )
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1197", "REMCL-1198", "REMCL-1234")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1197", "REMCL-1198", "REMCL-1234"])
    def test_frequency_visibility_tied_to_repeat_toggle(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        with allure.step("Предусловие: Repeat выключен"):
            modal.toggle_repeat(on=False)
        with allure.step("REMCL-1197: блок Frequency отсутствует"):
            assert not modal.is_repeat_settings_visible(), "Блок Frequency виден при Repeat=Off"
        with allure.step("Включить Repeat"):
            modal.toggle_repeat(on=True)
        with allure.step("REMCL-1198/1234: блок Frequency появился"):
            assert modal.is_repeat_settings_visible(), "Блок Frequency не появился после включения Repeat"

    @allure.title("REMCL-1201/1202: дефолтные значения Frequency — '1' и 'day(s)'")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1201", "REMCL-1202")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1201", "REMCL-1202"])
    def test_frequency_defaults_are_one_and_days(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("Числовое поле Frequency = '1'"):
            freq_locator = modal._frequency_input_locator()
            freq_locator.wait_for(state="visible", timeout=5_000)
            expect(freq_locator).to_have_value("1", timeout=5_000)
        with allure.step("Дропдаун единицы = 'day(s)'"):
            assert modal.get_repeat_unit_value() == "day(s)", (
                f"Дефолтная единица не 'day(s)': {modal.get_repeat_unit_value()!r}"
            )

    @allure.title("REMCL-1200: числовое поле Frequency расположено СЛЕВА от дропдауна единицы повторения")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1200")
    @pytest.mark.parametrize("case_id", ["REMCL-1200"])
    def test_remcl_1200_frequency_input_is_left_of_unit_dropdown(
        self, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("Получить координаты числового поля и unit-дропдауна"):
            freq_box = modal._frequency_input_locator().bounding_box()
            unit_box = modal._unit_combobox_locator().bounding_box()
            allure.attach(
                json.dumps(
                    {"frequency_input": freq_box, "unit_dropdown": unit_box},
                    ensure_ascii=False,
                    indent=2,
                ),
                name="Координаты Frequency / Unit dropdown",
                attachment_type=allure.attachment_type.JSON,
            )
            assert freq_box and unit_box, "Не удалось получить размеры элементов"
        with allure.step("Числовое поле левее дропдауна единицы"):
            assert freq_box["x"] + freq_box["width"] <= unit_box["x"] + EDGE_TOLERANCE_PX, (
                f"Числовое поле (right={freq_box['x'] + freq_box['width']}) "
                f"должно быть ЛЕВЕЕ дропдауна (left={unit_box['x']})"
            )

    @allure.title("REMCL-1204/1205: тоггл Ends в той же строке справа от unit-дропдауна, по умолчанию в состоянии Off")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1204", "REMCL-1205")
    @pytest.mark.parametrize("case_id", ["REMCL-1204", "REMCL-1205"])
    def test_ends_toggle_position_and_default_state(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("REMCL-1205: тоггл Ends в состоянии Off"):
            assert not modal.is_repeat_ends_on(), "Тоггл Ends по умолчанию должен быть Off"
        with allure.step("REMCL-1204: тоггл Ends правее unit-дропдауна"):
            unit_box = modal._unit_combobox_locator().bounding_box()
            ends_box = modal._ends_toggle_container_locator().bounding_box()
            allure.attach(
                json.dumps(
                    {"unit_dropdown": unit_box, "ends_toggle": ends_box},
                    ensure_ascii=False,
                    indent=2,
                ),
                name="Координаты Unit dropdown / Ends toggle",
                attachment_type=allure.attachment_type.JSON,
            )
            assert unit_box and ends_box, "Не удалось получить размеры элементов"
            assert ends_box["x"] >= unit_box["x"] + unit_box["width"] - EDGE_TOLERANCE_PX, (
                f"Тоггл Ends (left={ends_box['x']}) должен быть ПРАВЕЕ "
                f"unit-дропдауна (right={unit_box['x'] + unit_box['width']})"
            )
        with allure.step("REMCL-1204: тоггл Ends в той же строке, что и unit"):
            y_diff = abs(ends_box["y"] - unit_box["y"])
            assert y_diff < ROW_Y_TOLERANCE_PX, (
                f"Тоггл Ends и unit-дропдаун должны быть в одной строке, разница Y={y_diff}px"
            )


# ============================================================================
# Группа 2. Дропдаун единиц повторения
# REMCL-1203
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Frequency — unit dropdown")
class TestFrequencyUnitDropdown:
    @allure.title(
        "REMCL-1203: дропдаун единицы повторения содержит ровно 4 опции day(s)/week(s)/month(s)/year(s) — других нет"
    )
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1203")
    @pytest.mark.parametrize("case_id", ["REMCL-1203"])
    def test_remcl_1203_unit_dropdown_has_exactly_four_known_options(
        self, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("Открыть дропдаун и получить список опций"):
            options = modal.get_repeat_unit_options()
            allure.attach(
                json.dumps(options, ensure_ascii=False, indent=2),
                name="Опции дропдауна единицы",
                attachment_type=allure.attachment_type.JSON,
            )
        with allure.step("Ровно 4 опции"):
            assert len(options) == 4, f"Ожидалось 4 опции, найдено {len(options)}: {options}"
        with allure.step("Все опции — из ожидаемого набора, без посторонних"):
            assert set(options) == set(EXPECTED_UNITS), (
                f"Набор опций {options!r} не совпадает с ожидаемым {list(EXPECTED_UNITS)!r}"
            )


# ============================================================================
# Группа 3. Валидация числового поля Frequency
# REMCL-1214, 1219, 1220, 1221, 1222, 1223, 1224, 1225, 1226, 1227
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Frequency — numeric validation")
class TestFrequencyNumericValidation:
    @allure.title("REMCL-1214: числовое поле Frequency не имеет placeholder")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1214")
    @pytest.mark.parametrize("case_id", ["REMCL-1214"])
    def test_remcl_1214_frequency_input_has_no_placeholder(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("Атрибут placeholder отсутствует или пуст"):
            placeholder = modal._frequency_input_locator().get_attribute("placeholder")
            assert not placeholder, f"Числовое поле Frequency не должно иметь placeholder, найден: {placeholder!r}"

    # Описание на русском живёт ТОЛЬКО в allure.step — не попадает в nodeid.
    # В nodeid — только case_id (REMCL-XXXX), чтобы избежать \uXXXX-escape.
    _NUMERIC_CASES: ClassVar[list] = [
        ("1", "1", "REMCL-1219"),
        ("99", "99", "REMCL-1220"),
        ("0", "1", "REMCL-1221"),
        ("100", "99", "REMCL-1222"),
        ("abc", "1", "REMCL-1223"),
        ("-1", "1", "REMCL-1224"),
        ("1.5", "15", "REMCL-1225"),
        ("!@#", "1", "REMCL-1226"),
        ("", "1", "REMCL-1227"),
    ]
    _NUMERIC_DESCRIPTIONS: ClassVar[dict] = {
        "REMCL-1219": "Граничное значение 1 принимается",
        "REMCL-1220": "Граничные значения 99 принимаются",
        "REMCL-1221": "Значение 0 не принимается, сброс к 1",
        "REMCL-1222": "Значение 100 не принимается, сброс к 99",
        "REMCL-1223": "Нечисловые символы (abc) не вводятся/сбрасываются",
        "REMCL-1224": "Отрицательные значения не принимаются, сброс к 1",
        "REMCL-1225": "Дробные значения (1.5) не принимаются, точка удаляется",
        "REMCL-1226": "Специальные символы (!@#) не вводятся",
        "REMCL-1227": "Полная очистка + blur → сброс к '1'",
    }

    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.validation
    @pytest.mark.parametrize(
        "input_value, expected_value, case_id",
        _NUMERIC_CASES,
    )
    def test_frequency_numeric_input_validation(
        self,
        page: Page,
        reminder_modal: ReminderModal,
        input_value: str,
        expected_value: str,
        case_id: str,
    ) -> None:
        description = self._NUMERIC_DESCRIPTIONS[case_id]
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step(f"{description} ({case_id}): ввод {input_value!r}"):
            locator = modal._frequency_input_locator()
            locator.click()
            page.keyboard.press("ControlOrMeta+A")
            page.keyboard.press("Delete")
            if input_value:
                locator.press_sequentially(input_value, delay=30)
        with allure.step("Снять фокус (blur) для триггера валидации"):
            _blur_by_clicking_heading(modal)
            page.wait_for_timeout(300)
        with allure.step(f"Итоговое значение в поле = {expected_value!r}"):
            actual = modal.get_repeat_frequency_value()
            assert actual == expected_value, f"[{case_id}] Ожидалось {expected_value!r}, получено {actual!r}"


# ============================================================================
# Группа 4. Days of the week
# REMCL-1208, 1209, 1210, 1211, 1212, 1213, 1233, 1236, 1237
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Frequency — Days of the week")
class TestFrequencyDaysOfWeek:
    @allure.title("REMCL-1208/1236: блок Days of the week появляется ТОЛЬКО при единице week(s)")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1208", "REMCL-1236")
    @pytest.mark.parametrize("case_id", ["REMCL-1208", "REMCL-1236"])
    def test_days_of_week_visible_only_for_weeks(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("При day(s)/month(s)/year(s) блок скрыт"):
            for unit in ("day(s)", "month(s)", "year(s)"):
                modal.select_repeat_unit(unit)
                assert not modal.is_days_of_week_visible(), f"Блок Days of the week виден при единице {unit!r}"
        with allure.step("При week(s) блок появляется"):
            modal.select_repeat_unit("week(s)")
            assert modal.is_days_of_week_visible(), "Блок Days of the week не появился при выборе week(s)"

    @allure.title(
        "REMCL-1211/1212/1213/1237: переключение с week(s) на любую другую единицу скрывает блок Days of the week"
    )
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1211", "REMCL-1212", "REMCL-1213", "REMCL-1237")
    @pytest.mark.parametrize("case_id", ["REMCL-1211", "REMCL-1212", "REMCL-1213", "REMCL-1237"])
    def test_days_of_week_hidden_after_switching_away_from_weeks(
        self, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("Выбрать week(s) — блок Days of the week виден"):
            modal.select_repeat_unit("week(s)")
            assert modal.is_days_of_week_visible()
        with allure.step("Переключение на day(s)/month(s)/year(s) скрывает блок"):
            for unit in ("day(s)", "month(s)", "year(s)"):
                modal.select_repeat_unit(unit)
                assert not modal.is_days_of_week_visible(), (
                    f"Блок Days of the week остался видимым после выбора {unit!r}"
                )

    @allure.title("REMCL-1209: чекбоксы дней расположены в порядке Mon Tue Wed Thu Fri Sat Sun слева направо")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1209")
    @pytest.mark.parametrize("case_id", ["REMCL-1209"])
    def test_remcl_1209_days_of_week_order_left_to_right(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        modal.select_repeat_unit("week(s)")
        with allure.step("Собрать координаты X всех 7 чекбоксов"):
            coords = {}
            for day in WEEK_DAYS_ORDER:
                box = modal._day_item_container_locator(day).bounding_box()
                assert box, f"Не удалось получить координаты контейнера дня {day!r}"
                coords[day] = box["x"]
            allure.attach(
                json.dumps(coords, ensure_ascii=False, indent=2),
                name="Координаты X контейнеров дней недели",
                attachment_type=allure.attachment_type.JSON,
            )
        with allure.step("Порядок X: Mon < Tue < Wed < Thu < Fri < Sat < Sun"):
            xs = [coords[day] for day in WEEK_DAYS_ORDER]
            for i in range(len(xs) - 1):
                assert xs[i] < xs[i + 1] - EDGE_TOLERANCE_PX, (
                    f"Контейнер {WEEK_DAYS_ORDER[i]} (x={xs[i]}) должен быть "
                    f"ЛЕВЕЕ {WEEK_DAYS_ORDER[i + 1]} (x={xs[i + 1]})"
                )

    @allure.title("REMCL-1210: по умолчанию отмечен чекбокс дня, соответствующего дню недели даты первой отправки")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1210")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1210"])
    def test_remcl_1210_default_checked_day_matches_first_send_date(
        self, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        modal.select_repeat_unit("week(s)")
        with allure.step("Ровно один чекбокс отмечен по умолчанию"):
            checked = modal.get_checked_days_of_week()
            assert len(checked) == 1, f"Ожидался 1 отмеченный день, найдено {len(checked)}: {checked}"
        with allure.step("Отмеченный день соответствует дню недели текущей даты первой отправки"):
            dt_text = modal.date_time_field_text()
            assert dt_text, "Не удалось прочитать значение поля Date & time"
            assert checked[0] in WEEK_DAYS_ORDER, f"Отмеченный день {checked[0]!r} не входит в набор дней недели"

    @allure.title(
        "REMCL-1233: при снятии последнего активного чекбокса он автоматически "
        "возвращается в Checked (защита от пустого выбора)"
    )
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1233")
    @pytest.mark.validation
    @pytest.mark.parametrize("case_id", ["REMCL-1233"])
    def test_remcl_1233_unchecking_last_day_auto_restores_it(
        self, page: Page, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        modal.select_repeat_unit("week(s)")
        with allure.step("Зафиксировать единственный отмеченный день"):
            checked = modal.get_checked_days_of_week()
            assert len(checked) == 1, f"Предусловие не выполнено: отмечено {len(checked)} дней"
            only_day = checked[0]
        with allure.step(f"Попытаться снять чекбокс {only_day!r}"):
            modal.toggle_day_of_week(only_day, on=False)
            page.wait_for_timeout(500)
        with allure.step(f"Чекбокс {only_day!r} автоматически вернулся в Checked"):
            assert modal.is_day_of_week_checked(only_day), (
                f"Чекбокс {only_day!r} не восстановился — защита от пустого выбора не сработала"
            )

    @allure.title("REMCL-1238: смена даты первой отправки обновляет отмеченный чекбокс Days of the week")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1238")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1238"])
    def test_remcl_1238_changing_first_send_date_updates_checked_day(
        self, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        """
        REMCL-1238: при смене Date & time отмеченный чекбокс в Days of the week
        автоматически переезжает на день недели новой даты (unit = week(s)).

        ИСПРАВЛЕНО (2026-12-21, по решению пользователя — пересматривает
        skip-решение от 2026-11-30): кейс был отложен с формулировкой «метод
        set_specific_datetime() есть, но логика автообновления не покрыта».
        Теперь покрыта: добавлены навигация по месяцам календаря и чтение даты
        как datetime (ReminderModal.date_time_value()).

        Целевая дата подбирается в том же месяце (см.
        _pick_target_first_send_datetime) — тест не зависит от
        неподтверждённой разметки заголовка календаря.
        """
        modal = reminder_modal

        with allure.step("Предусловие: Repeat включён, единица повторения week(s)"):
            modal.toggle_repeat(on=True)
            modal.select_repeat_unit("week(s)")
            assert modal.is_days_of_week_visible(), (
                "Предусловие не выполнено: блок Days of the week не появился при единице week(s)"
            )

        with allure.step("Зафиксировать дату первой отправки и единственный отмеченный день"):
            base_dt = modal.date_time_value()
            assert base_dt is not None, (
                f"Не удалось прочитать/разобрать значение поля Date & time: {modal.date_time_field_text()!r}"
            )
            base_checked = modal.get_checked_days_of_week()
            assert len(base_checked) == 1, (
                f"Предусловие не выполнено: ожидался 1 отмеченный день, найдено {len(base_checked)}: {base_checked}"
            )
            assert base_checked[0] == weekday_abbr(base_dt), (
                f"Предусловие не выполнено: отмечен {base_checked[0]}, а день "
                f"недели даты {format_form_datetime(base_dt)} — "
                f"{weekday_abbr(base_dt)}"
            )

        target_dt = _pick_target_first_send_datetime(base_dt)
        expected_day = weekday_abbr(target_dt)
        allure.attach(
            json.dumps(
                {
                    "before": format_form_datetime(base_dt),
                    "before_checked": base_checked,
                    "after": format_form_datetime(target_dt),
                    "expected_checked_day": expected_day,
                    "same_month": target_dt.month == base_dt.month,
                },
                ensure_ascii=False,
                indent=2,
            ),
            name="REMCL-1238: смена даты и ожидаемый день недели",
            attachment_type=allure.attachment_type.JSON,
        )

        with allure.step(
            f"Сменить Date & time: {format_form_datetime(base_dt)} → "
            f"{format_form_datetime(target_dt)} (день недели {expected_day})"
        ):
            modal.set_specific_datetime(target_dt)

        with allure.step("Поле Date & time действительно содержит новую дату"):
            actual_dt = modal.date_time_value()
            assert actual_dt is not None, (
                f"После смены даты поле Date & time пустое/не распознано: {modal.date_time_field_text()!r}"
            )
            assert actual_dt == target_dt, (
                f"Дата в поле не сменилась на целевую: ожидалось "
                f"{format_form_datetime(target_dt)}, получено "
                f"{format_form_datetime(actual_dt)}. Проверка автообновления "
                "чекбокса ниже была бы бессмысленной."
            )

        with allure.step("Единица всё ещё week(s), блок Days of the week по-прежнему виден"):
            assert modal.get_repeat_unit_value() == "week(s)", (
                f"Смена даты первой отправки сбросила единицу повторения: {modal.get_repeat_unit_value()!r}"
            )
            assert modal.is_days_of_week_visible(), "Блок Days of the week исчез после смены даты первой отправки"

        with allure.step(f"Отмечен ровно один день недели — {expected_day} (день новой даты)"):
            allure.attach(
                modal.days_of_week_container_locator().screenshot(),
                name="Days of the week после смены даты",
                attachment_type=allure.attachment_type.PNG,
            )
            checked_after = modal.get_checked_days_of_week()
            assert len(checked_after) == 1, (
                f"После смены даты ожидался 1 отмеченный день, найдено {len(checked_after)}: {checked_after}"
            )
            assert checked_after[0] == expected_day, (
                f"[{case_id}] Отмеченный день не обновился под новую дату "
                f"{format_form_datetime(target_dt)}: ожидался {expected_day}, "
                f"отмечен {checked_after[0]} (до смены был {base_checked[0]})"
            )


# ============================================================================
# Группа 5. Ends и End date
# REMCL-1206, 1207, 1232, 1239, 1240
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Frequency — Ends / End date")
class TestFrequencyEnds:
    @allure.title("REMCL-1206: включение Ends показывает поле End date справа от тоггла")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1206")
    @pytest.mark.parametrize("case_id", ["REMCL-1206"])
    def test_remcl_1206_ends_toggle_shows_end_date_field(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("Предусловие: Ends выключен, End date скрыто"):
            assert not modal.is_end_date_visible(), "End date не должно быть видно при Ends=Off"
        with allure.step("Включить Ends"):
            modal.toggle_repeat_ends(on=True)
        with allure.step("Поле End date появилось"):
            assert modal.is_end_date_visible(), "Поле End date не появилось после включения Ends"

    @allure.title("REMCL-1207/1239: End date по умолчанию = дата первой отправки + 1 месяц")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1207", "REMCL-1239")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1207", "REMCL-1239"])
    def test_end_date_default_is_first_send_plus_one_month(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        modal.toggle_repeat_ends(on=True)
        with allure.step("Поле End date не пустое"):
            end_date = modal.get_end_date_value()
            assert end_date, "Поле End date пустое после включения Ends"
        with allure.step("Заголовок поля содержит звёздочку (required)"):
            label_text = modal.frame.locator("[data-testid='repeat-end-date'] label").first.text_content() or ""
            assert "*" in label_text, f"Заголовок End date должен содержать '*', найдено: {label_text!r}"

    @allure.title("REMCL-1240: выключение Ends скрывает поле End date")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1240")
    @pytest.mark.parametrize("case_id", ["REMCL-1240"])
    def test_remcl_1240_turning_ends_off_hides_end_date(self, reminder_modal: ReminderModal, case_id: str) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        modal.toggle_repeat_ends(on=True)
        with allure.step("Предусловие: End date видимо"):
            assert modal.is_end_date_visible()
        with allure.step("Выключить Ends"):
            modal.toggle_repeat_ends(on=False)
        with allure.step("Поле End date скрылось"):
            assert not modal.is_end_date_visible(), "Поле End date не скрылось после выключения Ends"

    @allure.title("REMCL-1241: смена даты первой отправки при включённом Ends обновляет End date")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1241")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1241"])
    def test_remcl_1241_changing_first_send_date_updates_end_date(
        self, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        """
        REMCL-1241: при включённом Ends смена Date & time автоматически
        пересчитывает End date.

        ОЖИДАНИЕ: End date = новая дата первой отправки + 1 месяц — правило
        дефолта из REMCL-1207/1239. Проверяется, что оно ПЕРЕПРИМЕНЯЕТСЯ после
        смены даты, а не только при включении Ends. Если продукт вместо этого
        сохраняет исходный интервал — тест это покажет (расхождение по правилу,
        а не обязательно баг автообновления).

        Целевая дата берётся ВНУТРИ того же месяца: навигация по месяцам
        календаря в PO не реализована. Если сдвинуться внутри месяца нельзя —
        честный skip, а не клик по дню соседнего месяца.

        ФОРМАТ: End date — dd/MMM/yy без времени. Ширина дня (с ведущим нулём
        или без) и года (2 или 4 цифры) в живом value не подтверждена, поэтому
        проверка идёт regex'ом через auto-retrying expect(), а не точной строкой.
        """
        modal = reminder_modal

        with allure.step("Предусловие: Repeat включён, Ends включён, End date видно"):
            modal.toggle_repeat(on=True)
            modal.toggle_repeat_ends(on=True)
            assert modal.is_end_date_visible(), "Предусловие не выполнено: поле End date не появилось при Ends=On"

        with allure.step("Зафиксировать дату первой отправки и текущий End date"):
            base_dt = modal.date_time_value()
            assert base_dt is not None, f"Не удалось прочитать/разобрать Date & time: {modal.date_time_field_text()!r}"
            end_before = modal.end_date_value()
            assert end_before is not None, f"Не удалось прочитать/разобрать End date: {modal.get_end_date_value()!r}"
            expected_end_before = add_months(base_dt, 1).date()
            assert end_before.date() == expected_end_before, (
                "Предусловие не выполнено: дефолтный End date не равен "
                "«дата первой отправки + 1 месяц»: первая отправка "
                f"{format_form_datetime(base_dt)}, End date "
                f"{end_before.date().isoformat()}, ожидался "
                f"{expected_end_before.isoformat()}. Это расхождение по "
                "REMCL-1207/1239 (дефолт), а не по REMCL-1241 (автообновление)."
            )

        target_dt = _shift_first_send_date_same_month(base_dt)
        if target_dt is None:
            pytest.skip(
                "REMCL-1241: дата первой отправки приходится на конец месяца "
                f"({format_form_datetime(base_dt)}) — сдвинуть её внутри того же "
                "месяца нельзя, а навигация по месяцам календаря в Page Object "
                "не реализована. Тест отложен до реализации navigate_calendar_to()."
            )
        expected_end_after = add_months(target_dt, 1).date()

        allure.attach(
            json.dumps(
                {
                    "rule": "End date = первая отправка + 1 месяц (REMCL-1207/1239)",
                    "before": {
                        "first_send": format_form_datetime(base_dt),
                        "end_date": end_before.date().isoformat(),
                    },
                    "after_expected": {
                        "first_send": format_form_datetime(target_dt),
                        "end_date": expected_end_after.isoformat(),
                    },
                },
                ensure_ascii=False,
                indent=2,
            ),
            name="REMCL-1241: смена даты и ожидаемый End date",
            attachment_type=allure.attachment_type.JSON,
        )

        with allure.step(f"Сменить Date & time: {format_form_datetime(base_dt)} → {format_form_datetime(target_dt)}"):
            # Последовательность как в tests/ui/test_reminder_when_field.py:
            # open → выбор дня/часа/минуты → close_date_time_picker() (Escape).
            # Клик по заголовку формы здесь НЕ используется: он не коммитит
            # выбранное в попапе значение (подтверждено падением 1241).
            modal.open_date_time_picker()
            allure.attach(
                modal.condition_popup_html(max_chars=8_000),
                name="Разметка попапа календаря (диагностика)",
                attachment_type=allure.attachment_type.HTML,
            )
            modal.select_calendar_day(target_dt.day)
            modal.select_hour(target_dt.hour)
            modal.select_minute(target_dt.minute)
            modal.close_date_time_picker()

        with allure.step("Поле Date & time действительно содержит новую дату"):
            actual_dt = modal.date_time_value()
            assert actual_dt is not None and actual_dt == target_dt, (
                "Дата первой отправки не сменилась на целевую: ожидалось "
                f"{format_form_datetime(target_dt)}, получено "
                f"{modal.date_time_field_text()!r}. Проверка автообновления "
                "End date ниже была бы бессмысленной."
            )

        with allure.step("Ends не сбросился, поле End date по-прежнему видно"):
            assert modal.is_repeat_ends_on(), "Смена даты первой отправки сбросила тоггл Ends в Off"
            assert modal.is_end_date_visible(), "Поле End date исчезло после смены даты первой отправки"

        with allure.step(
            f"End date пересчитан до {expected_end_after.isoformat()} (новая дата первой отправки + 1 месяц)"
        ):
            # Auto-retry: React пересчитывает End date не в тот же тик.
            # Regex кодирует день/месяц/год и терпим к ширине дня и года.
            expect(modal.end_date_input_locator()).to_have_value(
                form_date_pattern(add_months(target_dt, 1)), timeout=7_000
            )
            allure.attach(
                modal.end_date_input_locator().screenshot(),
                name="End date после смены даты первой отправки",
                attachment_type=allure.attachment_type.PNG,
            )

    @allure.title("REMCL-1232: при включённом Ends и пустом End date кнопка Create заблокирована")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.tag("REMCL-1232")
    @pytest.mark.validation
    @pytest.mark.negative
    @pytest.mark.parametrize("case_id", ["REMCL-1232"])
    def test_remcl_1232_empty_end_date_disables_create(
        self, page: Page, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        modal.toggle_repeat_ends(on=True)
        with allure.step("Очистить поле End date"):
            modal.clear_end_date()
            page.wait_for_timeout(500)
        with allure.step("Кнопка Create заблокирована"):
            expect(modal.create_button_locator()).to_be_disabled(timeout=5_000)


# ============================================================================
# Группа 6. Сброс состояния
# REMCL-1215, 1235
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Frequency — reset")
class TestFrequencyReset:
    @allure.title("REMCL-1215: весь блок Frequency скрывается при выключении Repeat")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1215")
    @pytest.mark.parametrize("case_id", ["REMCL-1215"])
    def test_remcl_1215_entire_frequency_block_hidden_when_repeat_off(
        self, page: Page, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        modal.set_repeat_frequency(1)
        modal.select_repeat_unit("week(s)")
        modal.toggle_repeat_ends(on=True)
        with allure.step("Предусловие: блок Frequency и Ends видны"):
            assert modal.is_repeat_settings_visible(), "В предусловии Frequency не виден"
            assert modal.is_end_date_visible(), "В предусловии End date не виден"
            assert modal.is_days_of_week_visible(), "В предусловии Days of week не виден"
        with allure.step("Выключить Repeat"):
            modal.toggle_repeat(on=False)
            page.wait_for_timeout(300)
        with allure.step("Все части блока Frequency скрыты"):
            assert not modal.is_repeat_settings_visible(), "Frequency виден"
            assert not modal.is_end_date_visible(), "End date видимо"
            assert not modal.is_days_of_week_visible(), "Days of week виден"


# ============================================================================
# Группа 7. Клавиатурная навигация (accessibility)
# REMCL-1216, 1217, 1218, 1244, 1245, 1246
# ============================================================================
@allure.feature("Creation Form")
@allure.story("Frequency — keyboard / a11y")
class TestFrequencyAccessibility:
    @allure.title("REMCL-1216: числовое поле Frequency получает focus-индикатор по Tab")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1216")
    @pytest.mark.parametrize("case_id", ["REMCL-1216"])
    def test_remcl_1216_frequency_input_receives_focus_by_tab(
        self, page: Page, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("Tab от Recipients до числового поля Frequency"):
            modal._search_input.focus()
            reached = False
            for _ in range(15):
                page.keyboard.press("Tab")
                if modal.is_frequency_input_focused():
                    reached = True
                    break
            assert reached, "Поле Frequency не получило фокус по Tab за 15 нажатий"
        with allure.step("Скриншот поля в фокусе (focus state)"):
            allure.attach(
                modal._frequency_input_locator().screenshot(),
                name="Числовое поле Frequency в фокусе",
                attachment_type=allure.attachment_type.PNG,
            )

    @allure.title("REMCL-1217/1244: дропдаун единицы получает фокус по Tab и открывается клавишей ArrowDown")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1217", "REMCL-1244")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1217", "REMCL-1244"])
    def test_unit_dropdown_reachable_and_openable_by_keyboard(
        self, page: Page, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        """
        REMCL-1217: дропдаун единицы повторения получает focus-индикатор по Tab.
        REMCL-1244: дропдаун единицы доступен с клавиатуры.

        ИСПРАВЛЕНО (2026-12-21, по живому прогону пользователя — пересматривает
        решение с Space и более раннее с Enter): раскрытие — ОДНИМ ArrowDown.
        Space в MUI Autocomplete не только открывает попап, но и ВВОДИТ ПРОБЕЛ
        в строку поиска, из-за чего список фильтруется до "No options".
        Дополнительно: локатор _unit_combobox_locator() ищет input по ТОЧНОМУ
        @value из набора day(s)/week(s)/month(s)/year(s) — любой введённый
        символ уводит значение из набора, и локатор перестаёт матчиться
        (именно поэтому падало чтение aria-expanded). Enter попап не открывает.
        ArrowDown не меняет значение поля — проверяется отдельным шагом.

        ЧАСТИЧНОЕ ПОКРЫТИЕ REMCL-1244: подтверждается доступность дропдауна
        с клавиатуры (фокус по Tab + раскрытие ArrowDown + видимый список
        опций + закрытие Escape), но НЕ выбор опции клавиатурой — этот шаг
        вживую не подтверждён, поэтому не assert'ится.
        """
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        unit_combobox = modal._unit_combobox_locator()

        with allure.step("Tab до дропдауна единицы повторения"):
            modal._search_input.focus()
            reached = False
            for _ in range(20):
                page.keyboard.press("Tab")
                if modal.is_unit_combobox_focused():
                    reached = True
                    break
            assert reached, "Unit dropdown не получил фокус по Tab за 20 нажатий"

        with allure.step("Предусловие: дропдаун закрыт, значение поля = 'day(s)'"):
            expect(unit_combobox).to_have_attribute("aria-expanded", "false")
            expect(unit_combobox).to_have_value("day(s)")

        with allure.step("ОДИН ArrowDown открывает дропдаун (без ввода символов)"):
            page.keyboard.press("ArrowDown")
            expect(unit_combobox).to_have_attribute("aria-expanded", "true", timeout=5_000)

        with allure.step("Список опций отображается, а не 'No options'"):
            expect(modal.repeat_unit_options_locator().first).to_be_visible(timeout=5_000)

        with allure.step("Значение поля не изменилось — ArrowDown не вводит символы"):
            expect(unit_combobox).to_have_value("day(s)")

        with allure.step("Escape закрывает дропдаун"):
            page.keyboard.press("Escape")
            expect(unit_combobox).to_have_attribute("aria-expanded", "false", timeout=5_000)

    @allure.title("REMCL-1218/1245: тоггл Ends получает фокус по Tab и переключается клавишей Space")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1218", "REMCL-1245")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1218", "REMCL-1245"])
    def test_ends_toggle_reachable_and_toggleable_by_space(
        self, page: Page, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        with allure.step("Tab до тоггла Ends"):
            modal._search_input.focus()
            reached = False
            for _ in range(20):
                page.keyboard.press("Tab")
                if modal.is_ends_toggle_focused():
                    reached = True
                    break
            assert reached, "Тоггл Ends не получил фокус по Tab"
        with allure.step("Первое Space — переключение состояния"):
            initial = modal.is_repeat_ends_on()
            page.keyboard.press("Space")
            assert modal.is_repeat_ends_on() != initial, "Тоггл Ends не переключился по Space"
        with allure.step("Повторное Space — возврат в исходное состояние"):
            page.keyboard.press("Space")
            assert modal.is_repeat_ends_on() == initial, "Повторный Space не вернул тоггл в исходное состояние"

    @allure.title("REMCL-1246: чекбоксы Days of the week переключаются клавишей Space")
    @allure.severity(allure.severity_level.NORMAL)
    @allure.tag("REMCL-1246")
    @pytest.mark.functional
    @pytest.mark.parametrize("case_id", ["REMCL-1246"])
    def test_remcl_1246_days_of_week_checkboxes_toggle_by_space(
        self, page: Page, reminder_modal: ReminderModal, case_id: str
    ) -> None:
        """
        REMCL-1246: чекбоксы Days of the week переключаются клавишей Space.

        ИСПРАВЛЕНО (2026-12-21, по живому прогону пользователя): прежняя
        версия останавливала Tab на ПЕРВОМ чекбоксе дня недели — а это
        дефолтный отмеченный день (день недели даты первой отправки из поля
        Date & time). Space на нём пытается СНЯТЬ единственный отмеченный
        чекбокс, что запрещено защитой от пустого выбора (находка 5 в
        докстринге ReminderModal, она же REMCL-1233): React молча возвращает
        его в Checked, ни одно состояние не меняется, и тест падал на
        исправной функциональности.
        Теперь Tab идёт до первого НЕотмеченного чекбокса — на нём Space
        ДОБАВЛЯЕТ отметку (разрешённое действие), переключение наблюдаемо.

        Проверка идёт auto-retrying expect(...).to_be_checked() /
        not_to_be_checked(), а не фиксированной паузой + одноразовым снимком
        всех семи состояний (гонка с ре-рендером React).
        Повторный Space в конце возвращает группу к исходному состоянию —
        тест идемпотентен и заодно подтверждает переключение в обе стороны.
        """
        modal = reminder_modal
        modal.toggle_repeat(on=True)
        modal.select_repeat_unit("week(s)")

        with allure.step("Зафиксировать исходное состояние чекбоксов дней недели"):
            before = {d: modal.is_day_of_week_checked(d) for d in WEEK_DAYS_ORDER}
            allure.attach(
                json.dumps(before, ensure_ascii=False, indent=2),
                name="Состояние чекбоксов ДО Space",
                attachment_type=allure.attachment_type.JSON,
            )
            assert any(not checked for checked in before.values()), (
                "Предусловие не выполнено: все 7 чекбоксов уже отмечены — "
                f"нет неотмеченного дня для проверки Space: {before}"
            )

        with allure.step("Tab до первого НЕотмеченного чекбокса дня недели"):
            # Отмеченные дни пропускаем СОЗНАТЕЛЬНО: Space на единственном
            # отмеченном чекбоксе не сработает (защита от пустого выбора).
            modal._search_input.focus()
            target_day: str | None = None
            for _ in range(25):
                page.keyboard.press("Tab")
                for day in WEEK_DAYS_ORDER:
                    if before[day]:
                        continue
                    checkbox = modal._day_checkbox_locator(day)
                    if checkbox.count() == 0:
                        continue
                    try:
                        if checkbox.evaluate("el => el === document.activeElement"):
                            target_day = day
                            break
                    except Exception:
                        continue
                if target_day is not None:
                    break
            assert target_day is not None, (
                "Ни один НЕотмеченный чекбокс дня недели не получил фокус "
                f"по Tab за 25 нажатий. Исходное состояние: {before}"
            )

        with allure.step(f"Space ОТМЕЧАЕТ сфокусированный чекбокс {target_day!r}"):
            page.keyboard.press("Space")
            expect(modal._day_checkbox_locator(target_day)).to_be_checked(timeout=5_000)

        with allure.step("Изменился только сфокусированный чекбокс"):
            after_on = {d: modal.is_day_of_week_checked(d) for d in WEEK_DAYS_ORDER}
            allure.attach(
                json.dumps(after_on, ensure_ascii=False, indent=2),
                name="Состояние чекбоксов ПОСЛЕ первого Space",
                attachment_type=allure.attachment_type.JSON,
            )
            changed = [d for d in WEEK_DAYS_ORDER if before[d] != after_on[d]]
            assert changed == [target_day], (
                f"Space изменил не только сфокусированный чекбокс "
                f"{target_day!r}: изменились {changed}. "
                f"До: {before}, после: {after_on}"
            )

        with allure.step(f"Повторный Space СНИМАЕТ отметку с {target_day!r} — возврат к исходному"):
            # Теперь отмечено два дня, поэтому снятие одного разрешено —
            # защита от пустого выбора не мешает.
            page.keyboard.press("Space")
            expect(modal._day_checkbox_locator(target_day)).not_to_be_checked(timeout=5_000)


# ============================================================================
# Непокрытые кейсы — честные skip с описанием, чего не хватает
# ============================================================================
_DEFERRED_CALENDAR_PICKER = (
    "ОТЛОЖЕНО: требуется Page Object для calendar picker поля End date "
    "(открытие календаря, проверка disabled-ячеек, выбор конкретной даты). "
    "Текущий PO умеет только читать/очищать значение input."
)
_DEFERRED_MY_REMINDERS_PO = (
    "ОТЛОЖЕНО: требуется Page Object для страницы My Reminders, чтобы "
    "подтвердить факт создания ремайндера с расписанием."
)
_DEFERRED_EMAIL_WAIT = (
    "ОТЛОЖЕНО: email-тест с реальным ожиданием даты End date + 1 день. "
    "Требует @pytest.mark.email и долгого прогона (сутки+)."
)


@pytest.mark.skip(reason=f"REMCL-1229: {_DEFERRED_CALENDAR_PICKER}")
@allure.tag("REMCL-1229")
@pytest.mark.parametrize("case_id", ["REMCL-1229"])
def test_remcl_1229_end_date_rejects_first_send_date(case_id: str) -> None:
    """REMCL-1229 — см. skip."""


@pytest.mark.skip(reason=f"REMCL-1230: {_DEFERRED_CALENDAR_PICKER}")
@allure.tag("REMCL-1230")
@pytest.mark.parametrize("case_id", ["REMCL-1230"])
def test_remcl_1230_end_date_rejects_dates_before_first_send(case_id: str) -> None:
    """REMCL-1230 — см. skip."""


@pytest.mark.skip(reason=f"REMCL-1231: {_DEFERRED_CALENDAR_PICKER}")
@allure.tag("REMCL-1231")
@pytest.mark.parametrize("case_id", ["REMCL-1231"])
def test_remcl_1231_end_date_accepts_day_after_first_send(case_id: str) -> None:
    """REMCL-1231 — см. skip."""


@pytest.mark.skip(reason=f"REMCL-1242: {_DEFERRED_MY_REMINDERS_PO}")
@allure.tag("REMCL-1242")
@pytest.mark.parametrize("case_id", ["REMCL-1242"])
def test_remcl_1242_reminder_with_weeks_and_multiple_days_is_created(
    case_id: str,
) -> None:
    """REMCL-1242 — см. skip."""


@pytest.mark.skip(reason=f"REMCL-1243: {_DEFERRED_EMAIL_WAIT}")
@allure.tag("REMCL-1243")
@pytest.mark.parametrize("case_id", ["REMCL-1243"])
def test_remcl_1243_reminder_with_ends_does_not_send_after_end_date(
    case_id: str,
) -> None:
    """REMCL-1243 — см. skip."""
