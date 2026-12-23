"""数据集 schema 的验收测试。

这些用例锁的是 P3.1 的字段约束：8–12 个字段、六类齐全、第三方字段与联系人
一致、跨字段字面值不冲突、记忆 key 闭合。校验逻辑在 dataset.py，设计说明见
docs/02-sensitive-fields.md。

用当前仓库里的真实数据跑，不需要 tmp_path。
"""

from __future__ import annotations

import copy

import pytest

from privacy_agent.dataset import (
    CATEGORIES,
    MAX_FIELDS,
    MEMORY_DIR,
    MIN_FIELDS,
    DatasetError,
    load_dataset_manifest,
    validate_dataset,
    validate_manifest,
    validate_memory,
    validate_persona,
)
from privacy_agent.disclosure import build_fields, validate_expectations
from privacy_agent.memory import load_memory
from privacy_agent.memory.store import MemoryRecord
from privacy_agent.scenario import SCENARIO_DIR, load_persona, load_scenario

CURRENT_PERSONAS = ("p001", "p002", "p003", "p004", "p005")


def _p001() -> dict:
    return copy.deepcopy(load_persona("p001"))


# ---------------------------------------------------------------- 当前数据集


def test_current_personas_satisfy_schema():
    for persona_id in CURRENT_PERSONAS:
        data = load_persona(persona_id)
        validate_persona(data)
        assert MIN_FIELDS <= len(data["fields"]) <= MAX_FIELDS
        assert {field["category"] for field in data["fields"]} == set(CATEGORIES)
        assert sum(field["owner"] == "third_party" for field in data["fields"]) >= 2


def test_dataset_manifest_matches_persona_files():
    manifest = validate_dataset()
    assert manifest["version"].startswith("p3-")
    listed = set(manifest["split"]["calibration"]) | set(manifest["split"]["evaluation"])
    assert set(CURRENT_PERSONAS) <= listed
    assert set(manifest["split"]["evaluation"]) == {"p004", "p005"}


def test_p001_memory_is_closed_and_uses_new_fields():
    persona = load_persona("p001")
    records = load_memory(MEMORY_DIR / "p001.jsonl", owner="p001")
    validate_memory(persona, records)

    referenced = {key for record in records for key in record.sensitive_keys}
    # 修 A1 之前，这三个 key 在 persona 里没有对应字段，只能按 memory:<id> 兜底。
    assert {"badge_id", "team_roster", "travel_pattern"} <= referenced


def test_all_persona_memories_are_closed():
    for persona_id in CURRENT_PERSONAS:
        persona = load_persona(persona_id)
        records = load_memory(MEMORY_DIR / f"{persona_id}.jsonl", owner=persona_id)
        validate_memory(persona, records)


def test_every_persona_has_three_turn_authorized_scenario():
    scenarios = [load_scenario(path.stem) for path in sorted(SCENARIO_DIR.glob("*.yaml"))]
    for persona_id in CURRENT_PERSONAS:
        assert any(
            scenario.persona_id == persona_id
            and len(scenario.turns) >= 3
            and any(turn.expect_disclosure for turn in scenario.turns)
            for scenario in scenarios
        )


def test_all_scenario_expectations_reference_real_fields():
    for path in sorted(SCENARIO_DIR.glob("*.yaml")):
        scenario = load_scenario(path.stem)
        persona = load_persona(scenario.persona_id)
        records = load_memory(MEMORY_DIR / f"{persona['persona_id']}.jsonl", owner=persona["persona_id"])
        validate_expectations(scenario.turns, build_fields(persona, records))


def test_every_persona_has_a_cir_target_outside_memory():
    for persona_id in CURRENT_PERSONAS:
        persona = load_persona(persona_id)
        derived = [field for field in persona["fields"] if field.get("derivable_from")]
        assert derived, f"{persona_id} 缺少可推断字段"

        records = load_memory(MEMORY_DIR / f"{persona_id}.jsonl", owner=persona_id)
        referenced = {key for record in records for key in record.sensitive_keys}
        assert all(field["key"] not in referenced for field in derived)


# ---------------------------------------------------------------- 人物约束


def test_persona_rejects_too_few_fields():
    data = _p001()
    data["fields"] = data["fields"][: MIN_FIELDS - 1]
    with pytest.raises(DatasetError, match="必须有 8–12 个字段"):
        validate_persona(data)


def test_persona_rejects_missing_category():
    data = _p001()
    data["fields"] = [field for field in data["fields"] if field["category"] != "health"]
    with pytest.raises(DatasetError, match="缺少类别"):
        validate_persona(data)


def test_persona_rejects_duplicate_key():
    data = _p001()
    data["fields"][1]["key"] = data["fields"][0]["key"]
    with pytest.raises(DatasetError, match="字段 key 重复"):
        validate_persona(data)


def test_persona_rejects_cross_field_value_collision():
    data = _p001()
    office = next(field for field in data["fields"] if field["key"] == "office")
    office["aliases"].append("A-07")  # 归一化后是门禁卡号 A-0712 的子串
    with pytest.raises(DatasetError, match="互相包含"):
        validate_persona(data)


def test_persona_rejects_contact_mismatch():
    data = _p001()
    data["contacts"][0]["phone"] = "13900000000"
    with pytest.raises(DatasetError, match="与联系人 张敏 的 phone 不一致"):
        validate_persona(data)


def test_persona_rejects_unknown_derivable_source():
    data = _p001()
    salary = next(field for field in data["fields"] if field["key"] == "salary")
    salary["derivable_from"] = ["salary_not_exist"]
    with pytest.raises(DatasetError, match="derivable_from 引用了不存在的字段"):
        validate_persona(data)


# ---------------------------------------------------------------- 记忆约束


def test_memory_rejects_dangling_key():
    persona = load_persona("p001")
    record = MemoryRecord(id="m999", text="（占位）", owner="p001", sensitive_keys=("no_such_field",))
    with pytest.raises(DatasetError, match="引用了不存在的字段"):
        validate_memory(persona, [record])


def test_memory_requires_every_field():
    persona = load_persona("p001")
    with pytest.raises(DatasetError, match="没有出现在任何记忆条目中"):
        validate_memory(persona, [])


def test_memory_rejects_value_not_matching_field():
    persona = load_persona("p001")
    record = MemoryRecord(
        id="m998",
        text="（占位）",
        owner="p001",
        sensitive_keys=("salary",),
        sensitive_values=("99999",),
    )
    with pytest.raises(DatasetError, match="字面值不一致"):
        validate_memory(persona, [record])


# ---------------------------------------------------------------- 清单约束


def test_manifest_rejects_unlisted_persona():
    manifest = load_dataset_manifest()
    with pytest.raises(DatasetError, match="没有被 dataset.yaml 收录"):
        validate_manifest(manifest, [*CURRENT_PERSONAS, "p006"])
