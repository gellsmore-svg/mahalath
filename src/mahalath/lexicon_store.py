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
import hashlib
import json
import os
import re
from contextlib import contextmanager
from dataclasses import dataclass, replace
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
    """One recorded articulation of an entry. A later articulation does not replace it."""

    text: str
    recorded_at: str
    context_name: str | None = None
    detail: str | None = None
    explanation: str | None = None
    exposition: str | None = None
    revision_id: str | None = None
    earlier_revision_id: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "text": self.text,
            "recorded_at": self.recorded_at,
            "context_name": self.context_name,
            "detail": self.detail,
            "explanation": self.explanation,
            "exposition": self.exposition,
            "revision_id": self.revision_id,
            "earlier_revision_id": self.earlier_revision_id,
        }

    @classmethod
    def from_dict(cls, data: object) -> "Sense":
        if not isinstance(data, dict):
            raise LexiconError("a sense must be an object")
        context = data.get("context_name")
        detail = data.get("detail")
        explanation = data.get("explanation")
        exposition = data.get("exposition")
        revision_id = data.get("revision_id")
        earlier = data.get("earlier_revision_id")
        if context is not None:
            context = _text(context, "context name")
        if detail is not None:
            detail = _prose(detail, "detail")
        if explanation is not None:
            explanation = _prose(explanation, "explanation")
        if exposition is not None:
            exposition = _prose(exposition, "exposition")
        if revision_id is not None:
            revision_id = _text(revision_id, "revision id")
        if earlier is not None:
            earlier = _text(earlier, "earlier revision id")
        return cls(
            text=_prose(data.get("text"), "sense text"),
            recorded_at=_text(data.get("recorded_at"), "recorded_at"),
            context_name=context,
            detail=detail,
            explanation=explanation,
            exposition=exposition,
            revision_id=revision_id,
            earlier_revision_id=earlier,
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


@dataclass(frozen=True, slots=True)
class SenseRevision:
    """One exact articulation. The id is logical and contains no filesystem path."""

    revision_id: str
    lexicon_id: str
    label: str
    term: str
    language: str
    text: str
    explanation: str
    exposition: str
    detail: str | None
    recorded_at: str
    earlier_revision_id: str | None


def revision_digest(label: str, sense: Sense, earlier: str | None) -> str:
    body = {
        "context_name": sense.context_name,
        "detail": sense.detail,
        "earlier_revision_id": earlier,
        "explanation": sense.explanation,
        "exposition": sense.exposition,
        "label": label,
        "recorded_at": sense.recorded_at,
        "text": sense.text,
    }
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"mahalath:{label}:{hashlib.sha256(raw).hexdigest()[:24]}"


def assign_revision_ids(label: str, senses: tuple[Sense, ...]) -> tuple[Sense, ...]:
    assigned: list[Sense] = []
    previous: str | None = None
    for sense in senses:
        if sense.revision_id is None:
            earlier = previous
            revision_id = revision_digest(label, sense, earlier)
        else:
            earlier = sense.earlier_revision_id
            revision_id = sense.revision_id
        assigned.append(replace(sense, revision_id=revision_id, earlier_revision_id=earlier))
        previous = revision_id
    return tuple(assigned)


def identify_entry(entry: Entry) -> Entry:
    return replace(entry, senses=assign_revision_ids(entry.label, entry.senses))


def revision_label(revision_id: str) -> str:
    parts = revision_id.split(":")
    if len(parts) != 3 or parts[0] != "mahalath":
        raise LexiconError("semantic revision id is not usable")
    label = _label(parts[1])
    if not re.fullmatch(r"[0-9a-f]{24}", parts[2]):
        raise LexiconError("semantic revision id is not usable")
    return label


def sense_view(entry: Entry, sense: Sense, lexicon_id: str) -> SenseRevision:
    if not sense.revision_id:
        raise LexiconError("semantic revision id is not usable")
    expected = revision_digest(entry.label, sense, sense.earlier_revision_id)
    if expected != sense.revision_id:
        raise LexiconError("stored revision does not match its content")
    return SenseRevision(
        revision_id=sense.revision_id,
        lexicon_id=lexicon_id,
        label=entry.label,
        term=entry.term,
        language=entry.language,
        text=sense.text,
        explanation=sense.explanation or "",
        exposition=sense.exposition or "",
        detail=sense.detail,
        recorded_at=sense.recorded_at,
        earlier_revision_id=sense.earlier_revision_id,
    )


def lookup_revision(store, revision_id: str) -> SenseRevision | None:
    label = revision_label(revision_id)
    entry = store.get_entry(label)
    if entry is None:
        return None
    for sense in entry.senses:
        if sense.revision_id == revision_id:
            return sense_view(entry, sense, store.lexicon_id)
    return None


def append_articulation(
    store,
    *,
    label: str,
    term: str,
    language: str,
    text: str,
    recorded_at: str,
    explanation: str = "",
    exposition: str = "",
) -> SenseRevision:
    """Record one articulation of an existing meaning. A repeated call returns the same revision."""
    checked_label = _label(label)
    existing = store.get_entry(checked_label)
    if existing is not None and existing.term != _text(term, "term"):
        raise LexiconError("lexicon entry is for a different term")
    explanation_value = _prose(explanation, "explanation") if explanation else None
    exposition_value = _prose(exposition, "exposition") if exposition else None
    if explanation_value and exposition_value:
        detail = explanation_value + "\n\n" + exposition_value
    else:
        detail = explanation_value or exposition_value
    sense = Sense(
        text=_prose(text, "sense text"),
        recorded_at=_text(recorded_at, "recorded_at"),
        detail=detail,
        explanation=explanation_value,
        exposition=exposition_value,
    )
    prior = () if existing is None else existing.senses
    if prior:
        last = prior[-1]
        same = (
            last.text == sense.text
            and last.recorded_at == sense.recorded_at
            and last.explanation == sense.explanation
            and last.exposition == sense.exposition
            and last.detail == sense.detail
        )
        if same:
            return sense_view(existing, last, store.lexicon_id)
    language_value = existing.language if existing is not None else _text(language, "language")
    term_value = existing.term if existing is not None else _text(term, "term")
    proposed = assign_revision_ids(checked_label, (*prior, sense))
    store.put_entry(
        Entry(label=checked_label, term=term_value, language=language_value, senses=proposed)
    )
    stored = store.get_entry(checked_label)
    if stored is None or not stored.senses:
        raise LexiconError("recorded articulation is not readable")
    return sense_view(stored, stored.senses[-1], store.lexicon_id)


class LexiconStore:
    """One lexicon directory. A second directory is a different lexicon."""

    def __init__(self, root: str | Path, *, lexicon_id: str = "mahalath") -> None:
        self.root = Path(root)
        self.lexicon_id = _key(_text(lexicon_id, "lexicon id"), "lexicon id")
        manifest = self.root / "lexicon.json"
        if manifest.is_file():
            self._check_manifest(manifest)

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
        checked = identify_entry(Entry.from_dict(entry.to_dict()))
        with self._lock():
            previous = self._read_unlocked("entries", checked.label)
            if previous is not None:
                stored = identify_entry(Entry.from_dict(previous.get("entry"))).senses
                fresh = checked.senses
                if tuple(sense.to_dict() for sense in fresh[: len(stored)]) != tuple(
                    sense.to_dict() for sense in stored
                ):
                    raise LexiconError("an earlier sense would no longer be readable")
            self._ensure_manifest_unlocked()
            self._write_unlocked("entries", checked.label, {"format": FORMAT, "entry": checked.to_dict()})

    def get_entry(self, label: str) -> Entry | None:
        payload = self._read("entries", _label(label))
        if payload is None:
            return None
        return identify_entry(Entry.from_dict(payload.get("entry")))

    def record_articulation(
        self,
        *,
        label: str,
        term: str,
        language: str,
        text: str,
        recorded_at: str,
        explanation: str = "",
        exposition: str = "",
    ) -> SenseRevision:
        return append_articulation(
            self,
            label=label,
            term=term,
            language=language,
            text=text,
            recorded_at=recorded_at,
            explanation=explanation,
            exposition=exposition,
        )

    def revision(self, revision_id: str) -> SenseRevision | None:
        return lookup_revision(self, revision_id)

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

    def _check_manifest(self, path: Path) -> None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise LexiconError("unreadable lexicon id") from exc
        if not isinstance(data, dict) or data.get("lexicon_id") != self.lexicon_id:
            raise LexiconError("lexicon id does not match this directory")

    def _ensure_manifest_unlocked(self) -> None:
        path = self.root / "lexicon.json"
        if path.is_file():
            self._check_manifest(path)
            return
        path.write_text(
            json.dumps(
                {"format": FORMAT, "lexicon_id": self.lexicon_id},
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

    def _write_unlocked(self, kind: str, key: str, payload: dict) -> None:
        self._ensure_manifest_unlocked()
        path = self._path(kind, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary, path)
