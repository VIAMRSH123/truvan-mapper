"""Report rendering: escaping, tamper banner, rejected entries, supersession."""
from mapper import catalog
from mapper.ledger import Ledger
from mapper.report import render

XSS = "<script>alert(1)</script>"


def _control(cid="A.7.4"):
    return next(c for c in catalog.iso_controls() if c["id"] == cid)


def _mapping(target="Art. 9", rationale="ok"):
    return {"framework": "EU_AI_ACT", "target_id": target, "relation": "supports",
            "confidence": 0.8, "rationale": rationale}


def _attempt(action="approve", notes="", proposals=(), dropped=()):
    return {"attempt": 1, "proposer": "fake", "proposals": list(proposals),
            "decision": {"action": action, "notes": notes}, "dropped": list(dropped)}


def _record(ledger, *, cid="A.7.4", status="approved", mappings=(), notes="",
            reviewer="QA", history=None):
    return ledger.record(control=_control(cid), status=status, mappings=list(mappings),
                         reviewer=reviewer, notes=notes, proposer="fake",
                         history=history or [_attempt()])


def _html(tmp_path, ledger):
    return render(ledger, tmp_path / "r.html").read_text(encoding="utf-8")


def test_untrusted_text_is_html_escaped(tmp_path):
    ledger = Ledger(tmp_path / "l.jsonl")
    _record(ledger, mappings=[_mapping(rationale=XSS)], notes=XSS, reviewer=XSS,
            history=[_attempt(notes=XSS, dropped=[{"framework": XSS, "target_id": XSS,
                                                   "reason": XSS}])])
    html = _html(tmp_path, ledger)
    assert XSS not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_intact_ledger_is_reported_intact(tmp_path):
    ledger = Ledger(tmp_path / "l.jsonl")
    _record(ledger, mappings=[_mapping()])
    html = _html(tmp_path, ledger)
    assert "<b>Intact</b>" in html and "BROKEN" not in html


def test_tampered_ledger_renders_broken(tmp_path):
    ledger = Ledger(tmp_path / "l.jsonl")
    _record(ledger, mappings=[_mapping()])
    ledger.path.write_text(ledger.path.read_text().replace('"QA"', '"someone else"'))
    html = _html(tmp_path, ledger)
    assert "<b>BROKEN</b>" in html
    assert "was modified" in html


def test_rejected_entry_renders_no_mapping_accepted(tmp_path):
    ledger = Ledger(tmp_path / "l.jsonl")
    _record(ledger, status="rejected", mappings=[], notes="not relevant",
            history=[_attempt(action="reject", notes="not relevant")])
    html = _html(tmp_path, ledger)
    assert "No mapping accepted." in html
    assert "st rejected" in html
    assert "<b>Reviewer note:</b> not relevant" in html


def test_later_review_supersedes_earlier_one(tmp_path):
    ledger = Ledger(tmp_path / "l.jsonl")
    _record(ledger, status="rejected", mappings=[], reviewer="first",
            history=[_attempt(action="reject", notes="no")])
    _record(ledger, status="approved", mappings=[_mapping()], reviewer="second")
    html = _html(tmp_path, ledger)
    assert "Reviewed by second" in html and "Reviewed by first" not in html
    assert "No mapping accepted." not in html
    assert "<b>1</b><span>controls reviewed</span>" in html
