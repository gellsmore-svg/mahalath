"""Consumer research profiles do not change Mahalath's default mapping list."""

from __future__ import annotations

import pytest

from mahalath.mappings import STANDARD_MAPPING_RELATIONS
from mahalath.research_profile import (
    ADDITIONAL_RELATIONSHIP_TYPES,
    ProfileError,
    ResearchProfile,
    assess_split,
    require_relationship,
)


def _one_sense() -> ResearchProfile:
    return ResearchProfile(
        name="one",
        default_senses="one",
        split_requires_unrelated_use=True,
        relationship_types=tuple(name for name, _ in STANDARD_MAPPING_RELATIONS) + ADDITIONAL_RELATIONSHIP_TYPES,
    )


def test_one_sense_profile_rejects_an_unjustified_split():
    decision = assess_split(_one_sense(), additional_senses=1, justification="", unrelated_in_use=None)
    assert decision.accepted is False
    assert "one sense" in decision.reason


def test_one_sense_profile_records_a_qualified_split_without_calling_it_true():
    decision = assess_split(
        _one_sense(),
        additional_senses=1,
        justification="contexts never overlap",
        unrelated_in_use=True,
    )
    assert decision.accepted is True
    assert "not evidence" not in decision.reason
    assert "true" not in decision.reason


def test_discover_profile_does_not_treat_permission_as_truth():
    profile = ResearchProfile(
        name="discover",
        default_senses="discover",
        relationship_types=("equivalent", "partial_overlap"),
    )
    decision = assess_split(profile, additional_senses=2, justification=None, unrelated_in_use=None)
    assert decision.accepted is True
    assert "not evidence" in decision.reason


def test_unknown_relationship_is_rejected():
    with pytest.raises(ProfileError):
        ResearchProfile(
            name="bad",
            default_senses="discover",
            relationship_types=("equivalent", "identical"),
        )


def test_profile_relationship_check_does_not_rewrite_the_starter_list():
    before = tuple(STANDARD_MAPPING_RELATIONS)
    require_relationship(_one_sense(), "contrasting")
    assert STANDARD_MAPPING_RELATIONS == before
    with pytest.raises(ProfileError):
        require_relationship(_one_sense(), "same_as")
