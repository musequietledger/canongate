# Adversarial design review — GPT, 2026-12-25

Reviewer: GPT, given the CanonGate design (design-level review, **not a
code audit** — the reviewer did not audit the implementation line by
line). Verdict on the concept was **provisional**: promising, with no
star/adoption evidence yet; the project's success criterion (GitHub
stars) is untested until publication and field use.

This file is a faithful summary of the review points and their
disposition in v0.2.0. It is not a verbatim transcript.

## Points raised, and disposition

1. **Requirement traceability.** Settled elements should trace to the
   requirements they satisfy; an unmapped mandatory requirement is a
   hole the gate should catch, and duplicate/conflicting ids undermine
   the record.
   *Applied:* `requirements[]` with unique ids and `mandatory` flag;
   each settled element carries `requirement_ids` plus optional
   `storyboard_ref` / `prompt_ref` mapping; unmapped mandatory
   requirement → WITHHOLD; duplicate/conflicting element, requirement
   or reference ids are invalid; mapping to an unknown requirement is
   invalid.

2. **Evidence claim scope.** Evidence existing is not evidence
   supporting the claim, and neither is the claim verified. Evidence
   should state what exact claim it supports, where, and whether it is
   sufficient.
   *Applied:* `evidence_items[]` on every status block — reference,
   type, exact claim, timestamp/frame/location, sufficiency judgement
   (`sufficient` / `insufficient` / `unjudged`), optional SHA-256. A
   pass requires at least one sufficient item for a stated claim;
   otherwise it is downgraded to unverified with the reason named.
   DESIGN.md and README.md state the three-way distinction explicitly.

3. **Freeze / manifest integrity.** Approval must bind to exact
   artifact versions; changed evidence, prompt or checklist after
   approval must not inherit it.
   *Applied:* `freeze` command writes a manifest into the checklist:
   CanonGate version, schema, scene id, checklist SHA-256 (canonical
   JSON excluding the freeze block), evidence hashes, artifact
   references+hashes, and the manifest's own SHA-256 digest. Reports
   name the frozen manifest digest and version. Any checklist change
   after freeze fails the gate; changed evidence/artifact files fail
   in verify mode; a tampered manifest digest fails. `mark` after
   freeze removes the freeze explicitly rather than silently keeping
   stale approval. `--require-pass` refuses to freeze a non-PASS.

4. **Sampling honesty.** The record should list actual frames and
   timestamps checked and the sampling strategy, including scene
   boundaries and transitions; a sampled pass is not a whole-clip
   guarantee.
   *Applied:* `inspection.sampling` (strategy, `frames_checked[]` with
   timestamps, `scene_boundaries_checked`, `transitions_checked`) is
   required for PASS. Reports list sampled frames and state plainly
   that sampled-frames-passed is the claim, not whole-clip correctness.

5. **Strict state definitions.** PASS / FAIL / WITHHOLD must be defined
   strictly, and WITHHOLD must not be manually overridden to PASS
   without evidence and sufficiency.
   *Applied:* definitions tightened in DESIGN.md; `mark --status pass`
   without sufficient evidence for an exact claim is a rejected
   transition (exit 2, file unchanged). Invalid statuses and unknown
   failure patterns remain invalid checklists.

6. **Adversarial tests.** The gate should be tested against attempts to
   game it, not only happy paths.
   *Applied:* adversarial suite added — missing evidence cannot pass;
   insufficient evidence cannot pass; replaced evidence invalidates
   freeze; changed prompt cannot inherit approval; changed checklist
   after freeze fails; missing mandatory mapping withholds;
   unresolved storyboard/prompt contradiction cannot pass; tampered
   manifest detected; path traversal and symlink escape rejected;
   interrupted/partial JSON never passes; exit codes 0/1/2 verified.
   Writes are atomic (temp file + rename) so an interrupted write
   cannot leave a half-written PASS.

## Not implemented / limits, with reasons

- **Code audit:** the review was design-level; no claim is made that
  the implementation was audited by GPT. The adversarial tests are the
  current evidence for implementation behaviour.
- **Proving evidence came from the right take:** hash-locking and
  freeze make swaps tamper-evident after sealing; they cannot prove
  the sealed frame was honestly chosen. Stated in DESIGN.md.
- **Cryptographic signing of the manifest:** the manifest digest
  detects tampering only if the digest itself is compared against a
  copy held elsewhere (e.g. in the report that travelled with the
  clip). Key management/signing is out of scope for a stdlib,
  no-keys tool; recorded as a known limit, not silently implied.
- **Automated visual judgement:** still a non-goal; sufficiency is a
  recorded human/agent judgement, now explicit per claim.
- **Adoption/star evidence:** none yet — provisional until published
  and field-tested. No star claim is made anywhere in the repo.
