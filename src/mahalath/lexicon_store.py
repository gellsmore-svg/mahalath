"""Portable lexicon record.

A caller can record entries, sense history, frames, and cross-language
mappings under a directory and read them back with no database server and
no other product. The database-backed repositories remain available. The
directory layout, the lock file, and the format string are this
realisation. They are not the governing requirement, which is the
unapproved record requirement-lexicon-reopens-without-a-server.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from mahalath.labels import parse as parse_label

FORMAT = "mahalath-lexicon-record-v1"
_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,128}$")


class LexiconError(ValueError):
    """The record is malformed, or a write would hide an earlier sense."""


def _text(value: object, what: str) -> str:
    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value:
        raise LexiconError(f"{what} must be a single non-empty line")
    return value


def _prose(value: object, what: str, *, allow_empty: bool = False) -> str:
    """Prose may span lines. Identifiers stay on one line."""
    if not isinstance(value, str) or "\r" in value:
        raise LexiconError(f"{what} must be text without a carriage return")
    if value == "" and allow_empty:
        return ""
    if not value.strip():
        raise LexiconError(f"{what} must not be empty")
    return value.strip()


def _key(value: str, what: str) -> str:
    if _KEY.fullmatch(value) is None:
        raise LexiconError(f"invalid {what}")
    return value


@dataclass(frozen=True, slots=True)
class Sense:
    """One recorded wording of an entry. A later sense does not replace it."""

    text: str
    recorded_at: str
    context_name: str | None = None
    detail: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "text": self.text,
            "recorded_at": self.recorded_at,
            "context_name": self.context_name,
            "detail": self.detail,
        }

    @classmethod
    def from_dict(cls, data: object) -> "Sense":
        if not isinstance(data, dict):
            raise LexiconError("a sense must be an object")
        context = data.get("context_name")
        detail = data.get("detail")
        if context is not None:
            context = _text(context, "context name")
        if detail is not None:
            detail = _prose(detail, "detail")
        return cls(
            text=_prose(data.get("text"), "sense text"),
            recorded_at=_text(data.get("recorded_at"), "recorded_at"),
            context_name=context,
            detail=detail,
        )


@dataclass(frozen=True, slots=True)
class Entry:
    label: str
    term: str
    language: str
    senses: tuple[Sense, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "label": self.label,
            "term": self.term,
            "language": self.language,
            "senses": [sense.to_dict() for sense in self.senses],
        }

    @classmethod
    def from_dict(cls, data: object) -> "Entry":
        if not isinstance(data, dict):
            raise LexiconError("an entry must be an object")
        senses = data.get("senses", [])
        if not isinstance(senses, list):
            raise LexiconError("senses must be a list")
        return cls(
            label=_label(data.get("label")),
            term=_text(data.get("term"), "term"),
            language=_text(data.get("language"), "language"),
            senses=tuple(Sense.from_dict(item) for item in senses),
        )


@dataclass(frozen=True, slots=True)
class Frame:
    name: str
    description: str

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "description": self.description}

    @classmethod
    def from_dict(cls, data: object) -> "Frame":
        if not isinstance(data, dict):
            raise LexiconError("a frame must be an object")
        return cls(
            name=_key(_text(data.get("name"), "frame name"), "frame name"),
            description=_prose(data.get("description"), "frame description"),
        )


@dataclass(frozen=True, slots=True)
class MappingRecord:
    """A cross-language assertion. A later status leaves the earlier one readable."""

    mapping_id: str
    source_label: str
    target_label: str
    source_language: str
    target_language: str
    relationship: str
    status: str
    rationale: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "mapping_id": self.mapping_id,
            "source_label": self.source_label,
            "target_label": self.target_label,
            "source_language": self.source_language,
            "target_language": self.target_language,
            "relationship": self.relationship,
            "status": self.status,
            "rationale": self.rationale,
        }

    @classmethod
    def from_dict(cls, data: object) -> "MappingRecord":
        if not isinstance(data, dict):
            raise LexiconError("a mapping must be an object")
        rationale = _prose(data.get("rationale", ""), "rationale", allow_empty=True)
        return cls(
            mapping_id=_key(_text(data.get("mapping_id"), "mapping id"), "mapping id"),
            source_label=_label(data.get("source_label")),
            target_label=_label(data.get("target_label")),
            source_language=_text(data.get("source_language"), "source language"),
            target_language=_text(data.get("target_language"), "target language"),
            relationship=_text(data.get("relationship"), "relationship"),
            status=_text(data.get("status"), "status"),
            rationale=rationale,
        )


def _label(value: object) -> str:
    text = _text(value, "label")
    try:
        parse_label(text)
    except ValueError as exc:
        raise LexiconError("invalid label") from exc
    return _key(text, "label")


class LexiconStore:
    """One lexicon directory. A second directory is a different lexicon."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def put_frame(self, frame: Frame) -> None:
        if not isinstance(frame, Frame):
            raise LexiconError("frame must be a Frame")
        Frame.from_dict(frame.to_dict())
        self._write("frames", frame.name, {"format": FORMAT, "frame": frame.to_dict()})

    def get_frame(self, name: str) -> Frame | None:
        payload = self._read("frames", _key(_text(name, "frame name"), "frame name"))
        if payload is None:
            return None
        return Frame.from_dict(payload.get("frame"))

    def put_entry(self, entry: Entry) -> None:
        if not isinstance(entry, Entry):
            raise LexiconError("entry must be an Entry")
        checked = Entry.from_dict(entry.to_dict())
        with self._lock():
            previous = self._read_unlocked("entries", checked.label)
            if previous is not None:
                stored = Entry.from_dict(previous.get("entry")).senses
                fresh = checked.senses
                if tuple(sense.to_dict() for sense in fresh[: len(stored)]) != tuple(
                    sense.to_dict() for sense in stored
                ):
                    raise LexiconError("an earlier sense would no longer be readable")
            self._write_unlocked("entries", checked.label, {"format": FORMAT, "entry": checked.to_dict()})

    def get_entry(self, label: str) -> Entry | None:
        payload = self._read("entries", _label(label))
        if payload is None:
            return None
        return Entry.from_dict(payload.get("entry"))

    def labels(self) -> list[str]:
        directory = self.root / "entries"
        if not directory.is_dir():
            return []
        found = []
        for path in sorted(directory.glob("*.json")):
            found.append(self.get_entry(path.stem).label)
        return found

    def put_mapping(self, mapping: MappingRecord) -> None:
        if not isinstance(mapping, MappingRecord):
            raise LexiconError("mapping must be a MappingRecord")
        checked = MappingRecord.from_dict(mapping.to_dict())
        with self._lock():
            previous = self._read_unlocked("mappings", checked.mapping_id)
            earlier: list[dict[str, str]] = []
            if previous is not None:
                raw_earlier = previous.get("earlier", [])
                if not isinstance(raw_earlier, list):
                    raise LexiconError("unreadable mapping history")
                earlier = list(raw_earlier)
                current = previous.get("current")
                if current != checked.to_dict():
                    earlier.append(current)
            self._write_unlocked(
                "mappings",
                checked.mapping_id,
                {"format": FORMAT, "current": checked.to_dict(), "earlier": earlier},
            )

    def get_mapping(self, mapping_id: str) -> MappingRecord | None:
        payload = self._read("mappings", _key(_text(mapping_id, "mapping id"), "mapping id"))
        if payload is None:
            return None
        return MappingRecord.from_dict(payload.get("current"))

    def earlier_mappings(self, mapping_id: str) -> tuple[MappingRecord, ...]:
        payload = self._read("mappings", _key(_text(mapping_id, "mapping id"), "mapping id"))
        if payload is None:
            return ()
        raw = payload.get("earlier", [])
        if not isinstance(raw, list):
            raise LexiconError("unreadable mapping history")
        return tuple(MappingRecord.from_dict(item) for item in raw)

    def _read(self, kind: str, key: str) -> dict | None:
        with self._lock():
            return self._read_unlocked(kind, key)

    @contextmanager
    def _lock(self):
        self.root.mkdir(parents=True, exist_ok=True)
        handle = (self.root / ".lock").open("a+")
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            handle.close()

    def _path(self, kind: str, key: str) -> Path:
        directory = (self.root / kind).resolve()
        path = (directory / f"{key}.json").resolve()
        if path.parent != directory:
            raise LexiconError(f"invalid {kind} key")
        return path

    def _read_unlocked(self, kind: str, key: str) -> dict | None:
        path = self._path(kind, key)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise LexiconError(f"unreadable {kind} record") from exc
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            raise LexiconError(f"unreadable {kind} record")
        return data

    def _write(self, kind: str, key: str, payload: dict) -> None:
        with self._lock():
            self._write_unlocked(kind, key, payload)

    def _write_unlocked(self, kind: str, key: str, payload: dict) -> None:
        path = self._path(kind, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary, path)
