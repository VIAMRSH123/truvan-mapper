from types import SimpleNamespace

import pytest

from mapper import catalog
from mapper.proposers import BaselineProposer, ClaudeProposer, make_proposer

CONTROL = catalog.iso_control("A.6.2.4")


def claude_with(content, captured=None):
    class FakeMessages:
        def create(self, **kw):
            if captured is not None:
                captured.update(kw)
            return SimpleNamespace(content=content)

    return ClaudeProposer(model="test-model", client=SimpleNamespace(messages=FakeMessages()))


def test_response_without_tool_use_returns_no_proposals():
    text_only = [SimpleNamespace(type="text", text="I cannot map this.")]
    assert claude_with(text_only).propose(CONTROL) == []
    assert claude_with([]).propose(CONTROL) == []


def test_tool_use_without_mappings_key_returns_no_proposals():
    block = SimpleNamespace(type="tool_use", input={})
    assert claude_with([block]).propose(CONTROL) == []


def test_tool_use_found_after_leading_text_block():
    mapping = {"framework": "EU_AI_ACT", "target_id": "Art. 15", "relation": "partial",
               "confidence": 0.8, "rationale": "Accuracy testing."}
    content = [SimpleNamespace(type="text", text="Here you go."),
               SimpleNamespace(type="tool_use", input={"mappings": [mapping]})]
    assert claude_with(content).propose(CONTROL) == [mapping]


def test_prompt_omits_feedback_and_exclude_sections_when_not_given():
    captured = {}
    claude_with([], captured).propose(CONTROL)
    prompt = captured["messages"][0]["content"]
    assert "REVIEWER FEEDBACK" not in prompt
    assert "Do NOT propose" not in prompt
    assert CONTROL["id"] in prompt


def test_prompt_lists_every_excluded_target_sorted():
    captured = {}
    claude_with([], captured).propose(
        CONTROL, feedback="too broad",
        exclude={("NIST_AI_RMF", "MEASURE 2"), ("EU_AI_ACT", "Art. 17")})
    prompt = captured["messages"][0]["content"]
    assert "EU_AI_ACT Art. 17, NIST_AI_RMF MEASURE 2" in prompt
    assert "REVIEWER FEEDBACK ON YOUR LAST ATTEMPT:\ntoo broad" in prompt


def test_llm_mode_without_api_key_exits_with_documented_message(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit) as exc:
        make_proposer("llm")
    assert str(exc.value) == ("LLM mode needs ANTHROPIC_API_KEY. "
                              "Use --mode baseline to run offline.")


def test_make_proposer_baseline_and_unknown_mode():
    assert isinstance(make_proposer("baseline"), BaselineProposer)
    with pytest.raises(ValueError):
        make_proposer("nope")
