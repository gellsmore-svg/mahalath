"""Optional host contract for semantic occurrences, results and reconsideration.

The host supplies only disclosed source material. These values carry references
between lifecycle stages; admission, access checks, scheduling and durable
acknowledgement belong to callers implementing those operations.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class OccurrenceRef:
    scope: str
    source_id: str
    source_revision: str
    start: int
    end: int
    language: str
    context_id: str

    def __post_init__(self):
        if not all((self.scope, self.source_id, self.source_revision, self.language, self.context_id)):
            raise ValueError("An occurrence needs exact source, scope, language and context")
        if self.start < 0 or self.end <= self.start:
            raise ValueError("An occurrence needs a nonempty source span")


@dataclass(frozen=True)
class DefinitionRef:
    scope: str
    meaning_id: str
    revision: str

    def __post_init__(self):
        if not all((self.scope, self.meaning_id, self.revision)):
            raise ValueError("A definition reference needs scope, identity and exact revision")


@dataclass(frozen=True)
class SemanticResult:
    occurrence: OccurrenceRef
    state: Literal["existing", "ambiguous", "deferred"]
    candidates: tuple[DefinitionRef, ...] = ()
    grounds: tuple[OccurrenceRef, ...] = ()

    def __post_init__(self):
        if self.state not in {"existing", "ambiguous", "deferred"}:
            raise ValueError("Unknown semantic result state")
        if self.state == "existing" and (len(self.candidates) != 1 or not self.grounds):
            raise ValueError("An applicable existing meaning needs one exact definition and grounds")
        if any(ref.scope != self.occurrence.scope for ref in (*self.candidates, *self.grounds)):
            raise ValueError("Result references must belong to the disclosed scope")


@dataclass(frozen=True)
class ContextualReading:
    """Read-only assessment relating a disclosed occurrence to a disclosed lexicon."""

    occurrence: OccurrenceRef
    source_sha256: str
    meaning_scope: str
    state: Literal["existing", "ambiguous", "deferred"]
    candidates: tuple[DefinitionRef, ...] = ()

    def __post_init__(self):
        if not self.source_sha256 or not self.meaning_scope:
            raise ValueError("A contextual reading needs a source digest and meaning scope")
        count = len(self.candidates)
        state = "existing" if count == 1 else "ambiguous" if count else "deferred"
        if self.state != state or any(ref.scope != self.meaning_scope for ref in self.candidates):
            raise ValueError("Reading state and candidates must agree within the disclosed meaning scope")


@dataclass(frozen=True)
class EvolutionEvent:
    kind: Literal["maturation", "shift"]
    previous: DefinitionRef
    current: DefinitionRef
    grounds: tuple[OccurrenceRef, ...]

    def __post_init__(self):
        if self.kind not in {"maturation", "shift"} or self.previous == self.current:
            raise ValueError("An evolution needs a change between exact revisions")
        if not self.grounds or any(
            ref.scope != self.previous.scope for ref in (self.current, *self.grounds)
        ):
            raise ValueError("Evolution requires grounds in the same disclosed scope")
        if self.kind == "maturation" and self.previous.meaning_id != self.current.meaning_id:
            raise ValueError("Maturation retains meaning identity")

    @property
    def acknowledgement_key(self):
        return self.previous, self.current


@dataclass(frozen=True)
class SupersessionCandidate:
    """Scope-specific review of two coexisting exact definitions."""

    previous: DefinitionRef
    successor: DefinitionRef
    grounds: tuple[OccurrenceRef, ...]
    rationale: str
