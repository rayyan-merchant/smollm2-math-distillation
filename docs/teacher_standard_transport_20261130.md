# Standard Responses adapter — CPU implementation, not a teacher run

`tinymath.teacher.standard_transport.submit_standard` implements an actual
stdlib HTTP POST to `/v1/responses` for one hash-bound D11 request.
No SDK retry or automatic resubmission occurs. This is a sequential adapter,
not the final concurrent scheduler, accepted renderer/scorer or pilot CLI.

Before credentials or HTTP, it checks actual Rayyan identity, normal official
T3.5 readiness (ordinary check plus finish check for full), clean adopted source,
exact manifest/settings/source/ledger binding, expiring stage authorization,
price/account references, request limits and stage/whole-chain reservations.
The ordinary check prevents a completed full parent being silently rerun.

The ledger records intent durably before POST, raw response/usage/request-rate
headers, Decimal usage-derived costs and unresolved liability. Success resumes
without POST. Unknown/timeout/HTTP failures require reconciliation and do not
retry. Requests share a bound local ledger and enforce conservative rolling
RPM/TPM reservations. The class does not discover provider limits or invoice
charges; actual account/price evidence and all applicable fees must be verified
before authorizing a real stage. Costs derived from usage are not invoices.

Twelve focused mocked-HTTP cases plus six subtests pass; changed-file Ruff
passes. Tests use synthetic messages, credentials and responses only. No key,
dataset, model, HTTP call or paid resource was accessed.

Remaining integration: accepted HO-07 renderer/scorer and train-only selection;
actual 250 x four manifest and provider token bounds; account-supported controls,
limits/prices/fees; exact $2 pilot/transfer/attempt/whole-chain authorization;
concurrent scheduling only if authorized; real collection/scoring/pilot report
and shard exports. Existing offline fixture engine remains separately labeled.
No 1,000-request manifest or actual spending/throughput result is claimed here.

The prototype currently retains two stage-record checks. Automatic approval
review rejected removal of the extra mandatory Rija record as a governance
weakening. Adopted D16's account-owner stage authorization and this additional
prototype check need explicit resolution before live use; no new governance
requirement is asserted by this implementation. No paid call is authorized.
