"""Explore a lexicon as a living dictionary, without going through another product.

Every function reads a lexicon (a ``LexiconStore`` or a ``LedgerLexicon``) and
returns plain data. Nothing here chooses a meaning for a reader: several
standing articulations of one meaning are returned as rivals, earlier
articulations stay readable, and a mapping between meanings keeps its own
status and the revisions it was judged against.

Transliteration is a lookup aid in a plain ASCII scheme. It is not a claim about
pronunciation, and it loses distinctions the original letters keep.
"""

from __future__ import annotations

import unicodedata
from typing import Any

SCHEME = "ascii-plain-1"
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


def entry(lexicon, label: str) -> dict[str, Any]:
    """One meaning with every articulation, its rivals and its mappings."""
    found = lexicon.get_entry(label)
    if found is None:
        return {"label": label, "found": False, "absent": f"No entry {label} in lexicon {lexicon.lexicon_id}"}
    revisions = lexicon.revisions(label)
    standing = [item.revision_id for item in lexicon.standing(label)]
    return {
        "label": found.label,
        "found": True,
        "lexicon_id": lexicon.lexicon_id,
        "term": found.term,
        "language": found.language,
        "transliteration": {"scheme": SCHEME, "text": transliterate(found.term)},
        "standing_revisions": standing,
        "rival_articulations": len(standing) > 1,
        "revisions": [
            {
                "semantic_revision_id": item.revision_id,
                "earlier_revision_id": item.earlier_revision_id,
                "codified": item.text,
                "explanation": item.explanation,
                "exposition": item.exposition,
                "recorded_at": item.recorded_at,
                "standing": item.revision_id in standing,
            }
            for item in revisions
        ],
        "mappings": related(lexicon, label)["mappings"],
        "several_articulations_are_not_several_meanings": True,
    }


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


def search(lexicon, text: str, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
    """Entries whose term, label, transliteration or wording contains the text."""
    wanted = _folded(text)
    roman = _skeleton(transliterate(text) if not text.isascii() else text.casefold())
    if not wanted:
        raise ValueError("search needs some text")
    hits = []
    for label in lexicon.labels():
        found = lexicon.get_entry(label)
        standing = lexicon.standing(label)
        wording = " ".join(item.text for item in standing)
        matched = []
        if wanted in _folded(found.term):
            matched.append("term")
        if wanted in label.casefold():
            matched.append("label")
        key = _skeleton(transliterate(found.term))
        if len(roman) >= 2 and roman in key:
            matched.append("transliteration" if roman == key else "transliteration_part")
        if wanted in wording.casefold():
            matched.append("wording")
        if matched:
            hits.append({"label": label, "term": found.term, "language": found.language, "matched_on": matched,
                         "codified": [item.text for item in standing]})  # fmt: skip
    rank = {"term": 0, "label": 1, "transliteration": 2, "wording": 3, "transliteration_part": 4}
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
                     "articulations": len(lexicon.revisions(label))})  # fmt: skip
    rows.sort(key=lambda row: (row["language"], _folded(row["term"]), row["label"]))
    return {"total": len(rows), "offset": offset, "limit": limit, "entries": rows[offset : offset + limit]}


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
