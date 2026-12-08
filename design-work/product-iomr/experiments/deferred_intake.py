"""Host-independent controls for bounded deferred semantic intake."""

from dataclasses import dataclass
from typing import Literal

from tirzah.experimental.consumer import Ref, Span


@dataclass(frozen=True)
class Occurrence:
    """Evidence and host-declared routing for a disclosed expression."""

    evidence: Span
    language: str
    expression: str
    scope: str
    context: str


def next_batch(occurrences, handled, *, scope, limit):
    """Group only authorised matching contexts and preserve each exact occurrence."""
    if limit < 1:
        raise ValueError("A batch must allow at least one term")
    groups = {}
    for item in occurrences:
        if item.scope != scope or item in handled:
            continue
        key = item.language, item.expression, item.context
        if key not in groups and len(groups) == limit:
            continue
        groups.setdefault(key, {})[item] = None
    return tuple(tuple(group) for group in groups.values())


@dataclass(frozen=True)
class Evolution:
    """An explicit governed change, carrying references for reconsideration."""

    scope: str
    kind: Literal["maturation", "shift"]
    previous: Ref
    current: Ref

    @property
    def identity(self):
        return self.scope, self.previous, self.current


def evolution_receipt(scope, kind, previous, current):
    """Expose a governed change once an exact new revision exists."""
    if kind in {"maturation", "shift"} and previous != current:
        return Evolution(scope, kind, previous, current)
    return None
