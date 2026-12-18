"""Explore a lexicon as a living dictionary, without going through another product.

Every function reads a lexicon (a ``LexiconStore`` or a ``LedgerLexicon``) and
returns plain data. Nothing here chooses a meaning for a reader: several
standing articulations of one meaning are returned as rivals, earlier
articulations stay readable, and a mapping between meanings keeps its own
status and the revisions it was judged against.

A meaning is written in three layers: the codified statement, an explanation
and an exposition. ``entry`` discloses them one at a time on request, and says
which layers each articulation holds, so a reader can stop at the statement
without losing sight of the reasoning behind it.

The dictionary is also where a meaning is edited. ``articulate`` records a new
articulation, as a development of one or as a rival to all; ``relate`` records
or revises a typed mapping. Neither replaces what is there, neither approves
anything, and both refuse what the store would refuse.

Transliteration is a lookup aid in a plain ASCII scheme. It is not a claim about
pronunciation, and it loses distinctions the original letters keep.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any

from mahalath.lexicon_store import FOLLOWS_LATEST, LexiconError, MappingRecord

SCHEME = "ascii-plain-1"
LAYERS = ("codified", "explanation", "exposition")
UNDEFINED = "No standing articulation: this meaning is named but not yet written."
_HEBREW = {
    "א": "'", "ב": "b", "ג": "g", "ד": "d", "ה": "h", "ו": "w", "ז": "z", "ח": "kh", "ט": "t", "י": "y",
    "כ": "k", "ך": "k", "ל": "l", "מ": "m", "ם": "m", "נ": "n", "ן": "n", "ס": "s", "ע": "'", "פ": "p",
    "ף": "p", "צ": "ts", "ץ": "ts", "ק": "q", "ר": "r", "ש": "sh", "ת": "t",
}  # fmt: skip
_GREEK = {
    "α": "a", "β": "b", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "e", "θ": "th", "ι": "i", "κ": "k",
    "λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p", "ρ": "r", "σ": "s", "ς": "s", "τ": "t",
    "υ": "u", "φ": "ph", "χ": "ch", "ψ": "ps", "ω": "o",
}  # fmt: skip


def transliterate(text: str) -> str:
    """Hebrew consonants and Greek letters in plain ASCII. Points and accents are dropped."""
    bare = "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch)).casefold()
    return "".join(_HEBREW.get(ch) or _GREEK.get(ch) or (ch if ch.isascii() else "") for ch in bare)


def entry(lexicon, label: str, *, depth: int = 3) -> dict[str, Any]:
    """One meaning with every articulation, its rivals and its mappings.

    ``depth`` discloses the layers in order: 1 the codified statement only, 2
    with the explanation, 3 with the exposition. Each articulation says which
    layers it holds, whatever the depth, so nothing is hidden by omission.
    """
    if depth not in (1, 2, 3):
        raise ValueError("depth is 1 (codified), 2 (with explanation) or 3 (with exposition)")
    found = lexicon.get_entry(label)
    if found is None:
        return {"label": label, "found": False, "defined": False,
                "absent": f"No entry {label} in lexicon {lexicon.lexicon_id}"}  # fmt: skip
    revisions = lexicon.revisions(label)
    standing = [item.revision_id for item in lexicon.standing(label)]
    shown = LAYERS[:depth]
    rows = []
    for item in revisions:
        row = {
            "semantic_revision_id": item.revision_id,
            "earlier_revision_id": item.earlier_revision_id,
            "codified": item.text,
            "recorded_at": item.recorded_at,
            "standing": item.revision_id in standing,
            "layers_held": [name for name, value in zip(LAYERS, (item.text, item.explanation, item.exposition)) if value],
        }
        if "explanation" in shown:
            row["explanation"] = item.explanation
        if "exposition" in shown:
            row["exposition"] = item.exposition
        rows.append(row)
    out = {
        "label": found.label,
        "found": True,
        "defined": bool(standing),
        "lexicon_id": lexicon.lexicon_id,
        "term": found.term,
        "language": found.language,
        "transliteration": {"scheme": SCHEME, "text": transliterate(found.term)},
        "layers_shown": list(shown),
        "standing_revisions": standing,
        "rival_articulations": len(standing) > 1,
        "revisions": rows,
        "mappings": related(lexicon, label)["mappings"],
        "several_articulations_are_not_several_meanings": True,
    }
    if not standing:
        out["undefined"] = UNDEFINED
    return out


def related(lexicon, label: str) -> dict[str, Any]:
    """Typed mappings that touch a meaning, current and earlier, in either direction."""
    out = []
    for mapping_id in _mapping_ids(lexicon):
        current = lexicon.get_mapping(mapping_id)
        if current is None or label not in (current.source_label, current.target_label):
            continue
        out.append(
            {
                **current.to_dict(),
                "direction": "from" if current.source_label == label else "to",
                "other_label": current.target_label if current.source_label == label else current.source_label,
                "earlier": [item.to_dict() for item in lexicon.earlier_mappings(mapping_id)],
            }
        )
    return {"label": label, "mappings": out, "a_mapping_is_not_a_translation": True}


def search(lexicon, text: str, *, limit: int = 50, offset: int = 0, earlier: bool = False) -> dict[str, Any]:
    """Entries whose term, label, transliteration or written meaning contains the text.

    The written meaning is searched in every layer of the standing
    articulations: the codified wording, the explanation and the exposition.
    With ``earlier`` the articulations that have been developed further are
    searched too, and a match there is reported as such.
    """
    wanted = _folded(text)
    roman = _skeleton(transliterate(text) if not text.isascii() else text.casefold())
    if not wanted:
        raise ValueError("search needs some text")
    hits = []
    for label in lexicon.labels():
        found = lexicon.get_entry(label)
        standing = lexicon.standing(label)
        matched = []
        if wanted in _folded(found.term):
            matched.append("term")
        if wanted in label.casefold():
            matched.append("label")
        key = _skeleton(transliterate(found.term))
        if len(roman) >= 2 and roman in key:
            matched.append("transliteration" if roman == key else "transliteration_part")
        excerpts = []
        for field, name in (("text", "wording"), ("explanation", "explanation"), ("exposition", "exposition")):
            for item in standing:
                value = getattr(item, field) or ""
                at = _folded(value).find(wanted)
                if at >= 0:
                    if name not in matched:
                        matched.append(name)
                    if name != "wording":
                        excerpts.append({"layer": name, "semantic_revision_id": item.revision_id, "excerpt": _excerpt(value, at, len(wanted))})
        if earlier:
            current = {item.revision_id for item in standing}
            for item in lexicon.revisions(label):
                if item.revision_id in current:
                    continue
                for value in (item.text, item.explanation or "", item.exposition or ""):
                    at = _folded(value).find(wanted)
                    if at >= 0:
                        if "earlier_articulation" not in matched:
                            matched.append("earlier_articulation")
                        excerpts.append({"layer": "earlier", "semantic_revision_id": item.revision_id, "excerpt": _excerpt(value, at, len(wanted))})
                        break
        if matched:
            hit = {"label": label, "term": found.term, "language": found.language, "matched_on": matched,
                   "codified": [item.text for item in standing], "defined": bool(standing)}  # fmt: skip
            if excerpts:
                hit["excerpts"] = excerpts[:3]
            hits.append(hit)
    rank = {"term": 0, "label": 1, "transliteration": 2, "wording": 3, "explanation": 4, "exposition": 5,
            "transliteration_part": 6, "earlier_articulation": 7}  # fmt: skip
    hits.sort(key=lambda hit: (min(rank[item] for item in hit["matched_on"]), hit["term"], hit["label"]))
    return {"query": text, "total": len(hits), "offset": offset, "limit": limit, "entries": hits[offset : offset + limit]}


def browse(lexicon, *, language: str | None = None, limit: int = 50, offset: int = 0) -> dict[str, Any]:
    """Entries in order of term, optionally for one language."""
    rows = []
    for label in lexicon.labels():
        found = lexicon.get_entry(label)
        if language and found.language != language:
            continue
        rows.append({"label": label, "term": found.term, "language": found.language,
                     "articulations": len(lexicon.revisions(label)), "defined": bool(lexicon.standing(label))})  # fmt: skip
    rows.sort(key=lambda row: (row["language"], _folded(row["term"]), row["label"]))
    return {"total": len(rows), "offset": offset, "limit": limit, "entries": rows[offset : offset + limit]}


def next_label(lexicon) -> str:
    """The next unused top-level label, one past the highest MPL number in the lexicon."""
    highest = 0
    for label in lexicon.labels():
        match = re.match(r"MPL-(\d+)", label)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"MPL-{highest + 1:03d}"


def articulate(
    lexicon,
    label: str | None,
    *,
    text: str,
    explanation: str = "",
    exposition: str = "",
    develops: str | None = None,
    rival: bool = False,
    term: str | None = None,
    language: str | None = None,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    """Record an articulation of a meaning, and return the entry as it now stands.

    For an existing meaning the new articulation develops the most recent one,
    or the one ``develops`` names; with ``rival`` it develops none and stands
    beside the others. A new meaning needs its term and language; without a
    label it takes the next free one. Nothing earlier is changed or removed.
    """
    if rival and develops:
        raise ValueError("an articulation either develops an earlier one or stands as a rival, not both")
    existing = lexicon.get_entry(label) if label else None
    if existing is None:
        if not term or not language:
            raise ValueError("a new meaning needs its term and its language")
        label = label or next_label(lexicon)
    refines: str | None = None if rival else (develops or FOLLOWS_LATEST)
    try:
        revision = lexicon.record_articulation(
            label=label,
            term=existing.term if existing else term,
            language=existing.language if existing else language,
            text=text,
            recorded_at=recorded_at or _now(),
            explanation=explanation,
            exposition=exposition,
            refines=refines,
        )
    except LexiconError as exc:
        raise ValueError(str(exc)) from exc
    return {"recorded": revision.revision_id, "develops": revision.earlier_revision_id, "new_meaning": existing is None,
            "entry": entry(lexicon, label, depth=1), "recording_is_not_approval": True}  # fmt: skip


def relate(
    lexicon,
    mapping_id: str,
    *,
    source: str,
    target: str,
    relationship: str,
    rationale: str = "",
    status: str = "proposed",
    source_revision: str | None = None,
    target_revision: str | None = None,
) -> dict[str, Any]:
    """Record a typed mapping between two meanings, or a new state of one.

    Each side is pinned to the articulation it was judged against: the one
    given, or the single standing one. When a side has rival articulations and
    none is named, the mapping is refused, since it would not say which
    understanding it relates. An earlier state of the mapping stays readable.
    """
    pins = {}
    entries = {}
    for side, label, given in (("source", source, source_revision), ("target", target, target_revision)):
        found = lexicon.get_entry(label)
        if found is None:
            raise ValueError(f"no entry {label} in lexicon {lexicon.lexicon_id}")
        entries[side] = found
        standing = [item.revision_id for item in lexicon.standing(label)]
        if given:
            if given not in {item.revision_id for item in lexicon.revisions(label)}:
                raise ValueError(f"{given} is not an articulation of {label}")
            pins[side] = given
        elif len(standing) == 1:
            pins[side] = standing[0]
        elif not standing:
            raise ValueError(f"{label} has no articulation to relate")
        else:
            raise ValueError(f"{label} has rival articulations; name the one this mapping was judged against")
    try:
        record = MappingRecord.from_dict({
            "mapping_id": mapping_id, "source_label": source, "target_label": target,
            "source_language": entries["source"].language, "target_language": entries["target"].language,
            "relationship": relationship, "status": status, "rationale": rationale,
            "source_revision_id": pins["source"], "target_revision_id": pins["target"],
        })  # fmt: skip
        earlier = lexicon.get_mapping(mapping_id)
        if earlier is not None and (earlier.source_label, earlier.target_label) != (source, target):
            raise ValueError(f"mapping {mapping_id} relates {earlier.source_label} and {earlier.target_label}, not these")
        lexicon.put_mapping(record)
    except LexiconError as exc:
        raise ValueError(str(exc)) from exc
    return {"mapping": record.to_dict(), "revised": earlier is not None, "recording_is_not_approval": True,
            "a_mapping_is_not_a_translation": True}  # fmt: skip


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _excerpt(value: str, at: int, length: int, *, around: int = 60) -> str:
    """The words around a match. Folding keeps one character per base letter, so the offsets line up."""
    base = "".join(ch for ch in unicodedata.normalize("NFD", value) if not unicodedata.combining(ch))
    start, end = max(0, at - around), min(len(base), at + length + around)
    return ("…" if start else "") + base[start:end].strip() + ("…" if end < len(base) else "")


def _skeleton(roman: str) -> str:
    """A loose consonant key, so that nephesh meets npsh and ruach meets rwkh.

    Digraphs are folded and vowels, w, y and the apostrophe dropped on both sides.
    Unrelated words can share a key; a match is reported as by transliteration.
    """
    folded = roman.casefold()
    for pair, single in (("ph", "p"), ("kh", "h"), ("ch", "h"), ("sh", "s"), ("ts", "s"), ("th", "t"), ("v", "b"), ("f", "p")):
        folded = folded.replace(pair, single)
    return "".join(ch for ch in folded if ch.isalpha() and ch not in "aeiouwy")


def _mapping_ids(lexicon) -> list[str]:
    listing = getattr(lexicon, "mapping_ids", None)
    return listing() if listing else []


def _folded(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch)).casefold()
