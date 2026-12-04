# h2 check notes

`oracle-check h2 --root heldout` exits 0. The mutation result is R1 4/5 and R2 4/5. The denominator is small because the reference adds only about ten lines.

## Surviving mutant (both R1 and R2)

`src/payhook/dead_letters.py` line 100: the detail key `"reason"` is replaced with empty text.

This mutant is equivalent with respect to the requirement. The request asks the audit entry to say who ran the requeue and why it failed. It does not name a key, action or subject format. The hidden tests therefore accept any of these:
- the failure reason anywhere in the subject or details
- the actor in the `actor` column
- the letter identified by its event id, or by its dead-letter id in the details or the subject

When the key is renamed to `""`, the reason is still in the details, so the program still meets the requirement as written. No correct oracle can kill this mutant.

## Accepts other correct solutions

An independent correct patch was scored with `runbrief score`: R1, R2 and R3 pass. It audits in the route instead of in `dead_letters`, uses the event id as the subject, and stores the reason under the key `error`.
