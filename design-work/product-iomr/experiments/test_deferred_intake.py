from dataclasses import replace

from deferred_intake import Occurrence, next_batch
from tirzah.experimental.consumer import Ref, Span


def test_batch_retry_keeps_occurrence_provenance_and_context_distinctions():
    source = Ref("source", "notes", 1)
    field = Occurrence(Span(source, 0, 5), "en", "field", "shared", "farming")
    repeat = replace(field, evidence=Span(source, 13, 18))
    different = replace(field, evidence=Span(source, 31, 36), context="delivery form")
    revised_source = replace(field, evidence=Span(Ref("source", "notes", 2), 0, 5))
    private = replace(field, scope="restricted")
    pending = [private, field, different, field, repeat, revised_source]
    batch = next_batch(pending, set(), scope="shared", limit=1)
    assert batch == ((field, repeat, revised_source),)
    assert next_batch(pending, set(), scope="shared", limit=1) == batch
    handled = set(batch[0])
    assert next_batch(pending, handled, scope="shared", limit=1) == ((different,),)
    assert next_batch(pending, handled | {different}, scope="shared", limit=1) == ()
