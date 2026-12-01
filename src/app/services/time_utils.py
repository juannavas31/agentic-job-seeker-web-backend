import re
from datetime import datetime, timedelta, timezone

_TIME_RANGE_PATTERN = re.compile(r"\d{2}[DH]")


def validate_time_range(time_range: str) -> str:
    if not isinstance(time_range, str) or _TIME_RANGE_PATTERN.fullmatch(time_range) is None:
        raise ValueError("time_range must be two digits followed by D or H")
    return time_range


def get_time_stamp(time_range: str) -> str:
    validated_range = validate_time_range(time_range)
    amount = int(validated_range[:2])
    unit = validated_range[-1]
    interval = timedelta(days=amount) if unit == "D" else timedelta(hours=amount)
    return (datetime.now(timezone.utc) - interval).isoformat()
