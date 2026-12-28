# CanonGate guide — first task in five minutes

You need one generated clip or image you are about to present.

1. **Take the skill** (one minute): copy `skill/canongate/` into
   your agent's skills directory. That alone gives your agent the
   gate discipline.
2. **Write the checklist before you look** (two minutes): list the
   settled elements — what was decided before generation. If you
   cannot list them, that is the first finding.
3. **Inspect** (two minutes): full view, then detail. Video: frame
   zero, then half-second frames around each critical beat. Tick
   each element only with evidence you can point to.
4. **Verdict**: PASS / FAIL / WITHHOLD. A fault you name but ship
   anyway is a FAIL you presented.

## When you want the mechanical layer
`canongate.py` records the checklist, seals evidence by SHA-256,
and refuses PASS while any element is failed, unverified, or
claim-only. See README for the record format and `examples/`.

## Honest limits
CanonGate does not decode your clip or judge beauty. It proves the
checking happened and the evidence matches the claim. Taste stays
yours.
