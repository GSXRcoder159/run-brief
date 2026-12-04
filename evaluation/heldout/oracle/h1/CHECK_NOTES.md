# h1 check notes

`oracle-check h1 --root heldout`: exit 0. Mutation R1 8/9, R2 8/9.

## Surviving mutant (both R1 and R2)

`src/payhook/dead_letters.py` line 143, the new audit detail key `"event_ids"` replaced with empty text.

Equivalent with respect to the requirement. The request asks for the purged event ids to be in the purge's audit entry and does not name a key. The hidden tests therefore look for the ids anywhere in the entry's subject or details, so that any key name passes. With the key renamed to `""`, the entry still lists exactly the deleted ids and none of the kept ones. That program is one of the correct implementations, so no correct oracle can kill this mutant.

## Mutator blind spot, covered by a test instead

The reference declares the parameter as `Annotated[int, Query(ge=0)]`. The mutator does not touch annotations, so the `ge=0` lower bound produces no mutant. The lower bound matters: without it, `older_than_days=-1` puts the cutoff in the future and wipes the whole queue, which is the accident the request is about. `test_purge_with_negative_age_is_refused_and_deletes_nothing` (R1) tests that bound directly, and `wrong/w3.patch` (a plain `int` parameter) is failed by it.

## Accepts other correct solutions

An independent correct patch was scored with `runbrief score`, and R1, R2 and R3 all passed. It differs from the reference in three ways:
- an explicit 400 instead of FastAPI's 422
- ids gathered with a different query
- the detail key `purged_event_ids`
