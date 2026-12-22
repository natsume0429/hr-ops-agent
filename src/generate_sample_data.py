"""Generate fully synthetic HR attendance data (no real people, no real company).

Usage: python src/generate_sample_data.py
Writes data/attendance_sample.csv with one work week for 12 fictional employees.
Deterministic seed so the demo output is reproducible.
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

DEPARTMENTS = ["Engineering", "Sales", "HR", "Operations"]
FIRST = ["Aoi", "Ren", "Sakura", "Kaito", "Yui", "Sora", "Mei", "Haru", "Rin", "Daichi", "Nana", "Sho"]


def main() -> None:
    rng = random.Random(42)
    monday = date(2026, 12, 14)  # a Monday
    rows = []
    for i, name in enumerate(FIRST, start=1):
        emp_id = f"E{i:03d}"
        dept = DEPARTMENTS[(i - 1) % len(DEPARTMENTS)]
        for offset in range(5):  # Mon-Fri
            day = monday + timedelta(days=offset)
            # A few planted anomalies so the checker has something to find:
            if emp_id == "E003" and offset == 2:
                rows.append([emp_id, name, dept, day.isoformat(), "", "18:05", "present"])  # missing clock-in
                continue
            if emp_id == "E007" and offset == 3:
                rows.append([emp_id, name, dept, day.isoformat(), "09:02", "23:40", "present"])  # very long day
                continue
            if rng.random() < 0.04:
                rows.append([emp_id, name, dept, day.isoformat(), "", "", "paid_leave"])
                continue
            start_min = 9 * 60 + rng.randint(-15, 25)
            work_min = rng.randint(450, 570)  # 7.5h - 9.5h incl. break handled downstream
            end_min = start_min + work_min + 60  # +1h lunch break
            fmt = lambda m: f"{m // 60:02d}:{m % 60:02d}"
            rows.append([emp_id, name, dept, day.isoformat(), fmt(start_min), fmt(end_min), "present"])

    out = Path(__file__).resolve().parent.parent / "data" / "attendance_sample.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["employee_id", "employee_name", "department", "date", "clock_in", "clock_out", "status"])
        w.writerows(rows)
    print(f"Wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
