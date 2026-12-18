"""Optional Tirzah-backed lexicon.

The directory store remains the standalone record. This adapter stores the
same documents in a Tirzah ledger instance owned by Mahalath. A ledger entity
is immutable, so a changed document supersedes the previous assertion and
leaves that assertion readable. The text is not copied into another product's
instance.

The caller chooses the ledger file. A separate file is independent
persistence. The same file as another product, with this instance id, is
shared physical storage and separate logical ownership.
"""

from __future__ import annotations

import hashlib

from tirzah.ledger import Ledger, canonical_json

from mahalath.lexicon_store import (
    FOLLOWS_LATEST,
    FORMAT,
    Entry,
    Frame,
    LexiconError,
    MappingRecord,
    SenseRevision,
    append_articulation,
    check_mapping_pins,
    check_revisions,
    entry_revisions,
    identify_entry,
    lookup_revision,
    standing_revisions,
)

INSTANCE = "mahalath"
_AUTHORITY = "mahalath"
_PROVENANCE = {"source": "mahalath-lexicon"}


class LedgerLexicon:
    """Mahalath documents in one ledger instance."""

    def __init__(self, ledger: Ledger, *, instance_id: str = INSTANCE) -> None:
        if not isinstance(ledger, Ledger):
            raise LexiconError("lexicon ledger must be a Tirzah ledger")
        self.ledger = ledger
        self.instance_id = instance_id
        self.lexicon_id = instance_id
        ledger.create_instance(
            instance_id,
            config={"product": "mahalath", "format": FORMAT},
            authority=_AUTHORITY,
        )

    def put_frame(self, frame: Frame) -> None:
        if not isinstance(frame, Frame):
            raise LexiconError("frame must be a Frame")
        checked = Frame.from_dict(frame.to_dict())
        self._put("frame", checked.name, {"kind": "frame", "name": checked.name}, {"format": FORMAT, "frame": checked.to_dict()})

    def get_frame(self, name: str) -> Frame | None:
        payload = self._current("frame", name)
        if payload is None:
            return None
        return Frame.from_dict(payload.get("frame"))

    def put_entry(self, entry: Entry) -> None:
        if not isinstance(entry, Entry):
            raise LexiconError("entry must be an Entry")
        checked = check_revisions(identify_entry(Entry.from_dict(entry.to_dict())))
        with self.ledger.transaction():
            previous = self.get_entry(checked.label)
            if previous is not None:
                stored = previous.senses
                fresh = checked.senses
                if tuple(sense.to_dict() for sense in fresh[: len(stored)]) != tuple(
                    sense.to_dict() for sense in stored
                ):
                    raise LexiconError("an earlier sense would no longer be readable")
            self._put(
                "entry",
                checked.label,
                {"kind": "entry", "label": checked.label},
                {"format": FORMAT, "entry": checked.to_dict()},
            )

    def get_entry(self, label: str) -> Entry | None:
        payload = self._current("entry", label)
        if payload is None:
            return None
        return identify_entry(Entry.from_dict(payload.get("entry")))

    @classmethod
    def open_existing(cls, ledger: Ledger, *, instance_id: str = INSTANCE) -> "LedgerLexicon | None":
        if not isinstance(ledger, Ledger) or not ledger.has_instance(instance_id):
            return None
        return cls(ledger, instance_id=instance_id)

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
        refines: str | None = FOLLOWS_LATEST,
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
            refines=refines,
        )

    def revision(self, revision_id: str) -> SenseRevision | None:
        return lookup_revision(self, revision_id)

    def revisions(self, label: str) -> tuple[SenseRevision, ...]:
        return entry_revisions(self, label)

    def standing(self, label: str) -> tuple[SenseRevision, ...]:
        return standing_revisions(self, label)

    def labels(self) -> list[str]:
        page = self.ledger.query_entities(self.instance_id, entity_type="lexicon", limit=None)
        found = []
        for row in page.rows:
            payload = row["payload"]
            if isinstance(payload, dict) and payload.get("kind") == "entry":
                found.append(str(payload["label"]))
        return sorted(found)

    def mapping_ids(self) -> list[str]:
        """Every stored mapping id, current or not."""
        page = self.ledger.query_entities(self.instance_id, entity_type="lexicon", limit=None)
        return sorted(
            str(row["payload"]["mapping_id"])
            for row in page.rows
            if isinstance(row["payload"], dict) and row["payload"].get("kind") == "mapping"
        )

    def put_mapping(self, mapping: MappingRecord) -> None:
        if not isinstance(mapping, MappingRecord):
            raise LexiconError("mapping must be a MappingRecord")
        checked = MappingRecord.from_dict(mapping.to_dict())
        check_mapping_pins(self, checked)
        with self.ledger.transaction():
            previous = self._current("mapping", checked.mapping_id)
            earlier: list[dict[str, str]] = []
            if previous is not None:
                raw_earlier = previous.get("earlier", [])
                if not isinstance(raw_earlier, list):
                    raise LexiconError("unreadable mapping history")
                earlier = list(raw_earlier)
                current = previous.get("current")
                if current != checked.to_dict():
                    earlier.append(current)
            self._put(
                "mapping",
                checked.mapping_id,
                {"kind": "mapping", "mapping_id": checked.mapping_id},
                {"format": FORMAT, "current": checked.to_dict(), "earlier": earlier},
            )

    def get_mapping(self, mapping_id: str) -> MappingRecord | None:
        payload = self._current("mapping", mapping_id)
        if payload is None:
            return None
        return MappingRecord.from_dict(payload.get("current"))

    def earlier_mappings(self, mapping_id: str) -> tuple[MappingRecord, ...]:
        payload = self._current("mapping", mapping_id)
        if payload is None:
            return ()
        raw = payload.get("earlier", [])
        if not isinstance(raw, list):
            raise LexiconError("unreadable mapping history")
        return tuple(MappingRecord.from_dict(item) for item in raw)

    def _entity_id(self, kind: str, key: str) -> str:
        return f"lexicon:{kind}:{key}"

    def _current(self, kind: str, key: str) -> dict | None:
        entity_id = self._entity_id(kind, key)
        if self.ledger.get_entity(self.instance_id, entity_id) is None:
            return None
        page = self.ledger.query_assertions(
            self.instance_id,
            subject_id=entity_id,
            predicate="lexicon_document",
            status="active",
            limit=None,
        )
        if page.total == 0:
            return None
        if page.total > 1:
            raise LexiconError(f"more than one current {kind} document")
        literal = page.rows[0]["literal"]
        if not isinstance(literal, dict) or literal.get("format") != FORMAT:
            raise LexiconError(f"unreadable {kind} record")
        return literal

    def _put(self, kind: str, key: str, identity: dict, document: dict) -> None:
        entity_id = self._entity_id(kind, key)
        self.ledger.put_entity(
            self.instance_id,
            entity_id,
            "lexicon",
            identity,
            authority=_AUTHORITY,
            provenance=_PROVENANCE,
        )
        assertion_id = "lexdoc:" + hashlib.sha256(
            canonical_json({"entity": entity_id, "document": document}).encode("utf-8")
        ).hexdigest()[:24]
        current = self.ledger.query_assertions(
            self.instance_id,
            subject_id=entity_id,
            predicate="lexicon_document",
            status="active",
            limit=None,
        )
        if current.total == 1 and current.rows[0]["literal"] == document:
            return
        if current.total > 1:
            raise LexiconError(f"more than one current {kind} document")
        if current.total == 1:
            self.ledger.supersede(
                self.instance_id,
                current.rows[0]["assertion_id"],
                replacement_id=assertion_id,
                literal=document,
                epistemic_class="derived",
                authority=_AUTHORITY,
                provenance=_PROVENANCE,
            )
            return
        self.ledger.add_assertion(
            self.instance_id,
            assertion_id,
            subject_id=entity_id,
            predicate="lexicon_document",
            literal=document,
            epistemic_class="derived",
            authority=_AUTHORITY,
            provenance=_PROVENANCE,
        )
