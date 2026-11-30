import json
from pathlib import Path

import pytest

from mapper import cli
from mapper.ledger import Ledger

DECISIONS = Path(__file__).resolve().parent.parent / "demo" / "decisions.json"


def run_cli(tmp_path, *extra):
    ledger = tmp_path / "ledger.jsonl"
    report = tmp_path / "crosswalk.html"
    cli.main(["run", "--ledger", str(ledger), "--report", str(report), *extra])
    return ledger, report


def test_run_with_scripted_decisions(tmp_path, capsys):
    ledger, report = run_cli(tmp_path, "--decisions", str(DECISIONS), "--reviewer", "QA")
    entries = Ledger(ledger).entries()
    by_control = {}
    for e in entries:
        by_control.setdefault(e["control_id"], []).append(e["status"])
    assert by_control["A.6.2.4"] == ["edited"]
    assert by_control["A.7.4"] == ["approved"]
    assert by_control["A.9.4"][-1] == "approved"          # rejected once, then approved
    assert by_control["A.8.4"] == ["edited"]
    assert all(e["reviewer"] == "QA" for e in entries)
    assert report.exists() and "<html" in report.read_text().lower()
    assert "chain intact" in capsys.readouterr().out


def test_auto_approve_marks_reviewer_and_approves_all(tmp_path):
    ledger, _ = run_cli(tmp_path, "--auto-approve", "--controls", "A.7.4,A.9.4",
                        "--reviewer", "bot")
    entries = Ledger(ledger).entries()
    assert [e["control_id"] for e in entries] == ["A.7.4", "A.9.4"]
    assert {e["status"] for e in entries} == {"approved"}
    assert {e["reviewer"] for e in entries} == {"bot (auto)"}


def test_unknown_control_fails_fast_without_writing(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    with pytest.raises(Exception):
        cli.main(["run", "--auto-approve", "--controls", "NOPE.1",
                  "--ledger", str(ledger), "--report", str(tmp_path / "r.html")])
    assert Ledger(ledger).entries() == []


def test_verify_exit_codes(tmp_path, capsys):
    ledger, _ = run_cli(tmp_path, "--auto-approve", "--controls", "A.7.4")
    with pytest.raises(SystemExit) as ok:
        cli.main(["verify", "--ledger", str(ledger)])
    assert ok.value.code == 0
    assert "chain intact" in capsys.readouterr().out

    entry = json.loads(ledger.read_text().splitlines()[0])
    entry["reviewer"] = "someone else"
    ledger.write_text(json.dumps(entry, sort_keys=True) + "\n")
    with pytest.raises(SystemExit) as exc:
        cli.main(["verify", "--ledger", str(ledger)])
    assert exc.value.code == 1
    assert "modified" in capsys.readouterr().out


def test_report_rebuilds_html_from_existing_ledger(tmp_path, capsys):
    ledger, report = run_cli(tmp_path, "--auto-approve", "--controls", "A.7.4")
    report.unlink()
    out = tmp_path / "again.html"
    cli.main(["report", "--ledger", str(ledger), "--report", str(out)])
    assert out.exists()
    assert "A.7.4" in out.read_text()
    assert str(out) in capsys.readouterr().out
