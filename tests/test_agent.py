"""Smoke tests: python -m pytest tests/  (or run this file directly)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from hr_ops_agent import DayRecord, _validate, aggregate  # noqa: E402


def test_missing_clock_in_flagged():
    r = DayRecord("E001", "Test", "HR", "2026-12-14", "", "18:00", "present")
    _validate(r)
    assert any("Missing clock-in" in i for i in r.issues)


def test_normal_day_hours():
    r = DayRecord("E001", "Test", "HR", "2026-12-14", "09:00", "18:00", "present")
    _validate(r)
    assert r.worked_min == 8 * 60 and not r.issues


def test_leave_day_no_hours():
    r = DayRecord("E001", "Test", "HR", "2026-12-14", "", "", "paid_leave")
    _validate(r)
    agg = aggregate([r])
    assert agg["by_emp"]["E001"]["leave_days"] == 1


if __name__ == "__main__":
    test_missing_clock_in_flagged()
    test_normal_day_hours()
    test_leave_day_no_hours()
    print("all tests passed")
