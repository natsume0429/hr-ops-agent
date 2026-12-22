# hr-ops-agent

An HR operations assistant that turns raw attendance data into a checked,
manager-ready weekly report — built by an HR Ops / data analyst who got
tired of doing this by hand in Excel every week.

**Status: MVP.** The core pipeline runs today on synthetic data with zero
dependencies. The LLM layer is an optional, clearly-marked integration point.

> 日本語概要：勤怠CSVを読み込み、打刻漏れ・長時間勤務などの異常を検知して、
> 部門別・個人別に集計した週報（Markdown）を自動生成するツールです。
> デモデータはすべて架空のものです。LLM要約は任意機能で、APIキーがなくても
> ルールベースの要約で完全に動作します。

## Why this exists

In HR operations, the weekly attendance check is small but relentless:
export CSV → hunt for missing punches → aggregate by department → write the
summary → repeat. It eats hours, and the errors that slip through surface at
payroll time. This project automates the mechanical 90% and surfaces the
judgment calls — missing clock-ins, very long days, weekly-hours thresholds —
as a short, plain-language checklist for a human to confirm.

## What it does (MVP)

1. **Ingest** an attendance CSV (`employee_id, employee_name, department,
   date, clock_in, clock_out, status`).
2. **Validate** every row: missing clock-in/out, leave days with punches,
   clock-out before clock-in, days over 12h on site.
3. **Aggregate** working hours by employee and department (1h lunch break
   deducted), flag weekly totals over a configurable demo threshold.
4. **Report** a Markdown weekly report: summary, department table,
   employee table, and every flag explained in HR-readable language.

## Quick start

```bash
python src/generate_sample_data.py          # synthetic week, 12 fictional employees
python src/hr_ops_agent.py data/attendance_sample.csv
# -> prints the report and saves output/weekly_report.md
```

No installs needed: Python 3.10+ standard library only.
See [`examples/weekly_report_sample.md`](examples/weekly_report_sample.md)
for the exact report the demo data produces.

## Tests

```bash
python tests/test_agent.py   # smoke tests, no pytest required
```

CI (`.github/workflows/ci.yml`) runs the tests plus the full demo pipeline
on Python 3.10 and 3.12 for every push and pull request.

## Design decisions

- **Rules first, LLM second.** Numbers and flags come from deterministic
  code an auditor can re-run. The optional LLM layer (`HR_AGENT_LLM_API_KEY`)
  only rephrases aggregated results — it never sees raw personal rows and
  never decides what counts as an anomaly.
- **Plain-language flags.** "Missing clock-in time (clock-out exists)" beats
  an error code when the reader is an HR coordinator at payroll cutoff.
- **Synthetic data only.** The repo ships a seeded generator, not sample
  exports. Real employee data needs a privacy review before use, full stop.
- **Thresholds are illustrative.** Working-time limits differ by contract
  and jurisdiction; this tool flags for human review, it does not give
  legal advice.

## Roadmap

- [ ] Excel (.xlsx) input/output for teams that live in spreadsheets
- [ ] Monthly roll-up + month-over-month comparison
- [ ] Optional LLM summary in English/Japanese from aggregates only
- [ ] Slack/email delivery of the weekly checklist
- [ ] Config file for thresholds, break rules, and department mapping

## About the author

Tokyo-based data analyst (~3 years) with HR Operations experience in a
multinational company. Python / SQL / BI / Excel automation. Japanese N1,
working English. This project is the portfolio version of automations I
prototype for real HR workflows — with all data replaced by synthetic data.
