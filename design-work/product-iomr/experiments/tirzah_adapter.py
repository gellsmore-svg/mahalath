"""Translate the field fixture through Tirzah's public experimental v1 API."""

import json
from dataclasses import dataclass

from tirzah.experimental.consumer import API_VERSION, Ref, Rule, Span

from mahalath.db.models import DefinitionVersion


SCOPE = "field-lexicon"
RULES = (
    Rule("adopted_entry", "meaning", "language"),
    Rule("definition", "meaning", "definition_line"),
    Rule("in_context", "assertion", "context"),
    Rule("partial_overlap", "meaning", "meaning"),
    Rule("disputed_candidate", "candidate", "language"),
)


@dataclass(frozen=True)
class DefinitionRefs:
    assertion: Ref
    line: Ref
    text: Ref
    provenance: Ref


class FieldAdapter:
    """Hold caller-supplied storage scope and translate only fixture fields."""

    def __init__(self, scope=SCOPE):
        if API_VERSION != 1:
            raise ValueError("The field adapter requires Tirzah consumer API v1")
        self.scope = scope

    def configure(self, change):
        contract = change.contract("field-rules", self.scope, RULES, portable=True)
        change.adopt_contract(self.scope, contract)

    def entry(self, change, entry, language):
        if entry.status != "accepted" or language.key != f"language-{entry.language}":
            raise ValueError("Expected an adopted entry in its own language")
        key = entry.mpl_label
        meaning = change.entity(key, self.scope, "meaning", portable=True)
        metadata = entry.model_dump_json(exclude={"definitions"})
        record = change.source(f"entry-{key}", self.scope, metadata, portable=True)
        adoption = change.assertion(
            f"adopted-{key}", self.scope, "adopted_entry", meaning, language,
            ((Span(record, 0, len(metadata)),),), portable=True,
        )
        return meaning, adoption

    def context(self, change, context):
        key = f"context-{context.context_id}"
        entity = change.entity(key, self.scope, "context", portable=True)
        text = context.model_dump_json()
        source = change.source(key, self.scope, text, portable=True)
        return entity, Span(source, 0, len(text))

    def definition(self, change, meaning, version, evidence, *, prior=None):
        key = f"definition-{meaning.key}-{version.context_id or 'unframed'}"
        line = prior.line if prior else change.entity(key, self.scope, "definition_line", portable=True)
        text = change.source(
            key, self.scope, version.text, prior=prior.text if prior else None, portable=True,
        )
        metadata = version.model_dump_json(exclude={"text"})
        provenance = change.source(
            f"provenance-{key}", self.scope, metadata,
            prior=prior.provenance if prior else None, portable=True,
        )
        assertion = change.assertion(
            key, self.scope, "definition", meaning, line,
            ((Span(text, 0, len(version.text)), Span(provenance, 0, len(metadata)), evidence),),
            prior=prior.assertion if prior else None, portable=True,
        )
        return DefinitionRefs(assertion, line, text, provenance)

    def bind_context(self, change, definition, context):
        entity, evidence = context
        return change.assertion(
            f"in-{definition.assertion.key}", self.scope, "in_context",
            definition.assertion, entity, ((evidence,),), portable=True,
        )

    def overlap(self, change, mapping, source_meaning, target_meaning, source_def, target_def):
        if (mapping.relationship != "partial_overlap" or mapping.status != "accepted"
                or (mapping.source_label, mapping.target_label) != (source_meaning.key, target_meaning.key)):
            raise ValueError("Expected an accepted partial overlap between these meanings")
        key = f"overlap-{mapping.mapping_id}"
        metadata = mapping.model_dump_json()
        source = change.source(key, self.scope, metadata, portable=True)
        return change.assertion(
            key, self.scope, "partial_overlap", source_meaning, target_meaning,
            ((source_def.assertion, target_def.assertion, Span(source, 0, len(metadata))),),
            portable=True,
        )

    def disputed(self, change, candidate, language):
        if candidate.reason != "conflict":
            raise ValueError("Expected a disputed candidate")
        key = f"candidate-{candidate.decision_log_id}"
        entity = change.entity(key, self.scope, "candidate", portable=True)
        metadata = candidate.model_dump_json()
        source = change.source(key, self.scope, metadata, portable=True)
        return change.assertion(
            key, self.scope, "disputed_candidate", entity, language,
            ((Span(source, 0, len(metadata)),),), portable=True,
        )


def read_definition(engine, principal, assertion):
    record = engine.read(principal, assertion)
    if record["relation"] != "definition":
        raise ValueError("Expected a definition assertion")
    body, provenance, _ = record["ground_groups"][0]
    metadata = json.loads(engine.read(principal, Ref(*provenance["ref"]))["text"])
    return DefinitionVersion(text=engine.read(principal, Ref(*body["ref"]))["text"], **metadata)
