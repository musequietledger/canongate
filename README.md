# CanonGate

**A verification gate for AI video production.**

AI video models cut corners. They fix the one fault you named and quietly
break another settled element; they open on the wrong frame; they inherit
faults from the reference image you handed them; and the agent presenting
the result — human or AI — is tempted to list the faults and call that
honesty. Naming a fault is not fixing it.

CanonGate is the gate between *generated* and *presented*. It does not
generate anything. It records what was settled **before** generation, what
was actually inspected **afterwards**, and refuses to call a result PASS
while any settled element is failed, unverified, or supported only by a
claim instead of evidence.

## Start in one minute

Copy `skill/canongate/` into your agent's skills directory — that is
the whole adoption. Five-minute first task: [GUIDE.md](GUIDE.md).
The code below is the optional mechanical layer for when you want
hash-sealed evidence and a verdict that cannot be talked around.

## Principles

1. **Checklist before generation, not after.** Settled elements are written
   down while they are still decisions, not reconstructed from the result.
2. **Inspect the actual result, not the intention.** Full view first, then
   detail. Frame zero itself — not frame one. Half-second frames around
   every critical beat: halt, exit, leap, door, knock, embrace, transition.
3. **Check every settled element, not only the one last named.** A fix that
   trades away another settled element has failed.
4. **References carry faults.** Inspect the reference before blaming the
   model.
5. **Evidence or unverified — and evidence has scope.** Evidence exists
   != evidence supports the claim != claim verified. Every pass needs
   evidence judged *sufficient* for an exact recorded claim, at a
   recorded timestamp/frame/location (blank location is unscoped and
   cannot pass). A pass without that is a claim, and counts as
   unverified. Self-report is not verification. PASS is a release
   verdict and is never issued from the record alone: by default
   `check`/`report` verify that every sufficient evidence file and
   artifact exists on disk and matches its recorded SHA-256 seal.
   Missing or changed files FAIL; unsealed evidence WITHHOLDs.
6. **Three verdicts, no softening.** `PASS`, `FAIL`, `WITHHOLD`. A result
   that fails is regenerated, repaired, or plainly withheld — never
   presented as the answer with faults listed.
7. **Model, storyboard and prompt must agree** on beats, timings and scope
   before anything is generated. An incorrect block model must not be
   rendered. A recorded unresolved contradiction cannot pass.
8. **Traceability.** Mandatory requirements map to settled elements;
   unmapped mandatory requirements withhold.
9. **Sampling honesty, frame-specific evidence.** The record lists
   actual frames/timestamps checked, strategy, scene boundaries and
   transitions. Every sampled frame must reference distinct visual
   evidence (frame/contact-sheet, not a note; a genuine still image on
   disk) whose recorded location identifies that frame's exact time
   and whose claim matches the sample label — or is explicitly bound
   by matching `frame_id`. One still cannot represent multiple sampled
   frames, unless it is a contact sheet with a distinct documented
   `frame_id` and `region` per sample. Sampled frames passed is the
   claim — not a whole-clip guarantee, and CanonGate does not decode
   the clip or verify stills were extracted from it.
10. **The clip is mandatory — and must be a genuine video.** PASS
    requires the clip artifact present in the record, on disk,
    hash-bound, and a readable video container: signature and header
    parsed (MP4/MOV, WebM, MKV, AVI), video track present, extension
    agreeing with the container, sampled/beat times within its
    duration where parseable. A renamed PNG/text/empty file FAILs.
    `artifacts: {}` cannot pass and the clip cannot be configured away.
    Storyboard and prompt artifacts are always required alongside
    the clip (reference only when configured (`required_artifacts` list or per-artifact
    `"required": true`); a missing required artifact withholds.
11. **Freeze binds approval.** `freeze` hash-binds checklist, evidence
    and artifacts (prompt/storyboard/clip) into a manifest whose digest
    travels in the report. Changed files do not inherit approval, and
    freeze fields are recomputed at check time, not self-certifying.
    Frame-zero and half-second samples around every beat are mandatory;
    requirements need sources, every element maps to a requirement and
    names storyboard/prompt refs, and evidence type/claim must match
    what it purports to prove (semantic/type coherence).
12. **Hash integrity != reviewer authenticity.** Seals prove bytes are
    unchanged since sealing. They do not prove who reviewed them, that
    evidence came from this clip/take, or that a sufficiency judgement
    was honest. CanonGate has no signing keys; reviewer identity and
    judgement remain matters of trust and record.

## Quick start

Requires Python 3.9+. Standard library only; no network, no telemetry,
no keys.

```bash
# 1. Start a checklist for a scene — before generating anything
python3 canongate.py init my-scene.json --scene clip-01 --title "Harbour at dawn"

# 2. Edit my-scene.json: instruction (base / change / unchanged),
#    requirements, settled elements mapped to them, critical beats,
#    references, sampling record. Generate. Inspect: full view,
#    frame zero, half-second beat frames, boundaries, transitions.

# 3. Record what you actually saw. A pass requires evidence judged
#    sufficient for an exact claim; --seal hash-locks the file.
# (Use a real extracted still here; placeholder bytes cannot pass
# the frame-evidence signature check at sampling time.)
mkdir -p frames && printf 'frame-bytes' > frames/frame-0000.png
python3 canongate.py mark my-scene.json --element element-1 \
    --status pass --evidence frames/frame-0000.png --seal \
    --claim "Settled element holds at frame zero" \
    --location "t=0.0s frame 0" --sufficiency sufficient

# 4. Ask the gate. Check verifies evidence against disk by default:
#    missing/changed evidence FAILs, unsealed evidence WITHHOLDs.
#    A fresh checklist withholds until every section is inspected.
python3 canongate.py check my-scene.json || true

# 5. Freeze approval to exact hashes, then produce the report
#    that travels with the clip (it names the manifest digest).
#    --require-pass refuses unless every required evidence file and
#    artifact exists and is hash-bound; a plain freeze of an incomplete
#    record names the missing files in the manifest and cannot PASS.
python3 canongate.py freeze my-scene.json
python3 canongate.py report examples/lighthouse-keeper.json -o my-scene-gate-report.md
```

Exit codes: `0` = PASS, `1` = FAIL or WITHHOLD, `2` = invalid checklist —
so the gate drops straight into scripts and CI.

Try the worked example (a fictional lighthouse keeper):

```bash
python3 canongate.py check examples/lighthouse-keeper.json
python3 canongate.py report examples/lighthouse-keeper.json
```

Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

## What the gate refuses

- PASS with any settled element marked `fail` → **FAIL**
- PASS with any settled element `unverified` → **WITHHOLD**
- PASS claimed without evidence → counts as unverified → **WITHHOLD**
- PASS with sufficient evidence whose file is missing or whose hash
  does not match its seal → **FAIL** (default `check`, no flag needed)
- PASS with unsealed sufficient evidence or artifacts → **WITHHOLD**
- PASS with sufficient evidence but blank claim location → **WITHHOLD**;
  `mark --sufficiency sufficient` without `--location` is rejected
- PASS with frame zero missing or uninspected → **WITHHOLD**
- PASS with no clip artifact in the record (`artifacts: {}`), or a
  configured required storyboard/prompt/reference artifact missing
  → **WITHHOLD**; clip file missing/changed → **FAIL**, unsealed →
  **WITHHOLD**
- PASS with a sampled frame referencing no evidence item, unknown/
  insufficient evidence, non-visual (note/log) evidence, a non-image
  evidence file, a broad-range or absurd location timestamp, an
  unrelated claim without `frame_id` binding, or the same still
  representing multiple sampled frames (contact-sheet regions
  excepted, documented per sample) → **WITHHOLD**
- PASS with a clip that is not a genuine readable video container
  (renamed image/text, empty, truncated, extension/container
  mismatch, no video track) → **FAIL**; sampled/beat times beyond
  the clip duration → **WITHHOLD**
- PASS with no critical beats listed, no reference fault-check, no
  model/storyboard/prompt consistency check, or no failure patterns
  checked → **WITHHOLD**
- PASS with evidence that exists but is not judged sufficient for an
  exact claim → **WITHHOLD** (exists != supports != verified)
- PASS with a mandatory requirement unmapped to any settled element
  → **WITHHOLD**
- PASS with an unresolved storyboard/prompt/model contradiction
  → **FAIL**
- Approval inherited after evidence, prompt, artifact or checklist
  changed post-freeze → **FAIL**; tampered manifest → **FAIL**
- Incomplete freeze (missing evidence/artifacts recorded explicitly in
  the manifest) → cannot **PASS**; `freeze --require-pass` refuses it
- Evidence paths escaping the project (traversal/symlink) → rejected
- Manual WITHHOLD→PASS override without sufficient evidence →
  rejected transition, file unchanged

See [DESIGN.md](DESIGN.md) for the checklist schema, the inspection
protocol, and the failure-pattern catalog.

## Status

Version 0.2.4, local-first. (0.2.4: deeper video validation — fake headers without media data/sample tables fail; frame-zero and half-second beat sampling mandatory; freeze fields recomputed, not self-certifying; requirements/storyboard/semantic/type coherence. 0.2.3: clip must be a genuine readable
video container, sampled frames need distinct frame-specific visual
evidence. 0.2.2: clip artifact mandatory and
hash-bound for PASS, other artifacts configurable-required; sampled
frames bound to sufficient evidence at matching timestamps; hash
integrity distinguished from reviewer authenticity. 0.2.1: default
check verifies evidence files exist and match their seals; blank
evidence location cannot pass; incomplete freezes are explicit and
cannot pass — GPT code audits, 2026-12-25.) The checklist format and verdict rules are the
product; the CLI is deliberately small. Independent reviews are recorded
in `docs/reviews/`.

## Licence

MIT — see [LICENSE](LICENSE).
