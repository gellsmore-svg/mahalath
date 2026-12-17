"""Fill an English lexicon from Open English WordNet, for the lemmas asked for only.

Open English WordNet is derived from Princeton WordNet under the WordNet License
and developed under CC BY 4.0. Both must be credited; the attribution is kept in
the lexicon as a frame and in each articulation's exposition.

Each WordNet sense of a lemma becomes a meaning of its own, in WordNet's order,
with the synset definition as its codified statement and the synset's examples as
its explanation. These are WordNet's words, not Mahalath's research. An English
lexicon made this way describes English. It is never an authority over the
meaning of a Hebrew, Aramaic or Greek word.

Importing again finds the meanings already recorded and adds none twice.
"""

from __future__ import annotations

import gzip
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterable

from mahalath.dictionary import next_label
from mahalath.lexicon_store import Frame

FRAME = "source-oewn"
ATTRIBUTION = (
    "Open English WordNet ({version}), https://github.com/globalwordnet/english-wordnet. "
    "Derived from Princeton WordNet under the WordNet License (Princeton University) and developed by the "
    "Open English Wordnet team under the Creative Commons Attribution 4.0 International License. "
    "Definitions and examples recorded from it are WordNet's wording, not research."
)
POS = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective satellite", "r": "adverb"}


def read_wordnet(path: str | Path, lemmas: Iterable[str]) -> dict[str, Any]:
    """The senses of the given lemmas, in WordNet's order, with their synsets' definitions and examples."""
    wanted = {lemma.strip().casefold() for lemma in lemmas if lemma.strip()}
    if not wanted:
        raise ValueError("name at least one lemma")
    opener = gzip.open if str(path).endswith(".gz") else open
    senses: list[dict[str, Any]] = []
    synsets: dict[str, dict[str, Any]] = {}
    lexicon: dict[str, str] = {}
    with opener(path, "rb") as handle:
        for _event, element in ET.iterparse(handle, events=("end",)):
            tag = element.tag
            if tag == "LexicalEntry":
                lemma = element.find("Lemma")
                form = lemma.get("writtenForm", "") if lemma is not None else ""
                if form.casefold() in wanted:
                    for number, sense in enumerate(element.findall("Sense"), start=1):
                        senses.append({"lemma": form, "pos": lemma.get("partOfSpeech"), "sense_id": sense.get("id"),
                                       "synset": sense.get("synset"), "sense_number": number})  # fmt: skip
                element.clear()
            elif tag == "Synset":
                synsets[element.get("id")] = {
                    "definition": " ".join(" ".join((item.text or "").split()) for item in element.findall("Definition")).strip(),
                    "examples": [" ".join((item.text or "").split()) for item in element.findall("Example")],
                    "members": (element.get("members") or "").split(),
                }
                element.clear()
            elif tag == "Lexicon":
                lexicon = {"id": element.get("id", ""), "version": element.get("version", ""), "license": element.get("license", "")}
    found = []
    for sense in senses:
        synset = synsets.get(sense["synset"]) or {}
        found.append({**sense, "definition": synset.get("definition", ""), "examples": synset.get("examples", []),
                      "synonyms": [m.removeprefix("oewn-").rsplit("-", 1)[0].replace("_", " ") for m in synset.get("members", [])
                                   if m.removeprefix("oewn-").rsplit("-", 1)[0].replace("_", " ").casefold() != sense["lemma"].casefold()]})  # fmt: skip
    missing = sorted(wanted - {sense["lemma"].casefold() for sense in senses})
    return {"source": lexicon, "senses": found, "missing": missing}


def import_wordnet(store, path: str | Path, lemmas: Iterable[str], *, recorded_at: str) -> dict[str, Any]:
    """Record each sense of the lemmas as an English meaning. Returns what was added and what was already there."""
    read = read_wordnet(path, lemmas)
    version = read["source"].get("version") or "unknown"
    if read["source"].get("id") != "oewn":
        raise ValueError("this is not an Open English WordNet file")
    if not read["source"].get("license", "").endswith("creativecommons.org/licenses/by/4.0"):
        raise ValueError(f"unexpected licence {read['source'].get('license')!r}; nothing was imported")
    store.put_frame(Frame(name=FRAME, description=ATTRIBUTION.format(version=version)))
    known: dict[tuple[str, str], str] = {}
    for label in store.labels():
        entry = store.get_entry(label)
        for sense in entry.senses:
            known[(entry.term, sense.text)] = label
    added, present = [], []
    for sense in read["senses"]:
        if not sense["definition"]:
            continue
        text = _sentence(sense["definition"])
        if (sense["lemma"], text) in known:
            present.append({"label": known[(sense["lemma"], text)], "sense_id": sense["sense_id"]})
            continue
        label = next_label(store)
        examples = "; ".join(f"“{example}”" for example in sense["examples"])
        also = ", ".join(sense["synonyms"])
        explanation = " ".join(part for part in (f"Examples: {examples}." if examples else "", f"Said also with: {also}." if also else "") if part)
        exposition = (f"Open English WordNet {version}, {POS.get(sense['pos'], sense['pos'])} sense {sense['sense_number']} of "
                      f"'{sense['lemma']}': sense {sense['sense_id']}, synset {sense['synset']}. " + ATTRIBUTION.format(version=version))  # fmt: skip
        store.record_articulation(label=label, term=sense["lemma"], language="en", text=text, recorded_at=recorded_at,
                                  explanation=explanation, exposition=exposition)  # fmt: skip
        known[(sense["lemma"], text)] = label
        added.append({"label": label, "lemma": sense["lemma"], "pos": sense["pos"], "sense_id": sense["sense_id"], "codified": text})
    return {"source": read["source"], "added": added, "already_present": present, "missing": read["missing"],
            "frame": FRAME, "english_is_not_an_authority_over_original_meaning": True}  # fmt: skip


def _sentence(definition: str) -> str:
    text = definition.strip()
    return text[:1].upper() + text[1:] + ("" if text.endswith((".", "?", "!")) else ".")
