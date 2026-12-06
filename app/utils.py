import math
from datetime import datetime


def optional_float(value, field):
    value = (value or "").strip() if isinstance(value, str) else value
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a number.")
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a number.")
    return number


def optional_int(value, field):
    number = optional_float(value, field)
    if number is None:
        return None
    if number != int(number):
        raise ValueError(f"{field} must be a whole number.")
    return int(number)


def required_text(value, field, max_len):
    value = (value or "").strip()
    if not value:
        raise ValueError(f"{field} is required.")
    if len(value) > max_len:
        raise ValueError(f"{field} must be {max_len} characters or fewer.")
    return value


def optional_text(value, field, max_len):
    value = (value or "").strip()
    if len(value) > max_len:
        raise ValueError(f"{field} must be {max_len} characters or fewer.")
    return value or None


def parse_date(value):
    """'YYYY-MM-DD' from a date input, or None."""
    value = (value or "").strip()
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_datetime_local(value, field):
    """'YYYY-MM-DDTHH:MM' from a datetime-local input, or None."""
    value = (value or "").strip()
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise ValueError(f"{field} is not a valid date and time.")
