---
name: canongate
description: "Verification gate for AI-generated media: settled-element checklist before generation, inspect the actual result (frame zero, critical beats), evidence-or-unverified, PASS/FAIL/WITHHOLD with no softening. Use before presenting any generated image, clip, or prompt as done."
---

# CanonGate (skill layer)

Adopt in one minute: copy this folder into your agent's skills
directory. No code required. The optional mechanical layer
(`canongate.py` in the repo root) enforces the same rules with
hash-sealed evidence when you want a gate that cannot be talked
out of a verdict.

## Before generating
1. Restate the exact instruction: base/source, element to change,
   direction, what must remain unchanged. Honour the verb:
   regenerate is not edit; a correction is not a go-ahead.
2. Write the settled-element checklist now, while elements are
   decisions — not reconstructed from the result.
3. Inspect references: references carry faults. Check the reference
   before blaming the model.
4. State cost. One take. Shortest test that can fail.

## After generating
5. Inspect the actual result, full view then detail. Video: frame
   zero itself, half-second frames around critical beats and
   transitions. State plainly what cannot be checked.
6. Check every settled element, not only the one last named.
   Measure parts against each other (carriage against house,
   blanket against bed) — passing numbers is not passing the picture.
7. Evidence or unverified: a pass needs evidence sufficient for an
   exact claim at a recorded location. Self-report is not
   verification.

## Verdict
- **PASS** — every settled element verified with evidence.
- **FAIL** — regenerate or repair. Naming a fault is not fixing it.
- **WITHHOLD** — cannot be landed yet; say so plainly.
Never present a failed result as the answer with faults listed.
