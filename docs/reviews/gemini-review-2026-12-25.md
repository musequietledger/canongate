# Independent design review — Gemini, 2026-12-25

Reviewer: Gemini (`gemini-flash-lite-latest`, free tier), given a design
summary only — no private material. Asked to be adversarial: three
strongest points, three serious weaknesses, one concrete pre-release
change, and a verdict.

## Verdict: ship with changes

> "The concept is sharp, disciplined, and desperately needed in an
> industry drowning in unverified slop. However, shipping v0.1 without
> binding evidence paths to cryptographic hashes leaves the door wide
> open for systemic gaming of the audit trail."

## Strongest points (reviewer's)

1. The evidence-or-unverified invariant — downgrading unevidenced passes
   makes laziness mathematically distinct from correctness.
2. Zero dependencies, local-first, stdlib only — auditable, embeddable,
   no supply-chain bloat.
3. The failure-pattern catalog — trains makers to recognise *how* AI
   video fails, not just *that* it failed.

## Weaknesses raised, and disposition

1. **Friction vs laziness** — makers may bypass the checklist or fill it
   with garbage to satisfy the CLI, making the audit a compliance
   fiction.
   *Disposition: partly accepted, partly rebutted.* The friction is the
   mechanism — settled elements written before generation is the whole
   point, and `init`/`mark` keep the mechanics small. But garbage-in is
   real and no schema can fully prevent it; DESIGN.md already states
   v0.1 enforces honesty of the record, not truth of the inspection.
   Mitigation candidate for later: who-caught-it-first logging, which
   exposes rubber-stamping over time.
2. **Wrong-sample blind spot** — evidence could point at a frame from a
   different, better take; the gate verifies the record, not reality.
   *Disposition: accepted.* This is the sharpest point in the review.
   Hash-locking (below) binds evidence to the file sealed at marking
   time; it cannot prove the sealed frame came from the right take —
   that remains the inspector's honesty, now at least tamper-evident.
3. **Fragile evidence paths** — renamed directories break historical
   passes.
   *Disposition: accepted as a known cost, softened.* Verify mode is
   opt-in and paths resolve relative to the checklist, so a project
   folder moved whole keeps its evidence. A broken path fails loudly
   rather than passing silently, which is the correct direction.

## Concrete change requested — applied

**Hash-lock evidence files.** Implemented the same day:

- Optional `evidence_sha256` on any status block (validated as 64
  lowercase hex).
- `mark --seal` records the SHA-256 of the evidence file.
- `check --verify-evidence` / `report --verify-evidence`: unsealed pass
  withholds, missing evidence file fails, hash mismatch fails.
- Five new tests: matching hashes pass, swapped evidence fails, missing
  file fails, unsealed pass withholds in verify mode, bad hash shape is
  invalid. Suite: 23 tests, all passing.

## Pending reviews

- **GPT adversarial review: pending.** Attachment quota and device
  sign-in were unavailable when v0.1 was built; to be requested when
  both return. Not faked, not summarised from memory.
- **Field test by other makers/agents: pending** the project owner's
  judgement before anything goes public. Nothing has been posted or
  published.
