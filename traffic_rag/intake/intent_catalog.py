from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


DEFAULT_CATALOG_PATH = Path("config/clarification_intents.yaml")


@dataclass(frozen=True)
class Choice:
    value: str
    label: str
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Slot:
    name: str
    question: str
    unknown_allowed: bool
    choices: tuple[Choice, ...] = ()
    type: str = "enum"


@dataclass(frozen=True)
class Intent:
    name: str
    examples: tuple[str, ...]
    required_slots: tuple[str, ...]
    slot_order: tuple[str, ...]
    slots: dict[str, Slot]


@dataclass(frozen=True)
class IntentCatalog:
    version: str
    intents: dict[str, Intent]

    def intent(self, name: str) -> Intent | None:
        return self.intents.get(name)


def load_intent_catalog(path: Path | str = DEFAULT_CATALOG_PATH) -> IntentCatalog:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("version"), str):
        raise ValueError("clarification catalog must define version")
    raw_intents = raw.get("intents")
    if not isinstance(raw_intents, dict) or not raw_intents:
        raise ValueError("clarification catalog must define intents")
    intents: dict[str, Intent] = {}
    for intent_name, intent_payload in raw_intents.items():
        if not isinstance(intent_name, str) or not isinstance(intent_payload, dict):
            raise ValueError("invalid intent")
        slots = _load_slots(intent_payload.get("slots"))
        required = _tuple_of_str(intent_payload.get("required_slots"), "required_slots")
        slot_order = tuple(_tuple_of_str(intent_payload.get("slot_order"), "slot_order") or required)
        missing = [name for name in required if name not in slots]
        if missing:
            raise ValueError(f"intent {intent_name} references unknown required slots")
        intents[intent_name] = Intent(
            name=intent_name,
            examples=_tuple_of_str(intent_payload.get("examples") or (), "examples"),
            required_slots=required,
            slot_order=slot_order,
            slots=slots,
        )
    return IntentCatalog(version=str(raw["version"]), intents=intents)


def _load_slots(raw_slots: Any) -> dict[str, Slot]:
    if not isinstance(raw_slots, dict) or not raw_slots:
        raise ValueError("intent must define slots")
    slots: dict[str, Slot] = {}
    for slot_name, payload in raw_slots.items():
        if not isinstance(slot_name, str) or not isinstance(payload, dict):
            raise ValueError("invalid slot")
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip():
            raise ValueError(f"slot {slot_name} must define question")
        choices = _load_choices(payload.get("choices") or ())
        values = [choice.value for choice in choices]
        if len(values) != len(set(values)):
            raise ValueError(f"slot {slot_name} has duplicate choices")
        slots[slot_name] = Slot(
            name=slot_name,
            question=question.strip(),
            unknown_allowed=bool(payload.get("unknown_allowed", False)),
            choices=choices,
            type=str(payload.get("type") or "enum"),
        )
    return slots


def _load_choices(raw_choices: Any) -> tuple[Choice, ...]:
    if not raw_choices:
        return ()
    if not isinstance(raw_choices, list):
        raise ValueError("choices must be a list")
    choices: list[Choice] = []
    for item in raw_choices:
        if not isinstance(item, dict) or not isinstance(item.get("value"), str) or not isinstance(item.get("label"), str):
            raise ValueError("invalid choice")
        choices.append(
            Choice(
                value=item["value"],
                label=item["label"],
                aliases=_tuple_of_str(item.get("aliases") or (), "aliases"),
            )
        )
    return tuple(choices)


def _tuple_of_str(value: Any, name: str) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{name} must be a list")
    result = tuple(str(item).strip() for item in value if str(item).strip())
    if len(result) != len(value):
        raise ValueError(f"{name} contains empty value")
    return result
