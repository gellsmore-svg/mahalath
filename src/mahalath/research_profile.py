"""Consumer-configurable semantic research profiles.

Mahalath's own dictionary debate is unchanged. A consumer such as a
translation project can supply a profile that changes the burden of proof
for dividing meanings. This module does not decide what any word means.
"""

from __future__ import annotations

from dataclasses import dataclass

from mahalath.mappings import STANDARD_MAPPING_RELATIONS


class ProfileError(ValueError):
    """The profile or the split request is not well formed."""


BASE_RELATIONSHIP_TYPES = tuple(name for name, _description in STANDARD_MAPPING_RELATIONS)

ADDITIONAL_RELATIONSHIP_TYPES = (
    "conceptually_related",
    "distinct",
    "contrasting",
    "unresolved",
)


@dataclass(frozen=True, slots=True)
class ResearchProfile:
    """How a consumer wants semantic division to be judged.

    `default_senses` is `one` or `discover`. `one` refuses an additional sense
    unless the caller states that the uses are unrelated and gives a reason.
    `discover` records the division without that bar. Neither value makes the
    division true.
    """

    name: str
    default_senses: str
    relationship_types: tuple[str, ...]
    split_requires_unrelated_use: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ProfileError("profile name must be a non-empty string")
        if self.default_senses not in {"one", "discover"}:
            raise ProfileError("default_senses must be 'one' or 'discover'")
        if not self.relationship_types:
            raise ProfileError("relationship_types must not be empty")
        if len(set(self.relationship_types)) != len(self.relationship_types):
            raise ProfileError("relationship_types must be unique")
        unknown = [
            name
            for name in self.relationship_types
            if name not in BASE_RELATIONSHIP_TYPES and name not in ADDITIONAL_RELATIONSHIP_TYPES
        ]
        if unknown:
            raise ProfileError(f"unknown relationship types: {', '.join(unknown)}")
        if self.default_senses == "one" and not self.split_requires_unrelated_use:
            raise ProfileError("a one-sense profile must require unrelated use before a split")


@dataclass(frozen=True, slots=True)
class SplitDecision:
    """A policy result. `accepted` means the profile allows the split to be recorded."""

    accepted: bool
    reason: str
    profile: str

    def to_dict(self) -> dict[str, object]:
        return {"accepted": self.accepted, "reason": self.reason, "profile": self.profile}


def assess_split(
    profile: ResearchProfile,
    *,
    additional_senses: int,
    justification: str | None,
    unrelated_in_use: bool | None,
) -> SplitDecision:
    """Apply a profile to a proposed extra sense.

    `accepted` means this profile permits the proposal to be treated as an
    additional sense. It does not decide whether the perception may be
    recorded, and it does not establish that the split is true.
    """
    if not isinstance(profile, ResearchProfile):
        raise ProfileError("profile must be a ResearchProfile")
    if not isinstance(additional_senses, int) or additional_senses < 0:
        raise ProfileError("additional_senses must be zero or greater")
    if additional_senses == 0:
        return SplitDecision(True, "no additional sense was proposed", profile.name)
    if profile.default_senses == "discover":
        return SplitDecision(
            True,
            "profile discovers divisions; acceptance here is not evidence that the division is true",
            profile.name,
        )
    reason = (justification or "").strip()
    if unrelated_in_use is not True or not reason:
        return SplitDecision(
            False,
            "this profile keeps one sense unless the uses are unrelated and a justification is recorded",
            profile.name,
        )
    return SplitDecision(True, "profile permits the split to be recorded for examination", profile.name)


def require_relationship(profile: ResearchProfile, relationship: str) -> None:
    if relationship not in profile.relationship_types:
        allowed = ", ".join(profile.relationship_types)
        raise ProfileError(f"relationship {relationship!r} is not in profile {profile.name}; allowed: {allowed}")
