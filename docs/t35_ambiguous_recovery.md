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
- A local DNS resolution error is recorded as `not_submitted` only when the
  transport reports the failure before an HTTP exchange. Preserve that intent
  and error under the recovery event, release only the unsent attempt's
  reservation, and allow the same authorized candidate replacement to resume.
  Other connection errors remain ambiguous.
- Record confirmed replacement usage as spend and keep the original maximum
  liability as possible duplicate spend until separately reconciled. Report
  both values.
- The pool builder may consume a complete canonical candidate inventory only
  when the sole unresolved submission has a terminal, successful replacement
  for the same logical ID and the ledger reserve exactly matches that saved
  possible-duplicate liability. It reads `records`, never `unresolved_submissions`.

This procedure changes neither the approved manifest nor candidate ordering and
does not apply correctness, verifier, or quality filtering.
