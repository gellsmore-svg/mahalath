"""Whether a meaning applies somewhere: the general model, without its host's subjects.

A lexicon says what a meaning is. Whether that meaning is what a particular
word, phrase or passage carries is a separate judgement, made by the product
that owns the text (Ed, for the Bible). Mahalath owns the shape of that
judgement and the rules for reading its history; the host owns the subjects it
names, the evidence it cites and where the claims are kept.

Six things are kept apart:

- the *lexical identity* is the host's (a lemma, a form); it is not named here;
- the *meaning* is a lexicon's label (``lexicon_id`` and ``label``);
- a *revision* of that meaning is one articulation; a claim records the
  revisions that stood when it was made (``judged_against``), so a later
  rewording shows the claim as made against earlier wording, without undoing it;
- *evidence* is a list of typed citations, each with what it shows;
- the *claim* says that the meaning applies to one subject, or only resembles
  what the subject carries; similarity is never counted as the meaning applying;
- the *standing* of a claim is read from its history: a claim is revised by a
  later claim that names it, and withdrawn by a withdrawal that names it.
  Nothing is deleted.

Nothing here approves a claim. ``settled`` means the claimant judges the
question answered for now; it is not an authority's verdict.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable

STANDINGS = ("proposed", "settled", "contested")
FITS = ("applies", "resembles")
EVIDENCE_KINDS = (
    "context",
    "parallel",
    "grammar",
    "rendering",
    "reference_source",
    "contrast",
    "other",
)


class ApplicabilityError(ValueError):
    """A claim that the model cannot hold as given."""


@dataclass(frozen=True, slots=True)
class Evidence:
    kind: str
    ref: str
    shows: str

    def to_dict(self) -> dict[str, str]:
        return {"kind": self.kind, "ref": self.ref, "shows": self.shows}

    @classmethod
    def from_dict(cls, data: Any) -> "Evidence":
        if isinstance(data, str):
            return cls("other", "", _text(data, "evidence"))
        if not isinstance(data, dict):
            raise ApplicabilityError("evidence is an object with kind, ref and shows")
        kind = data.get("kind", "other")
        if kind not in EVIDENCE_KINDS:
            raise ApplicabilityError(f"evidence kind is one of: {', '.join(EVIDENCE_KINDS)}")
        return cls(kind, str(data.get("ref", "")).strip(), _text(data.get("shows", ""), "what the evidence shows"))


@dataclass(frozen=True, slots=True)
class Claim:
    """That one meaning applies to (or only resembles) one subject the host names."""

    subject: str
    lexicon_id: str
    label: str
    standing: str
    basis: str
    fit: str = "applies"
    judged_against: tuple[str, ...] = ()
    evidence: tuple[Evidence, ...] = field(default_factory=tuple)
    revises: str | None = None

    @property
    def claim_id(self) -> str:
        body = json.dumps(self._body(), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return "applicability:" + hashlib.sha256(body.encode("utf-8")).hexdigest()[:24]

    def _body(self) -> dict[str, Any]:
        return {
            "subject": self.subject,
            "lexicon_id": self.lexicon_id,
            "label": self.label,
            "standing": self.standing,
            "basis": self.basis,
            "fit": self.fit,
            "judged_against": list(self.judged_against),
            "evidence": [item.to_dict() for item in self.evidence],
            "revises": self.revises,
        }

    def to_dict(self) -> dict[str, Any]:
        return {"claim_id": self.claim_id, **self._body()}

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, subject: str | None = None) -> "Claim":
        """Read a claim, including one written before claims carried revisions or evidence."""
        standing = data.get("standing", "proposed")
        if standing not in STANDINGS:
            raise ApplicabilityError(f"a standing is one of: {', '.join(STANDINGS)}")
        fit = data.get("fit", "applies")
        if fit not in FITS:
            raise ApplicabilityError(f"a fit is one of: {', '.join(FITS)}")
        return cls(
            subject=_text(subject or data.get("subject"), "subject"),
            lexicon_id=_text(data.get("lexicon_id"), "lexicon id"),
            label=_text(data.get("label"), "label"),
            standing=standing,
            basis=_text(data.get("basis", ""), "basis"),
            fit=fit,
            judged_against=tuple(data.get("judged_against") or ()),
            evidence=tuple(Evidence.from_dict(item) for item in data.get("evidence") or ()),
            revises=data.get("revises"),
        )


def claim(
    lexicon,
    *,
    subject: str,
    label: str,
    basis: str,
    standing: str = "proposed",
    fit: str = "applies",
    revision: str | None = None,
    evidence: Iterable[Any] = (),
    revises: str | None = None,
) -> Claim:
    """Build a claim against a lexicon, checking the meaning and pinning its wording.

    With ``revision`` the claim is judged against that articulation, which must
    belong to the label. Without it the claim is judged against every
    articulation standing now: one, or several rivals, since a judgement that
    the meaning applies does not choose between rival wordings of it.
    """
    if lexicon.get_entry(label) is None:
        raise ApplicabilityError(f"{label} is not a meaning in lexicon {lexicon.lexicon_id}")
    if revision is not None:
        found = lexicon.revision(revision)
        if found is None or found.label != label:
            raise ApplicabilityError(f"{revision} is not an articulation of {label}")
        pinned = (revision,)
    else:
        pinned = tuple(item.revision_id for item in lexicon.standing(label))
    return Claim.from_dict(
        {
            "subject": subject,
            "lexicon_id": lexicon.lexicon_id,
            "label": label,
            "standing": standing,
            "basis": basis,
            "fit": fit,
            "judged_against": list(pinned),
            "evidence": list(evidence),
            "revises": revises,
        }
    )


def current(history: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """What stands for one subject, read from its whole history.

    ``history`` holds events in the order they were recorded, each
    ``{"claim": Claim, "withdrawn": reason or None}``. A claim named by a later
    claim's ``revises`` is replaced; a withdrawn claim stops standing. Both stay
    in ``history``. The answer says whether one meaning applies, several are
    contested, or none, and keeps resemblances apart from applications.
    """
    events = list(history)
    revised = {event["claim"].revises for event in events if event["claim"].revises}
    standing = [
        event["claim"]
        for event in events
        if event["claim"].claim_id not in revised and not event.get("withdrawn")
    ]
    applies = [item for item in standing if item.fit == "applies"]
    by_lexicon = {
        lexicon_id: _state([item for item in applies if item.lexicon_id == lexicon_id])
        for lexicon_id in sorted({item.lexicon_id for item in applies})
    }
    if not by_lexicon:
        state = "unassigned"
    elif len(by_lexicon) == 1:
        state = next(iter(by_lexicon.values()))
    else:
        state = "in several lexicons"
    return {
        "state": state,
        "by_lexicon": by_lexicon,
        "applies": [item.to_dict() for item in applies],
        "resembles": [item.to_dict() for item in standing if item.fit == "resembles"],
        "history": [
            {
                **event["claim"].to_dict(),
                "now": "withdrawn"
                if event.get("withdrawn")
                else "revised"
                if event["claim"].claim_id in revised
                else "standing",
                **({"withdrawal_reason": event["withdrawn"]} if event.get("withdrawn") else {}),
            }
            for event in events
        ],
        "resemblance_is_not_application": True,
    }


def _state(applies: list[Claim]) -> str:
    """One lexicon's state: one settled meaning, one meaning not settled, or several."""
    labels = {item.label for item in applies}
    if len(labels) > 1:
        return "contested"
    standings = {item.standing for item in applies}
    if standings == {"settled"}:
        return "settled"
    return standings.pop() if len(standings) == 1 else "contested"


def check_addition(existing: Iterable[Claim], added: Iterable[Claim]) -> None:
    """Refuse a set of standing claims in which a settled meaning has a rival.

    One subject may carry one settled meaning in each lexicon. Two meanings of one
    lexicon may both be claimed only as contested (or proposed); a resemblance
    never competes, and meanings in different lexicons (an English and a Hebrew
    one, say) describe different things and do not compete.
    """
    by_subject: dict[tuple[str, str], list[Claim]] = defaultdict(list)
    replaced = {item.revises for item in added if item.revises}
    for item in [*existing, *added]:
        if item.claim_id not in replaced and item.fit == "applies":
            by_subject[(item.subject, item.lexicon_id)].append(item)
    for (subject, lexicon_id), items in by_subject.items():
        if len({x.label for x in items}) > 1 and any(x.standing == "settled" for x in items):
            raise ApplicabilityError(
                f"{subject} would have more than one meaning in lexicon {lexicon_id}; "
                "mark each claim contested or withdraw one"
            )


def stale(lexicon, item: Claim) -> dict[str, Any]:
    """Whether the meaning has been reworded since the claim was made.

    A claim stays as made. This says only which of the wordings it was judged
    against still stand, so a reader can re-examine it.
    """
    now = [revision.revision_id for revision in lexicon.standing(item.label)]
    return {
        "judged_against": list(item.judged_against),
        "standing_now": now,
        "reworded_since": bool(item.judged_against) and not set(item.judged_against) <= set(now),
        "judged_against_unknown": not item.judged_against,
    }


def _text(value: Any, name: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise ApplicabilityError(f"a claim needs a {name}")
    return text
