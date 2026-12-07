# T3.5 ambiguous-request recovery

This procedure is for a full teacher-generation request whose durable intent was
written before submission but whose response timed out without a saved HTTP
status, response ID, or request ID. It does not claim that the provider did or
did not process the request.

## Provider evidence

The [Responses retrieve endpoint](https://developers.openai.com/api/reference/resources/responses/methods/retrieve)
requires a response ID. A request made with `store: false` does not leave a
retrievable Response object ([data controls](https://developers.openai.com/api/docs/guides/your-data)).
Organization Usage data is aggregate usage reporting and cannot identify the
candidate response or recover its content. Do not invent identifiers, turn a
timeout into a failure, or retry the unknown submission implicitly.

## One-slot replacement

For the current Rayyan-authorized T3.5 recovery only:

- Keep the original intent byte-for-byte inside `unresolved_submissions`, label
  its disposition `unresolved_possible_processing`, and retain its full saved
  reservation. The record is not marked successful or definitively lost.
- Require a Rayyan recovery authorization bound to the current source commit,
  manifest digest, envelope digest, candidate logical ID, and original intent
  digest. Permit exactly one replacement attempt with a new `attempt_id` and
  provider metadata `attempt: "2"`.
- Keep the canonical `records` map keyed by manifest logical ID. Only the
  replacement can occupy that slot; the original unknown intent stays outside
  the candidate pool. This prevents duplicate inclusion even if both provider
  submissions were processed.
- Reserve the replacement's full normal liability before submission while
  retaining the original reservation. Stage-cap checks include both. If the
  replacement is also ambiguous, stop and require a new explicit recovery
  decision; never send a third submission automatically.
- A local DNS resolution error or Windows host-unreachable connect error is
  recorded as `not_submitted` only when no HTTP status, provider ID, response
  body, or headers exist and the saved request body matches the manifest.
  Preserve that intent and error in the ledger, release only its unsent
  reservation, and allow unfinished slots to resume. A remote close after a
  connection is established remains ambiguous and is never retried.
- When an unrelated request remains ambiguous, preserve its full reservation
  and skip that candidate while the scheduler processes other manifest slots.
  Pool construction remains blocked until every canonical slot is terminal.
- Record confirmed replacement usage as spend and keep the original maximum
  liability as possible duplicate spend until separately reconciled. Report
  both values.
- The pool builder may consume a complete canonical candidate inventory with
  unresolved provider liability only when each liability is either paired with
  a terminal replacement for the same logical ID or covered by the project-lead
  exclusion below. It reads candidate rows from `records`, never from
  `unresolved_submissions`.

## Project-lead exclusion from the final pool

If Rayyan explicitly removes a still-ambiguous candidate from the final training
pool, retain its ambiguous ledger record and full possible-spend reserve. Record
an exclusion bound to the manifest, envelope, candidate-intent digest, and
Rayyan's direct instruction. The pool builder omits only that candidate, reports
one `project_lead_exclusion`, and keeps the unresolved reserve in ledger
accounting. It does not turn the request into a failure or success, release its
reserve, or make the canonical 4,000-request run complete. The resulting pool
contains only successfully completed responses and has one fewer teacher row.

This procedure changes neither the approved manifest nor candidate ordering and
does not apply correctness, verifier, or quality filtering.
