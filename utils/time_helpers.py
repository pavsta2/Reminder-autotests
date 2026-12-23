"""
Хелперы для вычисления времени исполнения ремайндера в тестах (REMCL-1114/
1115/1116/1118/1119, см. tests/ui/test_reminder_recipients.py).

Поле "Date & time" в модалке New reminder (см. pages/components/
reminder_modal.py, п.13 докстринга модуля — set_specific_datetime/
select_minute) позволяет выбрать минуту ТОЛЬКО с шагом 5 (00, 05, 10, ...,
55) — подтверждено живым просмотром через built-in browser 2026-11-18
(прямой ввод цифр с клавиатуры в поле не меняет значение; единственный
рабочий способ — клик по пункту скроллируемого списка в открытом попапе).
round_up_to_next_five_minutes() даёт вызывающему тесту ближайшее БУДУЩЕЕ
время, кратное 5 минутам, которое реально можно выставить через UI.
"""

from __future__ import annotations

import calendar
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Поле "Date & time" в модалке показывает время в Europe/Moscow — см.
# tests/ui/test_reminder_recipients.py (там та же константа объявлена
# локально; ДОБАВЛЕНО сюда 2026-11-20, чтобы email-тесты других полей —
# tests/ui/test_reminder_message.py — не копировали её).
MOSCOW_TZ = ZoneInfo("Europe/Moscow")

# Запас на задержку срабатывания ремайндера на сервере ПОСЛЕ наступления
# запланированного момента (не измерен — см. подробное обоснование у
# _PLUGIN_SCHEDULE_POLL_BUFFER_S в tests/ui/test_reminder_recipients.py).
PLUGIN_SCHEDULE_POLL_BUFFER_S = 5 * 60


def round_up_to_next_five_minutes(moment: datetime, min_buffer: timedelta = timedelta(minutes=1)) -> datetime:
    """
    Округляет `moment` + `min_buffer` ВВЕРХ до ближайшей минуты, кратной 5,
    обнуляя секунды/микросекунды.

    `min_buffer` — минимальный запас на то, что между вычислением времени
    в тесте (например, datetime.now(timezone_...)) и реальным кликом
    Create в модалке пройдёт какое-то (небольшое) время: без этого запаса
    "сейчас + округление" иногда могло бы округлиться НАЗАД к уже
    прошедшей минуте (например, если сейчас 12:04:59.9 — округление без
    буфера дало бы 12:05:00, что технически ещё не прошло, но крайне
    близко к границе; буфер в 1 минуту по умолчанию даёт более безопасный
    запас). Для REMCL-1114 и т.п. ("ремайндер на несколько минут вперёд")
    вызывающий тест обычно передаёт свой собственный `moment` уже со
    сдвигом на нужное число минут, а `min_buffer` оставляет дефолтным —
    тогда итоговое время будет "не раньше, чем moment + N минут + запас,
    округлённое вверх до кратного 5".

    Пример: moment=12:01:00, min_buffer=1 мин -> 12:02:00 -> округление
    вверх до кратного 5 -> 12:05:00.
    """
    target = (moment + min_buffer).replace(second=0, microsecond=0)
    remainder = target.minute % 5
    if remainder:
        target += timedelta(minutes=5 - remainder)
    return target


# ============================================================================
# Формат поля Date & time / End date в форме ремайндера: "20/Dec/26 20:00"
# ДОБАВЛЕНО (2026-12-21) для REMCL-1238: нужен день недели даты первой отправки,
# чтобы сверить его с отмеченным чекбоксом Days of the week.
# ============================================================================
FORM_DATETIME_FORMAT = "dd/MMM/yy HH:mm"

# Порядок совпадает с порядком чекбоксов в UI: Mon..Sun.
WEEKDAY_ABBR: tuple[str, ...] = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

_MONTH_ABBR: tuple[str, ...] = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
_MONTH_ABBR_TO_NUM: dict[str, int] = {name.lower(): num for num, name in enumerate(_MONTH_ABBR, start=1)}

# НЕ используем strptime(..., "%d/%b/%y %H:%M"): %b зависит от LC_TIME процесса,
# а форма всегда рендерит английские аббревиатуры месяцев.
_FORM_DATETIME_RE = re.compile(r"^\s*(\d{1,2})/([A-Za-z]{3})/(\d{2}|\d{4})\s+(\d{1,2}):(\d{2})\s*$")


def parse_form_datetime(text: str) -> datetime:
    """
    Парсит значение поля Date & time ("20/Dec/26 20:00") в naive datetime.
    Бросает ValueError с исходной строкой в сообщении — падение теста сразу
    показывает, какой текст не распознан.
    """
    match = _FORM_DATETIME_RE.match(text or "")
    if not match:
        raise ValueError(
            f"Не удалось разобрать дату формы {text!r}: ожидался формат "
            f"{FORM_DATETIME_FORMAT!r}, например '20/Dec/26 20:00'."
        )
    day, month_abbr, year_raw, hour, minute = match.groups()
    month = _MONTH_ABBR_TO_NUM.get(month_abbr.lower())
    if month is None:
        raise ValueError(f"Неизвестная аббревиатура месяца {month_abbr!r} в значении {text!r}.")
    year = int(year_raw)
    if len(year_raw) == 2:
        year += 2000
    return datetime(year, month, int(day), int(hour), int(minute))


def format_form_datetime(value: datetime) -> str:
    """Форматирует datetime в строку вида '20/Dec/26 20:00' (для логов/Allure)."""
    return f"{value.day:02d}/{_MONTH_ABBR[value.month - 1]}/{value.year % 100:02d} {value.hour:02d}:{value.minute:02d}"


def weekday_abbr(value: datetime) -> str:
    """Аббревиатура дня недели в порядке UI-чекбоксов: Mon..Sun."""
    return WEEKDAY_ABBR[value.weekday()]


def floor_to_five_minutes(value: datetime) -> datetime:
    """
    Округляет минуту ВНИЗ до сетки 5 (ограничение UI: 00, 05, ..., 55).
    Нужна, когда целевое время вычисляется арифметически, а не читается из UI.
    """
    return value.replace(minute=(value.minute // 5) * 5, second=0, microsecond=0)


# ============================================================================
# End date: формат dd/MMM/yy — БЕЗ времени (в отличие от Date & time).
# ДОБАВЛЕНО (2026-12-21) для REMCL-1241.
# Подтверждение формата: placeholder "dd/MMM/yy" + работающая посегментная
# очистка DD → MMM → YY (находка 6 в докстринге ReminderModal).
# ============================================================================
MONTH_ABBR: tuple[str, ...] = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
_MONTH_ABBR_TO_NUM: dict[str, int] = {name.lower(): num for num, name in enumerate(MONTH_ABBR, start=1)}

# Хвост " HH:mm" допускается и ИГНОРИРУЕТСЯ — страховка на случай, если в
# какой-то сборке End date начнёт рендериться с временем.
_FORM_DATE_RE = re.compile(r"^\s*(\d{1,2})/([A-Za-z]{3})/(\d{2}|\d{4})(?:\s+\d{1,2}:\d{2})?\s*$")


def parse_form_date(text: str) -> datetime:
    """
    Парсит значение поля End date ("20/Jan/27") в naive datetime (время 00:00).
    Месяц — по явному английскому словарю, НЕ через %b (зависит от LC_TIME).
    Бросает ValueError с исходной строкой в сообщении.
    """
    match = _FORM_DATE_RE.match(text or "")
    if not match:
        raise ValueError(
            f"Не удалось разобрать дату формы {text!r}: ожидался формат 'dd/MMM/yy', например '20/Jan/27'."
        )
    day_raw, month_abbr, year_raw = match.groups()
    month = _MONTH_ABBR_TO_NUM.get(month_abbr.lower())
    if month is None:
        raise ValueError(f"Неизвестная аббревиатура месяца {month_abbr!r} в значении {text!r}.")
    year = int(year_raw)
    if len(year_raw) == 2:
        year += 2000
    return datetime(year, month, int(day_raw))


def format_form_date(value: datetime) -> str:
    """Форматирует datetime в строку вида '20/Jan/27' (для логов/Allure)."""
    return f"{value.day:02d}/{MONTH_ABBR[value.month - 1]}/{value.year % 100:02d}"


def add_months(value: datetime, months: int) -> datetime:
    """
    Прибавляет календарные месяцы с КЛАМПИНОГО конца месяца:
    31 янв + 1 месяц → 28 (29) фев. timedelta(days=30) для этого не годится.
    Время суток сохраняется.
    """
    total = value.year * 12 + (value.month - 1) + months
    year, month_index = divmod(total, 12)
    month = month_index + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


def form_date_pattern(value: datetime) -> re.Pattern[str]:
    """
    Regex ожидаемого значения поля End date для expect(...).to_have_value().
    Допускает день с ведущим нулём и без, год из 2 или 4 цифр: ширина дня и
    года в живом value не подтверждена (placeholder говорит 'dd'/'yy', но
    для однoзначных дней рендер не снят). Сравнение по regex даёт auto-retry
    и не падает из-за форматирования.
    """
    return re.compile(
        rf"^0?{value.day}/{MONTH_ABBR[value.month - 1]}/"
        rf"(?:{value.year % 100:02d}|{value.year})$",
        re.IGNORECASE,
    )
