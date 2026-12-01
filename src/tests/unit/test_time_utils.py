from datetime import datetime, timedelta, timezone

import pytest

from app.services.time_utils import get_time_stamp, validate_time_range


@pytest.mark.parametrize("time_range", ["00D", "01H", "99D", "24H"])
def test_validate_time_range_accepts_two_digits_and_unit(time_range: str) -> None:
    assert validate_time_range(time_range) == time_range


@pytest.mark.parametrize(
    "time_range",
    ["", "1D", "001D", "01", "01W", " 01D", "01D ", "01d", None],
)
def test_validate_time_range_rejects_invalid_values(time_range: str | None) -> None:
    with pytest.raises(ValueError, match="two digits followed by D or H"):
        validate_time_range(time_range)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("time_range", "interval"),
    [("02D", timedelta(days=2)), ("03H", timedelta(hours=3))],
)
def test_get_time_stamp_returns_utc_cutoff(
    time_range: str,
    interval: timedelta,
) -> None:
    before = datetime.now(timezone.utc)
    cutoff = datetime.fromisoformat(get_time_stamp(time_range))
    after = datetime.now(timezone.utc)

    assert cutoff.tzinfo == timezone.utc
    assert before - interval <= cutoff <= after - interval
