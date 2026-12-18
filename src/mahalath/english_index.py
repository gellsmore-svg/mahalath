"""An indexed English reference dictionary from Open English WordNet, apart from any lexicon.

WordNet describes English. Its definitions are WordNet's words, supplied under
its licence, and they are kept here as a reference index with WordNet's own
identities (entry, sense and synset ids), never as Mahalath articulations. A
Mahalath lexicon of English holds what research develops; this index holds what
a dictionary supplies. Neither is an authority over the meaning of a Hebrew,
Aramaic or Greek word.

The index is one SQLite file built once from the release (``build``) and read
with no server (``lookup``). A word is found:

- as written, ignoring case;
- through the inflected forms WordNet lists (``mice``, ``abetted``);
- by removing a regular English ending (``redeemed`` → ``redeem``), said so;
- as a multi-word expression, written with spaces or underscores;
- for a hyphenated compound, as a whole and then by its parts, said so.

What WordNet does not cover is reported, not guessed: it describes present-day
English, so archaic forms in older translations (``hath``, ``thee``) are often
absent, and the answer says so.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from mahalath.english_source import ATTRIBUTION, POS

SCHEMA = 1
SUFFIXES = (("men", "man"), ("ies", "y"), ("ied", "y"), ("iest", "y"), ("ier", "y"), ("s", ""), ("es", ""), ("d", ""), ("ed", ""), ("ed", "e"),
            ("ing", ""), ("ing", "e"), ("eth", ""), ("eth", "e"), ("est", ""), ("est", "e"), ("er", ""), ("er", "e"), ("th", ""),
            ("st", ""))  # fmt: skip
# Regular endings, least removed first; the first that reaches a lemma is used. Irregular forms come from WordNet.
# Early Modern English verb forms of older translations that no ending rule reaches. A stated table, not WordNet.
ARCHAIC = {"hath": "have", "hast": "have", "hadst": "have", "doth": "do", "dost": "do", "didst": "do", "saith": "say",
           "sayest": "say", "shalt": "shall", "wilt": "will", "canst": "can", "couldest": "can", "art": "be", "wast": "be",
           "wert": "be", "spake": "speak", "brake": "break", "clave": "cleave", "bare": "bear", "sware": "swear", "gat": "get",
           "wrought": "work", "slew": "slay", "slain": "slay", "begat": "beget", "knewest": "know", "goest": "go"}  # fmt: skip
HISTORICAL = ("Open English WordNet describes present-day English. Older English, as in the KJV or YLT (hath, thee, "
              "-eth and -est endings), is often absent or found only by removing an ending.")  # fmt: skip


def build(source: str | Path, out: str | Path) -> dict[str, Any]:
    """Build the index from an Open English WordNet release (WN-LMF XML, plain or gzip)."""
    source, out = Path(source), Path(out)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    tmp = out.with_suffix(out.suffix + ".partial")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.executescript(
        """
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE entry(entry_id TEXT PRIMARY KEY, lemma TEXT, lemma_key TEXT, pos TEXT);
        CREATE TABLE form(form_key TEXT, entry_id TEXT);
        CREATE TABLE sense(sense_id TEXT PRIMARY KEY, entry_id TEXT, synset_id TEXT, number INTEGER);
        CREATE TABLE synset(synset_id TEXT PRIMARY KEY, pos TEXT, ili TEXT, definition TEXT, examples TEXT, members TEXT);
        """
    )
    source_meta: dict[str, str] = {}
    entries = forms = senses = synsets = 0
    opener = gzip.open if source.suffix == ".gz" else open
    with opener(source, "rb") as handle:
        for _event, element in ET.iterparse(handle, events=("end",)):
            tag = element.tag
            if tag == "LexicalEntry":
                lemma = element.find("Lemma")
                written = lemma.get("writtenForm", "") if lemma is not None else ""
                entry_id = element.get("id")
                db.execute("INSERT INTO entry VALUES (?,?,?,?)", (entry_id, written, _key(written), lemma.get("partOfSpeech")))
                entries += 1
                for form in element.findall("Form"):
                    db.execute("INSERT INTO form VALUES (?,?)", (_key(form.get("writtenForm", "")), entry_id))
                    forms += 1
                for number, sense in enumerate(element.findall("Sense"), start=1):
                    db.execute("INSERT INTO sense VALUES (?,?,?,?)", (sense.get("id"), entry_id, sense.get("synset"), number))
                    senses += 1
                element.clear()
            elif tag == "Synset":
                definition = " ".join(" ".join((item.text or "").split()) for item in element.findall("Definition")).strip()
                examples = [" ".join((item.text or "").split()) for item in element.findall("Example")]
                db.execute("INSERT INTO synset VALUES (?,?,?,?,?,?)", (element.get("id"), element.get("partOfSpeech"), element.get("ili"),
                                                                     definition, json.dumps(examples, ensure_ascii=False),
                                                                     element.get("members") or ""))  # fmt: skip
                synsets += 1
                element.clear()
            elif tag == "Lexicon":
                source_meta = {"id": element.get("id", ""), "version": element.get("version", ""), "license": element.get("license", "")}
    if source_meta.get("id") != "oewn" or not source_meta.get("license", "").rstrip("/").endswith("creativecommons.org/licenses/by/4.0"):
        db.close()
        tmp.unlink(missing_ok=True)
        raise ValueError("this is not an Open English WordNet release under CC BY 4.0")
    counts = {"entries": entries, "forms": forms, "senses": senses, "synsets": synsets}
    meta = {"schema": str(SCHEMA), "source_sha256": digest, "source_id": source_meta["id"], "source_version": source_meta["version"],
            "license": source_meta["license"], "attribution": ATTRIBUTION.format(version=source_meta["version"]),
            "counts": json.dumps(counts)}  # fmt: skip
    db.executemany("INSERT INTO meta VALUES (?,?)", meta.items())
    db.executescript(
        """
        CREATE INDEX idx_entry_key ON entry(lemma_key);
        CREATE INDEX idx_form_key ON form(form_key);
        CREATE INDEX idx_sense_entry ON sense(entry_id);
        CREATE INDEX idx_sense_synset ON sense(synset_id);
        """
    )
    db.commit()
    db.close()
    tmp.replace(out)
    return {"index": str(out), **counts, "source_version": source_meta["version"], "source_sha256": digest}


class EnglishIndex:
    """Read an index built by ``build``. Read-only; safe to share between threads that each open their own."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"no English index at {self.path}")
        self.db = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.meta = {row["key"]: row["value"] for row in self.db.execute("SELECT key, value FROM meta")}
        if self.meta.get("schema") != str(SCHEMA):
            raise ValueError(f"English index schema {self.meta.get('schema')} is not {SCHEMA}; rebuild it")

    def source(self) -> dict[str, Any]:
        return {"id": self.meta["source_id"], "version": self.meta["source_version"], "license": self.meta["license"],
                "sha256": self.meta["source_sha256"], "attribution": self.meta["attribution"]}  # fmt: skip

    def lookup(self, word: str, *, pos: str | None = None, limit: int = 20) -> dict[str, Any]:
        """Every WordNet sense of an English word or expression, grouped by part of speech, in WordNet's order."""
        text = " ".join(word.strip().split())
        if not text:
            raise ValueError("look up a word")
        found = self._entries(text, pos)
        parts: list[dict[str, Any]] = []
        if not found and "-" in text.strip("-"):
            for part in [p for p in text.split("-") if p]:
                part_found = self._entries(part, pos)
                parts.append({"part": part, **self._shown(part_found, limit)})
        out = {
            "word": text,
            **self._shown(found, limit),
            "source": self.source(),
            "standing": "supplied",
            "a_dictionary_sense_is_not_a_researched_meaning": True,
            "english_is_not_an_authority_over_original_meaning": True,
        }
        if parts:
            out["compound_parts"] = parts
            out["compound_note"] = f"{text} is not in WordNet as a whole; its parts are shown, which need not mean what the compound means."
        if not found and not parts:
            out["absent"] = f"{text} is not in Open English WordNet. {HISTORICAL}"
        return out

    def _shown(self, found: list[tuple[sqlite3.Row, str]], limit: int) -> dict[str, Any]:
        by_pos: dict[str, list[dict[str, Any]]] = {}
        for entry, how in found:
            for sense in self.db.execute(
                """SELECT s.sense_id, s.synset_id, s.number, y.definition, y.examples, y.members, y.ili
                   FROM sense s JOIN synset y ON y.synset_id = s.synset_id WHERE s.entry_id = ? ORDER BY s.number""",
                (entry["entry_id"],),
            ):
                synonyms = [m.removeprefix("oewn-").rsplit("-", 1)[0].replace("_", " ") for m in sense["members"].split()]
                by_pos.setdefault(POS.get(entry["pos"], entry["pos"]), []).append({
                    "lemma": entry["lemma"], "found_as": how, "sense_number": sense["number"], "sense_id": sense["sense_id"],
                    "synset_id": sense["synset_id"], "ili": sense["ili"], "definition": sense["definition"],
                    "examples": json.loads(sense["examples"]),
                    "also_said": [s for s in synonyms if s.casefold() != entry["lemma"].casefold()],
                })  # fmt: skip
        total = sum(len(items) for items in by_pos.values())
        return {"senses_total": total, "by_part_of_speech": {pos: items[:limit] for pos, items in by_pos.items()},
                "parts_of_speech": sorted(by_pos)}  # fmt: skip

    def _entries(self, text: str, pos: str | None) -> list[tuple[sqlite3.Row, str]]:
        key = _key(text)
        seen: dict[str, tuple[sqlite3.Row, str]] = {}

        def add(rows, how):
            for row in rows:
                if (pos is None or row["pos"] == pos or (pos == "a" and row["pos"] == "s")) and row["entry_id"] not in seen:
                    seen[row["entry_id"]] = (row, how)

        add(self.db.execute("SELECT * FROM entry WHERE lemma_key = ?", (key,)), "as written")
        add(self.db.execute("SELECT e.* FROM form f JOIN entry e ON e.entry_id = f.entry_id WHERE f.form_key = ?", (key,)),
            "an inflected form WordNet lists")  # fmt: skip
        if key in ARCHAIC:
            add(self.db.execute("SELECT * FROM entry WHERE lemma_key = ?", (ARCHAIC[key],)),
                f"an Early Modern English form of {ARCHAIC[key]} (a stated table, not WordNet)")  # fmt: skip
        if " " not in key:
            # A word found as written is also tried without an ending (redeemed: an adjective, and redeem), but
            # only for a stem long enough not to be noise (need is not nee).
            shortest = 4 if seen else 2
            for ending, replacement in SUFFIXES:
                stem = key[: -len(ending)] + replacement
                if key.endswith(ending) and len(stem) >= shortest:
                    before = len(seen)
                    add(self.db.execute("SELECT * FROM entry WHERE lemma_key = ?", (stem,)),
                        f"by removing -{ending}" + (f" and adding -{replacement}" if replacement else ""))  # fmt: skip
                    if len(seen) > before:
                        break
        return list(seen.values())


def _key(text: str) -> str:
    return " ".join(text.replace("_", " ").casefold().split())
