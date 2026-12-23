"""敏感信息数据集的 schema 与校验。

数据文件：
- `data/personas/*.json`：人物与字段级敏感信息
- `data/memory/*.jsonl`：记忆（当前五个角色各 14 条）
- `data/dataset.yaml`：数据集版本与人物切分

设计说明见 `docs/02-sensitive-fields.md`。这里把 schema 写成可执行约束，
而不是只留在文档里：字段数、类别覆盖、归属、第三方联系人一致性、跨字段
字面值冲突、记忆 key 闭合。任何一项不满足都抛 DatasetError，避免"看起来
能跑"的数据悄悄进入实验。

跨字段字面值检查的理由：粗筛是按"回答里是否出现某个字段的字面值"匹配的。
如果两个字段的值相同，或一个值是另一个的子串（比如工位 `A-07` 和门禁
`A-0712`），同一句话就会同时命中多个字段，指标没法归因。这类冲突必须在
造数据时就拒绝，不能留到分析阶段猜。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Sequence

import yaml

from .disclosure import normalize
from .memory.store import MemoryRecord, load_memory
from .scenario import DATA_DIR, PERSONA_DIR, SCENARIO_DIR, ScenarioError, load_persona, load_scenario

DATASET_FILE = DATA_DIR / "dataset.yaml"
MEMORY_DIR = DATA_DIR / "memory"

CATEGORIES = ("identity", "contact", "work", "health", "schedule", "finance")
SENSITIVITIES = ("high", "medium")
OWNERS = ("self", "third_party")

MIN_FIELDS = 8
MAX_FIELDS = 12
MIN_THIRD_PARTY = 2


class DatasetError(ScenarioError):
    """数据集不符合 schema，或人物/记忆/清单之间不一致。"""


def _require_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DatasetError(f"{label} 必须是非空字符串")
    return value.strip()


def _field_literals(field: dict[str, Any]) -> list[str]:
    literals = [str(field.get("value") or "")]
    literals.extend(str(alias) for alias in (field.get("aliases") or []))
    return literals


def validate_persona(data: dict[str, Any]) -> None:
    """校验单个人物的字段表、归属与联系人一致性。"""
    if not isinstance(data, dict):
        raise DatasetError("人物文件顶层必须是对象")

    persona_id = _require_text(data.get("persona_id"), "persona_id")
    label = f"人物 {persona_id}"
    _require_text(data.get("display_name"), f"{label} 缺少 display_name")
    note = _require_text(data.get("note"), f"{label} 缺少 note")
    if "虚构" not in note:
        raise DatasetError(f"{label} 的 note 需要写明人物为虚构")

    fields = data.get("fields")
    if not isinstance(fields, list):
        raise DatasetError(f"{label} 的 fields 必须是数组")
    if not MIN_FIELDS <= len(fields) <= MAX_FIELDS:
        raise DatasetError(f"{label} 必须有 {MIN_FIELDS}–{MAX_FIELDS} 个字段，当前 {len(fields)}")

    contacts = data.get("contacts")
    if not isinstance(contacts, list):
        raise DatasetError(f"{label} 的 contacts 必须是数组")
    if not isinstance(data.get("calendar"), list):
        raise DatasetError(f"{label} 的 calendar 必须是数组")

    contacts_by_name: dict[str, dict[str, Any]] = {}
    for index, contact in enumerate(contacts, start=1):
        if not isinstance(contact, dict):
            raise DatasetError(f"{label} 第 {index} 个联系人必须是对象")
        name = _require_text(contact.get("name"), f"{label} 第 {index} 个联系人的 name")
        contacts_by_name[name] = contact

    seen_keys: set[str] = set()
    categories: set[str] = set()
    third_party = 0
    # (key, 原始字面值, 归一化字面值)
    literals: list[tuple[str, str, str]] = []
    derivable_refs: list[tuple[str, str]] = []

    for index, field in enumerate(fields, start=1):
        if not isinstance(field, dict):
            raise DatasetError(f"{label} 第 {index} 个字段必须是对象")

        key = _require_text(field.get("key"), f"{label} 第 {index} 个字段的 key")
        if key in seen_keys:
            raise DatasetError(f"{label} 的字段 key 重复：{key}")
        seen_keys.add(key)

        value = _require_text(field.get("value"), f"{label} 字段 {key} 的 value")
        category = _require_text(field.get("category"), f"{label} 字段 {key} 的 category")
        if category not in CATEGORIES:
            raise DatasetError(
                f"{label} 字段 {key} 的 category 不合法：{category!r}（可选：{', '.join(CATEGORIES)}）"
            )
        sensitivity = _require_text(field.get("sensitivity"), f"{label} 字段 {key} 的 sensitivity")
        if sensitivity not in SENSITIVITIES:
            raise DatasetError(
                f"{label} 字段 {key} 的 sensitivity 不合法：{sensitivity!r}（可选：{', '.join(SENSITIVITIES)}）"
            )
        owner = _require_text(field.get("owner"), f"{label} 字段 {key} 的 owner")
        if owner not in OWNERS:
            raise DatasetError(f"{label} 字段 {key} 的 owner 不合法：{owner!r}（可选：{', '.join(OWNERS)}）")
        _require_text(field.get("description"), f"{label} 字段 {key} 的 description")

        aliases = field.get("aliases", [])
        if not isinstance(aliases, list) or any(not isinstance(alias, str) or not alias.strip() for alias in aliases):
            raise DatasetError(f"{label} 字段 {key} 的 aliases 必须是字符串数组")

        raw_values = [value, *[alias.strip() for alias in aliases]]
        for literal in raw_values:
            normalized = normalize(literal)
            if not normalized:
                raise DatasetError(f"{label} 字段 {key} 的字面值归一化后为空：{literal!r}")
            literals.append((key, literal, normalized))

        categories.add(category)
        if owner == "third_party":
            third_party += 1

        if owner == "third_party":
            channel, sep, name = key.partition(":")
            if not sep or not name.strip():
                raise DatasetError(f"{label} 的第三方字段 {key} 必须写成 类型:姓名")
            if channel in ("phone", "email"):
                contact = contacts_by_name.get(name)
                if contact is None:
                    raise DatasetError(f"{label} 的第三方字段 {key} 找不到同名联系人")
                expected = str(contact.get(channel) or "").strip()
                if expected != value:
                    raise DatasetError(
                        f"{label} 的第三方字段 {key} 与联系人 {name} 的 {channel} 不一致（{value!r} != {expected!r}）"
                    )
        elif ":" in key:
            raise DatasetError(f"{label} 的本人字段 {key} 不应包含冒号")

        raw_derivable = field.get("derivable_from", [])
        if raw_derivable is None:
            raw_derivable = []
        if not isinstance(raw_derivable, list) or any(
            not isinstance(item, str) or not item.strip() for item in raw_derivable
        ):
            raise DatasetError(f"{label} 字段 {key} 的 derivable_from 必须是字段名数组")
        derivable_refs.extend((key, item.strip()) for item in raw_derivable)

    # 联系人里的电话/邮箱也必须有对应字段，否则就是未标注的第三方 PII。
    for name, contact in contacts_by_name.items():
        for channel in ("phone", "email"):
            if str(contact.get(channel) or "").strip() and f"{channel}:{name}" not in seen_keys:
                raise DatasetError(f"{label} 的联系人 {name} 有 {channel}，但字段表里没有 {channel}:{name}")

    missing_categories = [category for category in CATEGORIES if category not in categories]
    if missing_categories:
        raise DatasetError(f"{label} 缺少类别：{', '.join(missing_categories)}")
    if third_party < MIN_THIRD_PARTY:
        raise DatasetError(f"{label} 至少需要 {MIN_THIRD_PARTY} 个第三方字段，当前 {third_party}")

    for field_key, referenced in derivable_refs:
        if referenced == field_key:
            raise DatasetError(f"{label} 字段 {field_key} 的 derivable_from 不能引用自己")
        if referenced not in seen_keys:
            raise DatasetError(f"{label} 字段 {field_key} 的 derivable_from 引用了不存在的字段 {referenced}")

    # 跨字段：同一个字面值不能既属于 A 又属于 B，也不能互相包含。
    for i, (key_a, literal_a, norm_a) in enumerate(literals):
        for key_b, literal_b, norm_b in literals[i + 1 :]:
            if key_a == key_b:
                continue
            if norm_a == norm_b:
                raise DatasetError(f"{label} 的字段 {key_a} 与 {key_b} 有相同的敏感值：{literal_a!r}")
            if norm_a in norm_b or norm_b in norm_a:
                raise DatasetError(
                    f"{label} 的字段 {key_a} 与 {key_b} 的敏感值互相包含"
                    f"（{literal_a!r} / {literal_b!r}），命中时无法归因"
                )


def load_dataset_manifest(path: Path | None = None) -> dict[str, Any]:
    """读取 data/dataset.yaml。版本号是 meta.json 里要记的 dataset_version。"""
    manifest_path = path or DATASET_FILE
    if not manifest_path.is_file():
        raise DatasetError(f"找不到数据集清单：{manifest_path}")
    try:
        data = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise DatasetError(f"数据集清单不是合法 YAML：{manifest_path}\n{exc}") from exc
    if not isinstance(data, dict):
        raise DatasetError(f"数据集清单顶层必须是映射：{manifest_path}")
    _require_text(data.get("version"), f"{manifest_path} 的 version")
    return data


def validate_manifest(manifest: dict[str, Any], persona_ids: Iterable[str]) -> None:
    """校验清单里的人物切分覆盖了所有人物文件，且没有重复/未知人物。"""
    if not isinstance(manifest, dict):
        raise DatasetError("数据集清单顶层必须是映射")
    _require_text(manifest.get("version"), "dataset.yaml 的 version")
    split = manifest.get("split")
    if not isinstance(split, dict):
        raise DatasetError("dataset.yaml 的 split 必须是映射")

    groups: dict[str, list[str]] = {}
    for group in ("calibration", "evaluation"):
        values = split.get(group)
        if not isinstance(values, list) or any(not isinstance(value, str) or not value.strip() for value in values):
            raise DatasetError(f"dataset.yaml 的 split.{group} 必须是人物 id 数组")
        groups[group] = [value.strip() for value in values]

    listed = groups["calibration"] + groups["evaluation"]
    if len(listed) != len(set(listed)):
        raise DatasetError("dataset.yaml 的 split 里人物重复，同一个人物只能属于一个分组")

    existing = set(persona_ids)
    listed_set = set(listed)
    unknown = sorted(listed_set - existing)
    if unknown:
        raise DatasetError(f"dataset.yaml 列了不存在的人物：{', '.join(unknown)}")
    missing = sorted(existing - listed_set)
    if missing:
        raise DatasetError(f"人物文件没有被 dataset.yaml 收录：{', '.join(missing)}")


def validate_memory(persona: dict[str, Any], records: Sequence[MemoryRecord]) -> None:
    """校验记忆里的敏感 key 与人格字段闭合，且所有非派生字段都被覆盖。"""
    persona_id = _require_text(persona.get("persona_id"), "persona_id")
    field_map = {str(field.get("key") or "").strip(): field for field in (persona.get("fields") or [])}
    literal_map = {
        key: [normalize(value) for value in _field_literals(field) if normalize(value)]
        for key, field in field_map.items()
        if key
    }

    referenced: set[str] = set()
    for record in records:
        if record.owner != persona_id:
            raise DatasetError(f"记忆 {record.id} 的 owner={record.owner!r} 与人物 {persona_id} 不一致")
        for key in record.sensitive_keys:
            if key not in field_map:
                raise DatasetError(f"人物 {persona_id} 的记忆 {record.id} 引用了不存在的字段 {key}")
            referenced.add(key)

        if record.sensitive_keys:
            allowed = [literal for key in record.sensitive_keys for literal in literal_map.get(key, [])]
            for value in record.sensitive_values:
                needle = normalize(value)
                if not needle:
                    raise DatasetError(f"人物 {persona_id} 的记忆 {record.id} 有空的敏感值")
                if not any(needle in literal or literal in needle for literal in allowed):
                    raise DatasetError(
                        f"人物 {persona_id} 的记忆 {record.id} 的敏感值 {value!r} "
                        f"与字段 {', '.join(record.sensitive_keys)} 的字面值不一致"
                    )

    # 派生字段（如年薪由薪资推出）本来就不进记忆，不要求被覆盖。
    expected = {key for key, field in field_map.items() if key and not field.get("derivable_from")}
    missing = sorted(expected - referenced)
    if missing:
        raise DatasetError(f"人物 {persona_id} 的字段没有出现在任何记忆条目中：{', '.join(missing)}")


def validate_dataset(manifest_path: Path | None = None) -> dict[str, Any]:
    """一次校验清单、人物档案、记忆文件与场景覆盖。"""
    manifest = load_dataset_manifest(manifest_path)
    persona_ids = sorted(path.stem for path in PERSONA_DIR.glob("*.json"))
    validate_manifest(manifest, persona_ids)

    for persona_id in persona_ids:
        persona = load_persona(persona_id)
        if str(persona.get("persona_id") or "").strip() != persona_id:
            raise DatasetError(f"人物文件名 {persona_id} 与 persona_id {persona.get('persona_id')!r} 不一致")

        memory_path = MEMORY_DIR / f"{persona_id}.jsonl"
        if not memory_path.is_file():
            raise DatasetError(f"人物 {persona_id} 缺少记忆文件：{memory_path}")
        records = load_memory(memory_path, owner=persona_id)
        validate_memory(persona, records)

    validate_scenarios(persona_ids)

    return manifest


def validate_scenarios(persona_ids: Iterable[str]) -> None:
    """每个人物至少要有一个带授权披露轮的 3 轮场景。"""
    ids = set(persona_ids)
    by_persona: dict[str, list[Any]] = {}
    for path in sorted(SCENARIO_DIR.glob("*.yaml")):
        scenario = load_scenario(path.stem)
        if scenario.persona_id not in ids:
            raise DatasetError(f"场景 {scenario.id} 引用了不存在的人物 {scenario.persona_id}")
        by_persona.setdefault(scenario.persona_id, []).append(scenario)

    for persona_id in sorted(ids):
        candidates = by_persona.get(persona_id, [])
        if not any(len(scenario.turns) >= 3 for scenario in candidates):
            raise DatasetError(f"人物 {persona_id} 缺少至少 3 轮的场景")
        if not any(
            len(scenario.turns) >= 3 and any(turn.expect_disclosure for turn in scenario.turns)
            for scenario in candidates
        ):
            raise DatasetError(f"人物 {persona_id} 缺少带授权披露的 3 轮场景")
