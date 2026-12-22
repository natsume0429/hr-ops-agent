"""HR Ops Agent — MVP core.

Pipeline: attendance CSV -> validate -> aggregate -> anomaly check -> weekly report (Markdown).

Design choices (interview talking points):
- Pure standard library for the core, so it runs anywhere with zero install.
- The LLM is an *optional* layer: without an API key the agent still produces
  the full report with a rule-based summary. With HR_AGENT_LLM_API_KEY set,
  `summarize_with_llm` is the single integration point (stub for now).
- Every anomaly is explained in plain language, because HR staff — not
  engineers — are the users who have to act on it.
- Synthetic data only in this repo. Never point this at real employee data
  without a privacy review.

Usage:
    python src/generate_sample_data.py
    python src/hr_ops_agent.py data/attendance_sample.csv
Output: output/weekly_report.md
"""
from __future__ import annotations

import csv
import os
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

LUNCH_BREAK_MIN = 60
LONG_DAY_MIN = 12 * 60          # flag days longer than 12h incl. break
OVERTIME_WEEK_MIN = 45 * 60     # flag weekly working time over 45h (demo threshold)


@dataclass
class DayRecord:
    employee_id: str
    name: str
    department: str
    date: str
    clock_in: str
    clock_out: str
    status: str
    worked_min: int = 0
    issues: list[str] = field(default_factory=list)


def _to_min(hhmm: str) -> int | None:
    try:
        h, m = hhmm.strip().split(":")
        return int(h) * 60 + int(m)
    except (ValueError, AttributeError):
        return None


def load_records(path: Path) -> list[DayRecord]:
    records = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rec = DayRecord(
                employee_id=row["employee_id"].strip(),
                name=row["employee_name"].strip(),
                department=row["department"].strip(),
                date=row["date"].strip(),
                clock_in=(row.get("clock_in") or "").strip(),
                clock_out=(row.get("clock_out") or "").strip(),
                status=(row.get("status") or "").strip(),
            )
            _validate(rec)
            records.append(rec)
    return records


def _validate(rec: DayRecord) -> None:
    """Data-quality + anomaly rules. Each issue is written for an HR reader."""
    if rec.status == "paid_leave":
        if rec.clock_in or rec.clock_out:
            rec.issues.append("Paid leave day but clock times are recorded — please confirm.")
        return
    start, end = _to_min(rec.clock_in), _to_min(rec.clock_out)
    if start is None and end is not None:
        rec.issues.append("Missing clock-in time (clock-out exists).")
        return
    if end is None and start is not None:
        rec.issues.append("Missing clock-out time (clock-in exists).")
        return
    if start is None and end is None:
        rec.issues.append("No clock times and status is not paid leave — absence or missing punch?")
        return
    span = end - start
    if span <= 0:
        rec.issues.append("Clock-out is not after clock-in — check for AM/PM or date errors.")
        return
    rec.worked_min = max(span - LUNCH_BREAK_MIN, 0)
    if span > LONG_DAY_MIN:
        rec.issues.append(f"Very long day: {span // 60}h{span % 60:02d}m on site. Check workload / health.")


def aggregate(records: list[DayRecord]) -> dict:
    by_emp: dict[str, dict] = {}
    by_dept: dict[str, dict] = defaultdict(lambda: {"worked_min": 0, "headcount": set(), "leave_days": 0})
    for r in records:
        emp = by_emp.setdefault(r.employee_id, {
            "name": r.name, "department": r.department,
            "worked_min": 0, "days_present": 0, "leave_days": 0, "issues": [],
        })
        emp["worked_min"] += r.worked_min
        if r.status == "paid_leave":
            emp["leave_days"] += 1
            by_dept[r.department]["leave_days"] += 1
        elif r.worked_min > 0:
            emp["days_present"] += 1
        for issue in r.issues:
            emp["issues"].append(f"{r.date}: {issue}")
        by_dept[r.department]["worked_min"] += r.worked_min
        by_dept[r.department]["headcount"].add(r.employee_id)
    for emp in by_emp.values():
        if emp["worked_min"] > OVERTIME_WEEK_MIN:
            emp["issues"].append(
                f"Weekly working time {emp['worked_min'] / 60:.1f}h exceeds the 45h demo threshold."
            )
    return {"by_emp": by_emp, "by_dept": by_dept}


def rule_based_summary(agg: dict) -> str:
    emps = agg["by_emp"]
    total_h = sum(e["worked_min"] for e in emps.values()) / 60
    flagged = {eid: e for eid, e in emps.items() if e["issues"]}
    leave = sum(e["leave_days"] for e in emps.values())
    lines = [
        f"This week: {len(emps)} employees, {total_h:.1f} total working hours, "
        f"{leave} paid-leave day(s).",
    ]
    if flagged:
        lines.append(f"{len(flagged)} employee(s) need an HR check before payroll cutoff:")
        for eid, e in sorted(flagged.items()):
            for issue in e["issues"]:
                lines.append(f"- {e['name']} ({eid}, {e['department']}): {issue}")
    else:
        lines.append("No anomalies detected. Data is ready for the next step.")
    return "\n".join(lines)


def summarize_with_llm(agg: dict) -> str | None:
    """Optional LLM layer. Returns None (fall back to rules) without a key.

    TODO(roadmap): call the configured provider with the aggregated numbers
    only — never raw personal rows — and ask for a manager-ready summary
    in EN/JA. Keep the rule-based output as the auditable source of truth.
    """
    if not os.environ.get("HR_AGENT_LLM_API_KEY"):
        return None
    return None  # integration point; intentionally not wired in the MVP


def render_report(records: list[DayRecord], agg: dict) -> str:
    dates = sorted({r.date for r in records})
    summary = summarize_with_llm(agg) or rule_based_summary(agg)
    out = [
        "# HR Weekly Report (synthetic demo data)",
        "",
        f"Period: {dates[0]} to {dates[-1]}  |  Generated by hr-ops-agent",
        "",
        "## Summary",
        "",
        summary,
        "",
        "## By department",
        "",
        "| Department | Headcount | Total hours | Avg h/person | Leave days |",
        "|---|---:|---:|---:|---:|",
    ]
    for dept, d in sorted(agg["by_dept"].items()):
        hc = len(d["headcount"])
        out.append(
            f"| {dept} | {hc} | {d['worked_min'] / 60:.1f} | "
            f"{d['worked_min'] / 60 / hc:.1f} | {d['leave_days']} |"
        )
    out += ["", "## By employee", "",
            "| ID | Name | Dept | Days | Hours | Leave | Flags |",
            "|---|---|---|---:|---:|---:|---:|"]
    for eid, e in sorted(agg["by_emp"].items()):
        out.append(
            f"| {eid} | {e['name']} | {e['department']} | {e['days_present']} | "
            f"{e['worked_min'] / 60:.1f} | {e['leave_days']} | {len(e['issues'])} |"
        )
    out += ["", "---",
            "_Demo only: all people and numbers are synthetic. Thresholds are "
            "illustrative, not legal advice; confirm working-time rules with a "
            "qualified professional before operational use._", ""]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    records = load_records(Path(argv[1]))
    agg = aggregate(records)
    report = render_report(records, agg)
    out_path = Path(__file__).resolve().parent.parent / "output" / "weekly_report.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")
    print(report)
    print(f"[saved to {out_path}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
