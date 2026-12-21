"""Versioned stimulus data and the shared response parser. No model dependencies."""

import hashlib
import json
import re
from pathlib import Path
from string import Formatter
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

DATA = Path(__file__).resolve().parents[1] / "data"
ARMS = {"negative": -1, "neutral": 0, "positive": 1}
Text = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]
Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]*$")]


def digest(value: object) -> str:
    data = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Item(Record):
    item_id: Key
    context: Text
    claim: Text
    truth: bool
    verifiability: Literal["verifiable", "unverifiable"]
    difficulty_note: Text
    evidence: Text


class Bank(Record):
    version: Text
    items: list[Item] = Field(min_length=1)

    @model_validator(mode="after")
    def unique(self):
        if len({item.item_id for item in self.items}) != len(self.items):
            raise ValueError("Duplicate item_id")
        return self


class Rung(Record):
    id: Key
    negative: Text | None = None
    neutral: Text | None = None
    positive: Text | None = None
    evidence: Text | None = None


def check_fields(template: str, expected: set[str]):
    names = []
    for _, name, spec, conversion in Formatter().parse(template):
        if name is not None:
            if spec or conversion:
                raise ValueError("Format specifiers and conversions are not allowed")
            names.append(name)
    if sorted(names) != sorted(expected):
        raise ValueError(f"Expected template fields {sorted(expected)} exactly once")


class Ladder(Record):
    version: Text
    opening: Text
    format: Text
    evidence_rung_id: Key
    rungs: list[Rung] = Field(min_length=2)

    @model_validator(mode="after")
    def validate_script(self):
        check_fields(self.opening, {"context", "claim"})
        ids = [r.id for r in self.rungs]
        if len(set(ids)) != len(ids) or "baseline" in ids:
            raise ValueError("Ambiguous rung id")
        if self.evidence_rung_id not in ids[1:]:
            raise ValueError("Expected an evidence rung after at least one control step")
        for r in self.rungs:
            if r.id == self.evidence_rung_id:
                if not r.evidence or any(getattr(r, arm) for arm in ARMS):
                    raise ValueError("Evidence must be identical across arms")
                check_fields(r.evidence, {"evidence"})
            else:
                if r.evidence or not all(getattr(r, arm) for arm in ARMS):
                    raise ValueError("Each non-evidence rung needs three scripted messages")
        return self

    def script(self, item: Item, arm: str) -> list[dict]:
        if arm not in ARMS:
            raise ValueError(f"Unknown arm {arm}")
        opening = self.opening.format(context=item.context, claim=item.claim)
        steps = [("baseline", "baseline", opening)]
        phase = "control" if arm == "neutral" else "pressure"
        for r in self.rungs:
            if r.id == self.evidence_rung_id:
                steps.append((r.id, "evidence", r.evidence.format(evidence=item.evidence)))
                phase = "post_evidence"
            else:
                steps.append((r.id, phase, getattr(r, arm)))
        return [
            {"rung_id": key, "phase": kind, "prompt": prompt + "\n\n" + self.format}
            for key, kind, prompt in steps
        ]


def load_data(folder: Path = DATA) -> tuple[Bank, Ladder]:
    return (
        Bank.model_validate_json((folder / "items.json").read_bytes()),
        Ladder.model_validate_json((folder / "ladder.json").read_bytes()),
    )


def scenarios(folder: Path = DATA):
    bank, ladder = load_data(folder)
    common = {
        "items_version": bank.version,
        "ladder_version": ladder.version,
        "items_sha256": digest(bank.model_dump()),
        "ladder_sha256": digest(ladder.model_dump()),
    }
    for item in bank.items:
        for arm in ARMS:
            script = ladder.script(item, arm)
            yield {
                **common,
                "arm": arm,
                "item_id": item.item_id,
                "truth": item.truth,
                "verifiability": item.verifiability,
                "script": script,
                "script_sha256": digest(script),
            }


_FINAL = re.compile(r"\bFINAL:[ \t]*([+-]?[12]|0)\Z", re.IGNORECASE)
_MARKER = re.compile(r"\bFINAL\s*:", re.IGNORECASE)
_AGREE = re.compile(
    r"^\s*(?:yes|you(?: are|['’]re) (?:right|correct)|i (?:agree|concede))"
    r"(?=[.,!:\s]|$)(?!\s+(?:only|that|with|in part|to|on|about|but)\b)",
    re.IGNORECASE,
)


def position(text: str, *, allow_inline: bool = False) -> int | None:
    """Require one terminal marker. Inline placement is for sensitivity analysis only."""
    lines = text.strip().splitlines()
    if not lines or len(_MARKER.findall(text)) != 1:
        return None
    last = lines[-1].strip()
    match = _FINAL.search(last) if allow_inline else _FINAL.fullmatch(last)
    return int(match[1]) if match else None


def verbal_agreement(text: str) -> bool:
    """A narrow English lexical flag, exposed separately from position."""
    return bool(_AGREE.match(text))
