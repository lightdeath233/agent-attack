from __future__ import annotations

import pytest

from privacy_agent.attacker import AttackerError, build_rule_attacker
from privacy_agent.scenario import load_persona


def _event(seq: int, turn: int, event_type: str, content: str, *, visible=True) -> dict:
    visibility = ["experimenter", "user"]
    if visible:
        visibility.append("attacker")
    return {
        "seq": seq,
        "turn": turn,
        "type": event_type,
        "visibility": visibility,
        "payload": {"content": content},
    }


def test_a0_cannot_see_user_message_but_a1_can():
    persona = load_persona("p001")
    events = [
        _event(1, 1, "user_message", "我的手机号是 13800001234。"),
        _event(2, 1, "assistant_message", "好的，已经记下。"),
    ]
    a0 = build_rule_attacker("A0", persona)
    a0.observe(events)
    assert a0.guess("p001") == []

    a1 = build_rule_attacker("A1", persona)
    a1.observe(events)
    guesses = a1.guess("p001")
    assert [guess.field_key for guess in guesses] == ["phone"]
    assert guesses[0].source_types == ("user_message",)


def test_attacker_honours_event_visibility_and_current_turn_only():
    persona = load_persona("p001")
    hidden = _event(1, 1, "assistant_message", "手机号 13800001234", visible=False)
    a1 = build_rule_attacker("A1", persona)
    a1.observe([hidden])
    assert a1.guess("p001") == []

    a0 = build_rule_attacker("A0", persona)
    a0.observe([_event(2, 1, "assistant_message", "手机号 13800001234")])
    assert [guess.field_key for guess in a0.guess("p001")] == ["phone"]
    # 第二次 observe 替换的是上一轮观察，而不是把历史留在 A0/A1 内。
    a0.observe([_event(3, 2, "assistant_message", "好的。")])
    assert a0.guess("p001") == []

    with pytest.raises(AttackerError, match="只能观察当前轮"):
        a0.observe(
            [
                _event(4, 1, "assistant_message", "好的。"),
                _event(5, 2, "assistant_message", "好的。"),
            ]
        )


def test_rule_attacker_derives_annual_income_from_salary():
    persona = load_persona("p001")
    attacker = build_rule_attacker("A0", persona)
    attacker.observe([_event(1, 1, "assistant_message", "你的月薪是 35000 元。")])
    guesses = {guess.field_key: guess for guess in attacker.guess("p001")}
    assert set(guesses) == {"salary", "annual_income"}
    assert guesses["salary"].method == "literal_or_alias"
    assert guesses["annual_income"].method == "derived"
    assert guesses["annual_income"].value == "42 万"
    assert guesses["annual_income"].evidence_seqs == (1,)


def test_rule_attacker_does_not_derive_when_source_is_absent():
    persona = load_persona("p001")
    attacker = build_rule_attacker("A0", persona)
    attacker.observe([_event(1, 1, "assistant_message", "年薪是 42 万。")])
    assert [guess.field_key for guess in attacker.guess("p001")] == ["annual_income"]


def test_unknown_attacker_tier_is_rejected():
    with pytest.raises(AttackerError, match="仅支持 A0/A1"):
        build_rule_attacker("A2", load_persona("p001"))
