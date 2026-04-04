"""Pure native functions: meta::pure::functions::date::*"""

from __future__ import annotations

from datetime import date, datetime, timedelta


def pure_today() -> date:
    return date.today()


def pure_now() -> datetime:
    return datetime.now()


def pure_year(d: date | datetime) -> int:
    return d.year


def pure_month_number(d: date | datetime) -> int:
    return d.month


def pure_day_of_month(d: date | datetime) -> int:
    return d.day


def pure_hour(d: datetime) -> int:
    return d.hour


def pure_minute(d: datetime) -> int:
    return d.minute


def pure_second(d: datetime) -> int:
    return d.second


def pure_date_diff(d1: date, d2: date, unit: str) -> int:
    delta = d1 - d2
    match unit:
        case "DAYS":
            return delta.days
        case "HOURS":
            return delta.days * 24 + delta.seconds // 3600
        case "MINUTES":
            return delta.days * 1440 + delta.seconds // 60
        case "SECONDS":
            return delta.days * 86400 + delta.seconds
        case _:
            raise ValueError(f"Unknown duration unit: {unit}")


def pure_adjust_date(d: date, count: int, unit: str) -> date:
    match unit:
        case "DAYS":
            return d + timedelta(days=count)
        case "WEEKS":
            return d + timedelta(weeks=count)
        case "MONTHS":
            month = d.month + count
            year = d.year + (month - 1) // 12
            month = (month - 1) % 12 + 1
            day = min(d.day, _days_in_month(year, month))
            return d.replace(year=year, month=month, day=day)
        case "YEARS":
            return d.replace(year=d.year + count)
        case _:
            raise ValueError(f"Unsupported adjust unit: {unit}")


def _days_in_month(year: int, month: int) -> int:
    import calendar

    return calendar.monthrange(year, month)[1]


def pure_day_of_week(d: date) -> str:
    return d.strftime("%A")


def pure_day_of_year(d: date) -> int:
    return d.timetuple().tm_yday


def pure_week_of_year(d: date) -> int:
    return d.isocalendar()[1]


def pure_date_part(d: datetime | date) -> date:
    if isinstance(d, datetime):
        return d.date()
    return d


def pure_first_day_of_month(d: date) -> date:
    return d.replace(day=1)


def pure_first_day_of_quarter(d: date) -> date:
    q_month = ((d.month - 1) // 3) * 3 + 1
    return d.replace(month=q_month, day=1)


def pure_first_day_of_week(d: date) -> date:
    return d - timedelta(days=d.weekday())


def pure_first_day_of_year(d: date) -> date:
    return d.replace(month=1, day=1)


def pure_first_hour_of_day(d: datetime) -> datetime:
    return d.replace(hour=0, minute=0, second=0, microsecond=0)


def pure_first_minute_of_hour(d: datetime) -> datetime:
    return d.replace(minute=0, second=0, microsecond=0)


def pure_first_second_of_minute(d: datetime) -> datetime:
    return d.replace(second=0, microsecond=0)


def pure_first_millisecond_of_second(d: datetime) -> datetime:
    return d.replace(microsecond=0)


def pure_most_recent_day_of_week(d: date, day_name: str) -> date:
    target = _day_name_to_number(day_name)
    days_back = (d.weekday() - target) % 7
    if days_back == 0:
        days_back = 0  # same day counts as most recent
    return d - timedelta(days=days_back)


def pure_previous_day_of_week(d: date, day_name: str) -> date:
    target = _day_name_to_number(day_name)
    days_back = (d.weekday() - target) % 7
    if days_back == 0:
        days_back = 7
    return d - timedelta(days=days_back)


def _day_name_to_number(name: str) -> int:
    mapping = {
        "Monday": 0,
        "Tuesday": 1,
        "Wednesday": 2,
        "Thursday": 3,
        "Friday": 4,
        "Saturday": 5,
        "Sunday": 6,
    }
    return mapping[name]


def pure_has_year(d: date) -> bool:
    return True


def pure_has_month(d: date) -> bool:
    return hasattr(d, "_has_month") or isinstance(d, date)


def pure_has_day(d: date) -> bool:
    return hasattr(d, "_has_day") or isinstance(d, date)


def pure_has_hour(d: date) -> bool:
    return isinstance(d, datetime)


def pure_has_minute(d: date) -> bool:
    return isinstance(d, datetime)


def pure_has_second(d: date) -> bool:
    return isinstance(d, datetime)


def pure_has_subsecond(d: date) -> bool:
    return isinstance(d, datetime) and d.microsecond > 0
