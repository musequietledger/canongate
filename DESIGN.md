# CanonGate design

## Problem

AI video generation fails in repeatable ways, and the checking around it
fails in repeatable ways too. The model trades settled elements, the
reference smuggles in the fault, the reviewer checks frame one instead of
frame zero, and the presenter lists the faults instead of rejecting the
take. CanonGate turns the corrective habits into a checklist with a gate
that cannot be talked round: a small JSON file, written before generation,
filled in from inspection afterwards, and a verdict computed from it.

CanonGate is deliberately not a generator, an editor, or an agent. It is
the record and the refusal.

## The workflow

1. **Restate the instruction.** Base or source, element to change,
   direction, and what must remain unchanged. Honour the verb exactly:
   *regenerate* is not *edit*, and a correction is not a go-ahead.
2. **Build the settled-element checklist before generating.** Every
   element that must hold — staging, identity, costume, geography,
   lighting, camera, dialogue beats — becomes a line item with an id.
3. **Check references for carried faults** before they reach the model.
   If the reference supplies the wrong element, no prompt will save the
   take.
4. **Three-way consistency.** Block model, storyboard and prompt must
   agree on beats, timings and scope. An incorrect block model must not
   be rendered; verify block stills for positions, occlusion and
   sightlines first.
5. **Generate one take.** State the cost first. Shortest test that can
   fail.
6. **Inspect the actual result.** Full view first, then detail. Frame
   zero itself. Half-second frames around every critical beat — halt,
   exit, leap, door, knocking, embrace, transitions. State plainly what
   cannot be checked (for example dialogue that cannot be heard).
7. **Mark every settled element** pass / fail / unverified, each pass
   carrying an evidence path.
8. **Gate.** PASS only if everything passed with evidence. FAIL or
   WITHHOLD means regenerate, repair, or say plainly it cannot be landed
   yet. Naming a fault is not fixing it.

## Checklist schema (version 0.2)

```json
{
  "canongate": "0.2",
  "scene": {
    "id": "clip-01",
    "title": "Harbour at dawn",
    "instruction": {
      "base": "storyboard panel 4 + character sheet v2",
      "change": "generate a 10s clip: ...",
      "unchanged": ["coat colour", "camera inside the tower"]
    }
  },
  "requirements": [
    {"id": "req-staging", "description": "Door entry as storyboarded",
     "mandatory": true, "source": "brief"}
  ],
  "settled_elements": [
    {
      "id": "door-entry",
      "description": "Keeper enters at frame left, door closes behind him",
      "category": "staging",
      "status": "pass | fail | unverified",
      "requirement_ids": ["req-staging"],
      "storyboard_ref": "panel 4",
      "prompt_ref": "prompt v1 line 2",
      "evidence": "frames/frame-0000.png",
      "evidence_items": [
        {"id": "ev-1", "reference": "frames/frame-0000.png",
         "type": "frame", "claim": "Door at frame left, keeper entering",
         "location": "t=0.0s frame 0", "sufficiency": "sufficient",
         "sha256": "<hash-lock; required for PASS>"}
      ],
      "note": "free text"
    }
  ],
  "inspection": {
    "full_view":  {"status": "...", "evidence": "...", "note": "..."},
    "frame_zero": {"status": "...", "evidence": "...", "note": "..."},
    "beats": [
      {"time_s": 1.5, "label": "door closes",
       "status": "...", "evidence": "...", "evidence_items": ["..."],
       "note": "..."}
    ],
    "sampling": {
      "strategy": "frame zero + half-second beat frames + boundaries",
      "frames_checked": [{"time_s": 0.0, "label": "frame zero",
                          "evidence_id": "ev-frame-zero",
                          "frame_id": "f-0000"}],
      "scene_boundaries_checked": true,
      "transitions_checked": true
    }
  },
  "references": [
    {"id": "character-sheet-v2", "status": "...",
     "evidence": "...", "note": "inspected for carried faults"}
  ],
  "consistency": {
    "model_storyboard_prompt": {"status": "...", "evidence": "...",
                                "evidence_items": ["..."], "note": "..."},
    "contradictions": [
      {"id": "c1", "status": "unresolved | resolved",
       "description": "storyboard door left vs prompt door right"}
    ]
  },
  "required_artifacts": ["clip", "storyboard", "prompt"],
  "artifacts": {
    "prompt": {"reference": "notes/prompt-v1.md", "sha256": "...", "required": true},
    "storyboard": {"reference": "refs/panel-4.png", "required": true},
    "reference": {"reference": "refs/character-sheet.png", "required": false},
    "clip": {"reference": "clips/take1.mp4", "sha256": "...", "required": true}
  },
  "failure_patterns_checked": ["trading-settled-elements", "..."]
}
```

Rules enforced by `canongate.py validate`:

- `canongate` must equal the supported schema version.
- `scene.id` required; instruction fields typed; `unchanged` is a list of
  strings.
- Settled element, requirement and reference ids are unique and
  non-empty; duplicate/conflicting ids are invalid. Descriptions
  required — an element nobody can state cannot be checked.
- Settled elements map to requirements (`requirement_ids`, optional
  `storyboard_ref`/`prompt_ref`); mapping to an unknown requirement is
  invalid, and a mandatory requirement mapped to nothing withholds.
- Evidence/artifact references must stay inside the project: absolute
  paths and `..` traversal are invalid, and symlink escapes fail under
  default disk verification.
- Every status is one of `pass`, `fail`, `unverified`.
- Beat times are non-negative numbers with labels.
- Failure-pattern names come from the catalog below; unknown names are
  invalid, so the catalog stays a shared vocabulary rather than free text.
- `required_artifacts` is a list of artifact names; per-artifact
  `required` is a boolean. The clip is required regardless (below).
- Sampling `frames_checked` entries carry `evidence_id` (or
  `evidence_reference`) binding them to evidence items, plus optional
  `frame_id`/`region` for explicit frame binding and contact-sheet
  regions (below). Evidence items may carry `frame_id`/`region`.

## Gate verdicts

| Verdict | Meaning |
|---|---|
| `PASS` | Strictly: every settled element, full view, frame zero, every critical beat, every reference fault-check and the three-way consistency check passed with evidence **judged sufficient for its exact claim at a recorded location**; every mandatory requirement is mapped; the sampling record lists actual frames/timestamps, strategy, scene boundaries and transitions; no unresolved contradiction; at least one failure pattern checked; **the clip artifact is present in the record** (always mandatory, with storyboard/prompt; reference when configured required) and **every sufficient evidence file and named artifact exists on disk and matches its recorded SHA-256 seal** (verified by default, no flag); **every sampled frame references distinct visual evidence (frame/contact-sheet still image) whose recorded location identifies that frame's exact time and whose claim matches the sample label or is bound by matching `frame_id`**; **the clip is a genuine readable video container** (signature/header parsed, video track, extension agreeing, times within duration); and, if frozen, checklist/evidence/artifact hashes still match the manifest and the freeze was complete. PASS is never issued from the record alone. PASS covers the sampled frames — it is not a whole-clip guarantee. |
| `FAIL` | Something settled is broken or approval is invalid: a failed element, beat, reference or consistency check; an unresolved contradiction; sufficient evidence or artifact file missing, or hash-mismatched against its seal; clip not a genuine readable video container (renamed image/text, empty, truncated, no video track, extension/container mismatch); evidence/artifact/checklist changed after freeze; an incomplete freeze with missing files; a tampered manifest; evidence escaping the project. Regenerate, repair, or re-freeze; do not present with faults listed. |
| `WITHHOLD` | Not proven: something is unverified, evidence-free, evidence-insufficient, evidence-unsealed (no SHA-256 recorded), blank-location evidence, unmapped, unsampled, sampling-unbound (sampled frame with no/unknown/insufficient/non-visual evidence, non-image evidence file, broad-range/absurd location, unrelated claim without frame_id binding, one still representing multiple frames, or a time beyond clip duration), or missing (including frame zero itself, the beat list, the sampling record, the pattern check, or a required artifact — the clip/storyboard/prompt always, reference when configured). Withholding is honest; passing on hope is not. WITHHOLD cannot be manually overridden to PASS: `mark --status pass` without sufficient, located evidence is a rejected transition and writes nothing. |

An empty settled-element list withholds: nothing was settled, so nothing
can pass.

### Evidence-or-unverified, and evidence scope

Evidence exists != evidence supports the claim != claim verified.

A `pass` with no evidence, or with evidence none of which is judged
`sufficient` for an exact recorded claim **at a non-empty recorded
location**, is downgraded to `unverified` by the gate, with the reason
recorded in the report. Each `evidence_items[]` entry records
reference, type, the exact claim it supports, timestamp/frame/location
(mandatory for sufficient evidence; `mark` rejects sufficient evidence
with a blank location or claim), and the sufficiency judgement.
Evidence is something a second checker can open — a frame, a contact
sheet, a clip, a log — not a sentence saying it looked fine.
Completion claims need a quote, a path, or a tool result, or they are
labelled unverified.

### Hash-locked evidence

Evidence paths alone can be swapped after the fact — a frame from a
better take pointed at a worse one, or a path pointing at nothing.
`mark --seal` records the SHA-256 of the evidence file, and since
0.2.1 `check` and `report` verify against disk **by default**
(`--verify-evidence` is retained for compatibility): a sufficient
evidence file that is missing fails, a hash mismatch fails with the
reason named, and unsealed sufficient evidence or artifacts withhold.
PASS is a release verdict, never issued from the record alone; a
checklist moved without its evidence files cannot pass until they are
present and sealed. (Hash-locking added after independent review,
2026-12-25; default verification after GPT code audit the same day —
see `docs/reviews/`.)

### Required artifacts: clip/storyboard/prompt mandatory

A PASS about a clip that is not in the record is meaningless.
`artifacts: {}` withholds, and `"clip"` cannot be configured away:
it is required whether or not it appears in `required_artifacts`.
Storyboard and prompt are likewise always required; reference
(or any other named artifact) becomes required when listed in
`required_artifacts` or marked `"required": true`. A required artifact absent from the
record (or with a blank reference) withholds; a named artifact whose
file is missing or hash-mismatched fails; an unsealed named artifact
withholds. Optional artifacts with no reference are not part of the
record and do not block PASS. `freeze --require-pass` therefore
refuses a record with no clip.

### Sampling bound to frame-specific evidence

A list of timestamps is a claim, not inspection. Every
`frames_checked` entry must reference a sufficient evidence item —
by `evidence_id` (resolving unambiguously among sufficient items) or
by `evidence_reference` path — that is **visual** (type `frame` or
`contact-sheet`, never a note/log), whose file is a genuine still
image (PNG/JPEG/GIF/WebP/BMP/AVIF signature), whose recorded location
identifies that frame's exact time (centre within 0.051s; broad
ranges/tolerances such as `t=1.5s ±0.5s` support beat claims but do
not identify a sampled frame; `frame 0` for t=0), and whose claim
matches the sample label keywords — or is explicitly bound by a
matching `frame_id` on both sample and evidence item (a mismatched
`frame_id` withholds). An unrelated claim at the same timestamp
withholds. **One still cannot represent multiple sampled frames:**
the same evidence item, reference, or file hash reused across
samples withholds, unless the evidence is a contact sheet and every
sharing sample documents a distinct `frame_id` and `region`. The
report prints the binding per sampled frame. CanonGate does not
decode the clip or verify stills were extracted from it; that
remains reviewer record and trust.

### The clip must be a genuine video container

Hash-binding a renamed PNG proved nothing about a clip. Since 0.2.3
the clip artifact's bytes are parsed (standard library only):
MP4/MOV (`ftyp`, `moov`/`mvhd`, video track with `stsd` codec/
dimensions, `stts`/`stsz`/`stco` sample table whose offsets and
declared bytes land inside a non-empty `mdat`), WebM/Matroska
(EBML DocType, video track with CodecID/dimensions, positive
duration, Cluster media blocks), AVI (RIFF/AVI, `avih`, `vids`
stream with `strf` dimensions, `movi` frame chunks). A fake header
with no media data FAILs.
Empty, truncated, signature-less, track-less, or
extension/container-mismatched clips FAIL. Where duration is
parseable, sampled-frame and beat times beyond it withhold. This
proves a parseable container with a video track — not decoded
frames, visual content, or that evidence stills came from it.

### Hash integrity != reviewer authenticity

SHA-256 seals and freeze manifests prove **integrity**: these bytes
are unchanged since sealing, and approval does not transfer to
changed bytes. They do not prove **authenticity**: who the reviewer
was, that the evidence frame came from this clip/take rather than a
better one sealed in its place, or that the sufficiency judgement
was honest. CanonGate has no signing keys and does no identity
verification; reviewer identity and judgement remain matters of
trust, process, and record. The PASS report states this distinction
explicitly so a hash is never mistaken for a signature.

### Freeze / manifest integrity

`freeze` binds approval to exact versions. The manifest records
CanonGate version, schema, scene id, the checklist SHA-256 (canonical
JSON excluding the freeze block), evidence hashes, artifact
references+hashes (prompt, storyboard, clip, …), and its own
`manifest_sha256` digest, which the report names. Freeze fields are
exact (unknown/missing fields invalid) and every field is recomputed
from the checklist and disk at check time — editing a freeze field
and recomputing its digest still FAILs. After freezing:
a changed checklist fails (approval does not transfer to a changed
prompt or record), changed evidence/artifact files fail in verify
mode, and a tampered manifest digest fails. `mark` after freeze
removes the freeze explicitly. `--require-pass` refuses to freeze a
non-PASS. Limit, stated plainly: the digest detects tampering when
compared with a copy held elsewhere (the report that travelled with
the clip); CanonGate has no keys and does no signing. Writes are
atomic (temp file + rename), so interrupted/partial state is invalid
JSON and never passes.

## Inspection protocol

- **Full view first, then detail.** Proportion faults hide in detail
  crops. Measure the finished result against the governing reference:
  compare the elements that matter against each other, and widen the
  canvas or move the camera rather than shrinking an element to fit.
- **Frame zero itself.** Openings carry settled staging; frame one is a
  different sample and has hidden faults before.
- **Half-second frames around critical beats.** Beats are where models
  cheat: halts, exits, leaps, doors, knocking, embraces, transitions.
  List them in the checklist with times; inspect ±0.5s.
- **Say what cannot be checked.** Dialogue and music verdicts belong to
  ears that heard them. An unheard soundtrack is `unverified`, not pass.
- **Sampling honesty.** Record the actual frames/timestamps checked,
  the sampling strategy, and whether scene boundaries and transitions
  were checked. Bind each sampled frame to a sufficient evidence item
  at a matching recorded timestamp; unbound timestamps withhold. The
  report states sampled frames passed; it never claims the whole clip
  is guaranteed.

## Reference-fault check

Before generation, inspect every reference for the fault it might carry:
wrong costume detail, wrong geography, an expression the scene forbids, a
combined sheet where separate photographs are correct. Record the check
per reference. A reference marked `fail` fails the gate even if the clip
looks good, because the next take will inherit it again.

## Three-way consistency

Block model, storyboard and prompt are three statements of the same
scene. Before generating, diff them: same beats, same timings, same
scope, same settled elements. A 20-second model with a 30-second prompt
is a fault before it is a take. Record the check and its evidence (the
diff note, the block stills).

## Failure-pattern catalog

Check the result against these before presenting. The checklist records
which patterns were checked; add a pattern only when it is a reusable
type, not a one-off example.

- **generate-first-check-after** — faults named to the reviewer instead of
  rejected or repaired.
- **trading-settled-elements** — one fault fixed, another settled element
  breaks.
- **checking-the-wrong-sample** — frame one not zero; contact sheet not
  exit; summary not source.
- **reference-carries-the-fault** — the reference supplies the wrong
  element; inspect it before blaming the model.
- **words-doing-an-images-job** — spatial relations described in prose
  when a reference or binding should pin them.
- **compression-by-deletion** — material shortened to fit instead of
  changing clip count or asking.
- **changing-more-than-was-named** — unnamed surrounding material altered.
- **invented-identity-or-expression** — costume right, people or emotion
  wrong.
- **self-report-as-verification** — claimed done without reopening or
  reading back.
- **mechanism-accumulation** — a new mechanism without trial, cost, or
  exit. (This gate included: it must earn its keep or be retired.)

## Non-goals

- No generation, editing, or model calls. CanonGate never spends money.
- No decoding or automatic visual judgement in v0.2. Container/image
  signatures and headers are parsed; frames are not decoded and
  stills are not verified as extracted from the clip. A human or agent inspects and
  marks; the gate enforces completeness and honesty of the record.
  Automated frame extraction and identity scoring may come later, behind
  the same verdict rules.
- No telemetry, no network, no accounts, no signing keys. Checklists
  are local JSON that travel with the project.

## Roadmap candidates (undecided)

- `frames` command: given duration and beat times, print the exact
  timestamps to extract (frame zero, ±0.5s around beats).
- Checklist diffing between takes, so traded settled elements show up as
  a diff, not a memory.
- A who-caught-it-first log: gate, maker, or reviewer — the measure of
  whether the gate is working.
