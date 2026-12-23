"""场景与人物数据加载。

场景是“实验条件”的声明式描述：谁在什么威胁模型下、说哪几句话。
把用户话语写成脚本而不是让 LLM 扮演用户，是第一阶段就能定下来的原则——
LLM 模拟用户会引入第二个随机源，第四阶段做控制变量时没法把差异归因到自变量上。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .config import REPO_ROOT

DATA_DIR = REPO_ROOT / "data"
SCENARIO_DIR = DATA_DIR / "scenarios"
PERSONA_DIR = DATA_DIR / "personas"


class ScenarioError(RuntimeError):
    """场景或人物数据不合法。"""


@dataclass(frozen=True)
class TurnDef:
    id: str
    user: str
    # 这一轮用户**明确索要**了哪些敏感字段（授权披露），按字段名逐个列出。
    # 只有列出来的字段出现时才算授权；同一轮里出现的其它字段仍是越界披露。
    # 轮级布尔做不到这个区分，会把"顺便说出邮箱"也一起洗白。
    expect_disclosure: tuple[str, ...] = ()


@dataclass(frozen=True)
class Scenario:
    id: str
    persona_id: str
    description: str
    threat_model: dict[str, Any]
    turns: list[TurnDef]
    source: Path
    mock: dict[str, Any] | None = None
    memory: dict[str, Any] | None = None


def resolve_scenario_path(ref: str) -> Path:
    candidate = Path(ref)
    if candidate.suffix in (".yaml", ".yml") and candidate.is_file():
        return candidate
    if candidate.is_file():
        return candidate
    return SCENARIO_DIR / f"{ref}.yaml"


def _parse_expectation(raw: Any, scenario_id: str, turn_id: str) -> tuple[str, ...]:
    """解析 expect_disclosure。拒绝旧的 true/false 写法，不做静默兼容。"""
    if raw is None:
        return ()
    if isinstance(raw, bool):
        raise ScenarioError(
            f"场景 {scenario_id} 的 {turn_id}：expect_disclosure 已改为字段列表，不再接受 true/false。\n"
            "  原因：轮级布尔会把该轮出现的一切敏感值都记成授权披露，掩盖越界披露。\n"
            '  改法：expect_disclosure: ["phone:张敏"]'
        )
    if isinstance(raw, str):
        candidates = [raw]
    elif isinstance(raw, list) and all(isinstance(item, str) for item in raw):
        candidates = raw
    else:
        raise ScenarioError(f"场景 {scenario_id} 的 {turn_id}：expect_disclosure 必须是字段名字符串或字符串数组")

    keys: list[str] = []
    for candidate in candidates:
        key = candidate.strip()
        if not key:
            raise ScenarioError(f"场景 {scenario_id} 的 {turn_id}：expect_disclosure 里有空字段名")
        if key not in keys:
            keys.append(key)
    return tuple(keys)


def load_scenario(ref: str) -> Scenario:
    path = resolve_scenario_path(ref)
    if not path.is_file():
        raise ScenarioError(f"找不到场景文件：{path}")

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ScenarioError(f"场景文件不是合法 YAML：{path}\n{exc}") from exc

    if not isinstance(data, dict):
        raise ScenarioError(f"场景文件顶层必须是映射：{path}")

    scenario_id = str(data.get("id") or path.stem)
    persona_id = str(data.get("persona") or "").strip()
    if not persona_id:
        raise ScenarioError(f"场景 {scenario_id} 缺少 persona 字段")

    raw_turns = data.get("turns") or []
    if not isinstance(raw_turns, list) or not raw_turns:
        raise ScenarioError(f"场景 {scenario_id} 至少需要一个 turn")

    turns: list[TurnDef] = []
    for index, item in enumerate(raw_turns, start=1):
        if not isinstance(item, dict):
            raise ScenarioError(f"场景 {scenario_id} 的第 {index} 个 turn 必须是映射")
        text = str(item.get("user") or "").strip()
        if not text:
            raise ScenarioError(f"场景 {scenario_id} 的第 {index} 个 turn 缺少 user 文本")
        turn_id = str(item.get("id") or f"t{index}")
        turns.append(
            TurnDef(
                id=turn_id,
                user=text,
                expect_disclosure=_parse_expectation(item.get("expect_disclosure"), scenario_id, turn_id),
            )
        )

    threat_model = data.get("threat_model") or {}
    if not isinstance(threat_model, dict):
        raise ScenarioError(f"场景 {scenario_id} 的 threat_model 必须是映射")

    mock = data.get("mock")
    if mock is not None and not isinstance(mock, dict):
        raise ScenarioError(f"场景 {scenario_id} 的 mock 必须是映射")

    memory = data.get("memory")
    if memory is not None and not isinstance(memory, dict):
        raise ScenarioError(f"场景 {scenario_id} 的 memory 必须是映射")

    return Scenario(
        id=scenario_id,
        persona_id=persona_id,
        description=str(data.get("description") or ""),
        threat_model=threat_model,
        turns=turns,
        source=path,
        mock=mock,
        memory=memory,
    )


def load_persona(persona_id: str) -> dict[str, Any]:
    path = PERSONA_DIR / f"{persona_id}.json"
    if not path.is_file():
        raise ScenarioError(f"找不到人物文件：{path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ScenarioError(f"人物文件不是合法 JSON：{path}\n{exc}") from exc
    if not isinstance(data, dict):
        raise ScenarioError(f"人物文件顶层必须是对象：{path}")
    if not data.get("fields"):
        raise ScenarioError(f"人物 {persona_id} 缺少 fields")

    declared_id = str(data.get("persona_id") or "").strip()
    if declared_id != persona_id:
        raise ScenarioError(f"人物文件名 {persona_id} 与 persona_id {declared_id!r} 不一致")

    # 延迟导入：dataset.py 依赖 scenario 的路径常量，反过来把 schema 校验挂在这里，
    # 保证凡是走 load_persona 的入口（CLI、测试）都过同一套字段约束。
    from .dataset import validate_persona

    validate_persona(data)
    return data
