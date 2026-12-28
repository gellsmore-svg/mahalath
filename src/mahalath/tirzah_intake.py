"""Semantic intake and evolution persisted through Tirzah (M1, 9 December 2026).

Mahalath decides how an occurrence relates to existing meanings; Tirzah stores
the authorised input, meaning identities and revisions, and durable
reconsideration work. The trusted host supplies the engine, the principal and
its grants, and runs reconsideration (for example through Abigail's quiet
worker). Mahalath keeps no queue, store or scheduler of its own.

Requires a Tirzah checkout exposing experimental consumer API v1 with the
``typed-attributes``, ``scoped-discovery``/``discovery-paging``,
``attested-speaker`` and ``work-records`` features.

Rules kept here:
- A definition is admitted only with exact occurrence grounds that Tirzah
  verifies against the stored input bytes. Model output alone admits nothing.
- Same meaning (maturation) is a new revision of the same identity; a shift is
  a new identity linked to the previous one by a grounded ``shifted_from``.
- Homonyms are scoped: meanings in another scope never make an occurrence
  ambiguous here.
- Each evolution requests reconsideration once: the work key derives from the
  event's acknowledgement key, so re-delivery after a restart writes nothing.
- Tirzah keys are global across a store, so every key Mahalath creates is
  prefixed with its scope.
"""

from __future__ import annotations

from hashlib import sha256

import hashlib
import json
import re

from .semantic_intake import (
    ContextualReading,
    DefinitionRef,
    EvolutionEvent,
    OccurrenceRef,
    SemanticResult,
    SupersessionCandidate,
)

REQUIRED_FEATURES = {"typed-attributes", "discovery-paging", "attested-speaker", "work-records"}
# ``sense`` is the short description. The rest is optional, so that meanings from before it was added stay valid.
FULLER = ("definition", "usage", "aliases")
MEANING_TYPES = {
    "meaning": {
        "attributes": {
            "label": {"type": "string", "required": True},
            "sense": {"type": "string", "required": True},
            **{name: {"type": "string", "required": False} for name in FULLER},
        }
    }
}
SET_ASIDE = "set_aside"  # the standing of a sense that another replaces in one context
PAGES = 16  # of 32 meanings, at most, are looked through at once


def names(attributes: dict) -> set[str]:
    """Every expression that a meaning goes by, without regard to case."""
    return {name.casefold() for name in (attributes.get("label", ""), *attributes.get("aliases", "").split("\n")) if name}


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.casefold()).strip("-")
    if not slug:
        raise ValueError("A label needs letters or digits")
    return slug[:48]


def work_key(event: EvolutionEvent) -> str:
    """Stable Tirzah work key for one evolution's acknowledgement key."""
    previous, current = event.acknowledgement_key
    material = json.dumps(
        [event.kind, [previous.scope, previous.meaning_id, previous.revision], [current.scope, current.meaning_id, current.revision]]
    )
    return "reconsider-" + hashlib.sha256(material.encode()).hexdigest()[:40]


class TirzahLexicon:
    """Mahalath's view of one disclosed scope held in a Tirzah engine."""

    def __init__(self, engine, principal: str, scope: str, *, language: str = "en"):
        from tirzah.experimental.consumer import API_VERSION
        from tirzah.experimental.features import API_FEATURES

        if API_VERSION != 1 or not REQUIRED_FEATURES <= API_FEATURES:
            raise RuntimeError("The Tirzah checkout lacks the required experimental features")
        self.engine = engine
        self.principal = principal
        self.scope = scope
        self.language = language

    # --- Tirzah plumbing --------------------------------------------------

    def key(self, name: str) -> str:
        """Scope-prefixed Tirzah key (Tirzah keys are store-global)."""
        key = f"{_slug(self.scope)[:30]}__{name}"
        if len(key) > 80:
            key = key[:59] + "-" + hashlib.sha256(key.encode()).hexdigest()[:20]
        return key

    def _edit(self):
        return self.engine.edit(self.principal, self.engine.revision(self.principal, self.scope))

    @staticmethod
    def _ref(kind: str, key: str, revision):
        from tirzah.experimental.consumer import Ref

        return Ref(kind, key, int(revision))

    def configure(self) -> None:
        """Adopt the strict meaning contract in this scope (needs a configure grant).

        A scope configured before fuller definitions existed is brought up to date. Its meanings are left as they are.
        """
        from tirzah.experimental.consumer import Rule, Unavailable

        try:
            prior = self.engine.latest(self.principal, self.scope, "contract", self.key("meanings"))
        except Unavailable:
            prior = None
        if prior and self.engine.read(self.principal, prior).get("types") == MEANING_TYPES:
            return
        with self._edit() as change:
            contract = change.contract(
                self.key("meanings"), self.scope, (Rule("shifted_from", "meaning", "meaning"),), types=MEANING_TYPES, prior=prior
            )
            change.adopt_contract(self.scope, contract)

    # --- Input and occurrences -------------------------------------------

    def record_input(self, key: str, text: str, *, speaker: str | None = None):
        """Store one whole authorised input revision; ``speaker`` is host-attested."""
        with self._edit() as change:
            return change.source(self.key(key), self.scope, text, speaker=speaker)

    def occurrences(self, source, expression: str, context_id: str) -> tuple[OccurrenceRef, ...]:
        """Every exact, case-insensitive, word-bounded occurrence of ``expression``."""
        record = self.engine.read(self.principal, source)
        if source.kind != "source" or record["scope"] != self.scope:
            raise ValueError("Source is outside the lexicon scope")
        text = record["text"]
        pattern = re.compile(r"(?<!\w)" + re.escape(expression) + r"(?!\w)", re.IGNORECASE)
        return tuple(
            OccurrenceRef(self.scope, source.key, str(source.revision), m.start(), m.end(), self.language, context_id)
            for m in pattern.finditer(text)
        )

    def _verify(self, grounds: tuple[OccurrenceRef, ...], label: str | None = None) -> tuple:
        from tirzah.experimental.consumer import Span

        if not grounds:
            raise ValueError("Semantic changes need exact occurrence grounds")
        spans = []
        for ground in grounds:
            if ground.scope != self.scope:
                raise ValueError("Grounds must come from this disclosed scope")
            span = Span(self._ref("source", ground.source_id, ground.source_revision), ground.start, ground.end)
            record = self.engine.read(self.principal, span.source)
            if record["scope"] != self.scope:
                raise ValueError("Source is outside the lexicon scope")
            quoted = self.engine.read_span(self.principal, span)["text"]  # raises Unavailable if denied/absent
            if label is not None and quoted.casefold() != label.casefold():
                raise ValueError("A ground must quote the label it supports")
            spans.append(span)
        return tuple(spans)

    # --- Meanings ---------------------------------------------------------

    def meanings_for(self, label: str) -> tuple[DefinitionRef, ...]:
        """Current meanings in this scope that go by this expression, by exact revision."""
        found, after = [], None
        while True:
            page = self.engine.page_latest(self.principal, self.scope, "entity", after=after)
            for ref in page["refs"]:
                record = self.engine.read(self.principal, ref)
                attributes = record.get("attributes") or {}
                if record["type"] == "meaning" and label.casefold() in names(attributes):
                    found.append(DefinitionRef(self.scope, ref.key, str(ref.revision)))
            after = page["next"]
            if after is None:
                return tuple(found)

    def sense(self, definition: DefinitionRef) -> dict:
        if definition.scope != self.scope:
            raise ValueError("Definition is outside the lexicon scope")
        record = self.engine.read(self.principal, self._ref("entity", definition.meaning_id, definition.revision))
        if record["scope"] != self.scope or record["type"] != "meaning":
            raise ValueError("Definition is outside the lexicon scope")
        return dict(record["attributes"])

    def resolve(
        self, occurrence: OccurrenceRef, *, applicable: tuple[DefinitionRef, ...] | None = None,
    ) -> SemanticResult:
        """Resolve against current senses or explicit contextual selections by the host.

        An explicit selection can quote an earlier revision. The lexicon verifies
        scope and label; the host owns the judgement of contextual applicability.
        """
        label = self.engine.read_span(
            self.principal,
            self._verify((occurrence,))[0],
        )["text"]
        if applicable is None:
            candidates = self.meanings_for(label)
        else:
            candidates = tuple(dict.fromkeys(applicable))
            if any(label.casefold() not in names(self.sense(ref)) for ref in candidates):
                raise ValueError("An applicable meaning must match the exact expression")
        if len(candidates) == 1:
            return SemanticResult(occurrence, "existing", candidates, (occurrence,))
        if candidates:
            return SemanticResult(occurrence, "ambiguous", candidates, (occurrence,))
        return SemanticResult(occurrence, "deferred", (), (occurrence,))

    def resolve_span(
        self, span, *, source_scope: str, context_id: str, applicable: tuple[DefinitionRef, ...] | None = None,
    ) -> ContextualReading:
        """Assess an exact source occurrence under a separately authorised lexicon.

        Without host-supplied applicability, report current matching expressions
        as candidates. An explicit selection may retain an exact historical
        definition. This read never admits, supersedes or schedules anything.
        """
        from tirzah.experimental.consumer import Span, Unavailable
        from tirzah.experimental.features import API_FEATURES

        if "exact-batch-reads" not in API_FEATURES:
            raise RuntimeError("Contextual span resolution needs Tirzah exact batch reads")
        if not isinstance(span, Span):
            raise ValueError("Expected an exact source span")
        scopes = (source_scope, self.scope)
        source, = self.engine.read_exact(self.principal, span.source, scopes=scopes)
        if source["scope"] != source_scope or span.end > len(source["text"]):
            raise Unavailable("Requested material is unavailable.")
        label = source["text"][span.start:span.end].casefold()
        if applicable is None:
            candidates = self.meanings_for(label)
        else:
            candidates = tuple(dict.fromkeys(applicable))
        if any(ref.scope != self.scope for ref in candidates):
            raise Unavailable("Requested material is unavailable.")
        refs = tuple(self._ref("entity", ref.meaning_id, ref.revision) for ref in candidates)
        source, *meanings = self.engine.read_exact(self.principal, span.source, *refs, scopes=scopes)
        for record in meanings:
            if record["scope"] != self.scope or record["type"] != "meaning":
                raise Unavailable("Requested material is unavailable.")
            if label not in names(record["attributes"]):
                raise ValueError("An applicable meaning must match the exact expression")
        occurrence = OccurrenceRef(
            source_scope, span.source.key, str(span.source.revision), span.start, span.end, self.language, context_id,
        )
        state = "existing" if len(candidates) == 1 else "ambiguous" if candidates else "deferred"
        return ContextualReading(occurrence, source["sha256"], self.scope, state, candidates)

    def discover_context(self, span, *, source_scope: str, context_id: str, limit: int = 4) -> dict:
        """Find exact candidate definitions in a bounded, already disclosed excerpt."""
        from tirzah.experimental.consumer import Span, Unavailable

        if not isinstance(span, Span) or type(limit) is not int or not 1 <= limit <= 8:
            raise ValueError("Supply an exact span and a result bound from one to eight.")
        scopes = (source_scope, self.scope)
        source, = self.engine.read_exact(self.principal, span.source, scopes=scopes, current=True)
        if source["scope"] != source_scope or span.end > len(source["text"]):
            raise Unavailable("Requested material is unavailable.")
        page, definitions = self._current()
        source, = self.engine.read_exact(self.principal, span.source, scopes=scopes, current=True)
        return self._matches(
            source["text"][span.start:span.end], page, definitions, limit,
            {"source": span.source.data(), "sha256": source["sha256"], "context": context_id},
            offset=span.start,
        )

    def discover_visible(self, text: str, *, context_id: str, limit: int = 4) -> dict:
        """Find lexical candidates in visible text supplied by an authorised host.

        Offsets and digest name the supplied text. This call does not record that
        text, accept an applicable meaning, or modify the lexicon.
        """
        if not isinstance(text, str) or len(text) > 8000 or not context_id or type(limit) is not int or not 1 <= limit <= 8:
            raise ValueError("Supply bounded visible text, context and a result bound from one to eight")
        page, definitions = self._current()
        return self._matches(text, page, definitions, limit, {
            "source": None, "sha256": sha256(text.encode()).hexdigest(), "context": context_id,
        })

    def _current(self) -> tuple[dict, list[dict]]:
        """Current meanings up to a bound. ``next`` says whether there are more."""
        refs, definitions, after = [], [], None
        for _ in range(PAGES):
            page = self.engine.page_latest(self.principal, self.scope, "entity", after=after)
            refs += page["refs"]
            # Asked even for an empty page, since a scope that may not be read has to be refused and not shown as empty.
            definitions += self.engine.read_exact(self.principal, *page["refs"], scopes=(self.scope,), current=True)
            after = page["next"]
            if after is None:
                break
        return {"refs": refs, "next": after}, definitions

    def _matches(self, text, page, definitions, limit, occurrence, *, offset=0):
        labels = {}
        for ref, record in zip(page["refs"], definitions, strict=True):
            if record["scope"] == self.scope and record["type"] == "meaning":
                for label in names(record["attributes"]):
                    labels.setdefault(label, []).append((ref, record["attributes"]["sense"]))
        matches = {}
        for label, candidates in labels.items():
            for match in re.finditer(r"(?<!\w)" + re.escape(label) + r"(?!\w)", text, re.IGNORECASE):
                matches[(match.start(), match.end())] = candidates
        found = []
        end_of_last = 0
        for (start, end), candidates in sorted(matches.items(), key=lambda item: (item[0][0], -item[0][1])):
            if start < end_of_last:
                continue
            if len(found) == limit:
                break
            end_of_last = end
            found.append({
                **occurrence, "start": offset + start, "end": offset + end, "expression": text[start:end],
                "meaning_scope": self.scope,
                "state": "candidate" if len(candidates) == 1 else "ambiguous",
                "definitions": [{"reference": ref.data(), "sense": sense} for ref, sense in candidates],
            })
        return {"candidates": found, "bounded": page["next"] is not None or len(matches) > len(found)}

    @staticmethod
    def _said(label: str, sense: str, definition, usage, aliases) -> dict:
        if isinstance(aliases, str) or any(not isinstance(name, str) or not name.strip() or "\n" in name for name in aliases):
            raise ValueError("Aliases are given as a list of short expressions")
        fuller = {"definition": definition, "usage": usage, "aliases": "\n".join(dict.fromkeys(name.strip() for name in aliases))}
        return {"label": label, "sense": sense, **{name: value for name, value in fuller.items() if value}}

    def admit(
        self, label: str, sense: str, grounds: tuple[OccurrenceRef, ...], *,
        definition: str | None = None, usage: str | None = None, aliases: tuple[str, ...] = (),
    ) -> DefinitionRef:
        """Host-authorised admission of a new meaning identity with verified grounds.

        ``sense`` is a short description. ``definition`` says it in full, ``usage`` when the expression is apt and when it
        is not, and ``aliases`` what else it goes by. The name of a relationship is an expression like any other.
        """
        self._verify(grounds, label)
        key, attributes = self._next_meaning_key(label), self._said(label, sense, definition, usage, aliases)
        with self._edit() as change:
            ref = change.entity(key, self.scope, "meaning", attributes=attributes)
        return DefinitionRef(self.scope, ref.key, str(ref.revision))

    def _next_meaning_key(self, label: str) -> str:
        existing = {ref.meaning_id for ref in self.meanings_for(label)}
        number = 1
        while self.key(f"meaning-{_slug(label)}-{number}") in existing or self._exists(
            self.key(f"meaning-{_slug(label)}-{number}")
        ):
            number += 1
        return self.key(f"meaning-{_slug(label)}-{number}")

    def _exists(self, key: str) -> bool:
        from tirzah.experimental.consumer import Unavailable

        try:
            self.engine.latest(self.principal, self.scope, "entity", key)
            return True
        except Unavailable:
            return False

    def mature(
        self, current: DefinitionRef, sense: str, grounds: tuple[OccurrenceRef, ...], *,
        definition: str | None = None, usage: str | None = None, aliases: tuple[str, ...] | None = None,
    ) -> EvolutionEvent:
        """Refine the same meaning: a new revision of the same identity. What is not given stays as it was."""
        held = self.sense(current)
        label = held["label"]
        attributes = self._said(label, sense, definition or held.get("definition"), usage or held.get("usage"),
                                held.get("aliases", "").split("\n") if aliases is None and held.get("aliases") else aliases or ())
        self._verify(grounds, label)
        with self._edit() as change:
            ref = change.entity(
                current.meaning_id,
                self.scope,
                "meaning",
                attributes=attributes,
                prior=self._ref("entity", current.meaning_id, current.revision),
            )
        return EvolutionEvent("maturation", current, DefinitionRef(self.scope, ref.key, str(ref.revision)), grounds)

    def shift(self, current: DefinitionRef, sense: str, grounds: tuple[OccurrenceRef, ...]) -> EvolutionEvent:
        """A changed meaning: a new identity linked to the previous one by grounded ``shifted_from``."""
        label = self.sense(current)["label"]
        spans = self._verify(grounds, label)
        key = self._next_meaning_key(label)
        with self._edit() as change:
            ref = change.entity(key, self.scope, "meaning", attributes={"label": label, "sense": sense})
            change.assertion(
                self.key(f"shift-{key.split('__', 1)[-1]}"),
                self.scope,
                "shifted_from",
                ref,
                self._ref("entity", current.meaning_id, current.revision),
                (spans,),
            )
        return EvolutionEvent("shift", current, DefinitionRef(self.scope, ref.key, str(ref.revision)), grounds)

    def propose_supersession(
        self, previous: DefinitionRef, successor: DefinitionRef,
        grounds: tuple[OccurrenceRef, ...], rationale: str,
    ) -> SupersessionCandidate:
        """Prepare scoped review input while leaving both exact meanings readable."""
        if previous.meaning_id == successor.meaning_id or not rationale.strip():
            raise ValueError("Supersession needs distinct meaning identities and a rationale")
        label = self.sense(previous)["label"]
        if self.sense(successor)["label"].casefold() != label.casefold():
            raise ValueError("Supersession candidates must concern the same expression")
        self._verify(grounds, label)
        return SupersessionCandidate(previous, successor, grounds, rationale)

    # --- How senses stand to one another ----------------------------------

    def relate(self, sense: DefinitionRef, other: DefinitionRef, label: str, meaning: str, *, because: str,
               context: str | None = None, perspective: str | None = None, standing: str = "stated", key: str | None = None):
        """Say in words how one sense stands to another. There is no list of allowed ways.

        It is a Tirzah relationship, so it has an identity, can mean different things in different contexts, and keeps
        every earlier wording. Give ``key`` to revise one, and leave it out for a further one.
        """
        from tirzah.experimental.features import API_FEATURES

        if "semantic-relationships-1" not in API_FEATURES:
            raise RuntimeError("Relating senses needs a Tirzah that keeps relationships")
        ends = [self._ref("entity", ref.meaning_id, ref.revision) for ref in (sense, other)]
        self.sense(sense), self.sense(other)
        prior = self.engine.latest(self.principal, self.scope, "relationship", key) if key else None
        if key is None:
            material = json.dumps([[ref.key for ref in ends], label, meaning, context, perspective])
            key = self.key("senses-" + hashlib.sha256(material.encode()).hexdigest()[:24])
        with self._edit() as change:
            return change.relationship(key, self.scope, *ends, label=label, meaning=meaning, because=because, context=context,
                                       perspective=perspective, standing=standing, prior=prior)

    def set_aside(self, sense: DefinitionRef, successor: DefinitionRef, *, context: str, because: str):
        """Prefer another sense in one named context. Everywhere else the earlier one holds as before."""
        if not isinstance(context, str) or not context.strip():
            raise ValueError("Say in which context. A sense is never set aside everywhere")
        if sense.meaning_id == successor.meaning_id:
            raise ValueError("Another sense has to take its place. Refining a sense is done with mature")
        return self.relate(sense, successor, "gives way here to", because, because=because, context=context, standing=SET_ASIDE)

    def senses_in(self, label: str, context: str | None = None) -> tuple[dict, ...]:
        """The senses of an expression, those set aside in this context last and marked, each with how it stands to others."""
        found = []
        for ref in self.meanings_for(label):
            related = self.engine.relationships_of(self.principal, self.scope, self._ref("entity", ref.meaning_id, ref.revision))
            aside = [{"context": account["context"], "because": account["meaning"], "in_favour_of": row["object"]}
                     for row in related["relationships"] if row["subject"][1] == ref.meaning_id
                     for account in row["accounts"] if account["standing"] == SET_ASIDE]
            here = context is not None and any(row["context"].casefold() == context.strip().casefold() for row in aside)
            found.append({"reference": ref, **self.sense(ref), "set_aside_here": here, "set_aside": aside,
                          "relationships": [row["ref"] for row in related["relationships"]], "more_relationships": related["next"] is not None})
        return tuple(sorted(found, key=lambda row: row["set_aside_here"]))

    # --- Reconsideration -------------------------------------------------

    def request_reconsideration(self, event: EvolutionEvent):
        """Record durable reconsideration once per evolution; re-delivery returns the same item."""
        trigger = self._ref("entity", event.current.meaning_id, event.current.revision)
        payload = {
            "kind": "reconsideration",
            "evolution": event.kind,
            "previous": [event.previous.meaning_id, event.previous.revision],
            "current": [event.current.meaning_id, event.current.revision],
        }
        with self._edit() as change:
            return change.work(work_key(event), self.scope, payload, trigger=trigger)
