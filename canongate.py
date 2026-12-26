#!/usr/bin/env python3
"""CanonGate — a verification gate for AI video production.

CanonGate does not generate anything. It records what was settled before
generation, what was actually inspected afterwards, and refuses to call a
result PASS while any settled element is failed, unverified, or supported
only by a claim instead of sufficient evidence.

Evidence exists != evidence supports the claim != claim verified.
A pass requires evidence judged sufficient for the exact claim recorded.

Python standard library only. No network, no telemetry, no keys.

Commands:
    init    create a blank checklist JSON
    check   validate a checklist and print the gate verdict
    report  write a Markdown gate report
    mark    record a pass/fail/unverified verdict for one settled element
    freeze  bind approval to checklist/evidence/artifact hashes (manifest)

Exit codes:
    0  gate verdict PASS (or command succeeded)
    1  gate verdict FAIL or WITHHOLD
    2  checklist invalid / usage error / rejected transition
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
import tempfile
from pathlib import Path

VERSION = "0.2.4"
SCHEMA_VERSION = "0.2"
STATUSES = ("pass", "fail", "unverified")
SUFFICIENCY = ("sufficient", "insufficient", "unjudged")
EVIDENCE_TYPES = ("frame", "clip", "contact-sheet", "log", "note", "diff", "other")

FAILURE_PATTERNS = (
    "generate-first-check-after",
    "trading-settled-elements",
    "checking-the-wrong-sample",
    "reference-carries-the-fault",
    "words-doing-an-images-job",
    "compression-by-deletion",
    "changing-more-than-was-named",
    "invented-identity-or-expression",
    "self-report-as-verification",
    "mechanism-accumulation",
)


def _is_str(v):
    return isinstance(v, str)


def _is_hash(v):
    return _is_str(v) and len(v) == 64 and all(c in "0123456789abcdef" for c in v)


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def blank_checklist(scene_id="scene-001", title=""):
    return {
        "canongate": SCHEMA_VERSION,
        "scene": {"id": scene_id, "title": title,
                  "instruction": {"base": "", "change": "", "unchanged": []}},
        "requirements": [
            {"id": "req-1", "description": "Describe the mandatory requirement",
             "mandatory": True, "source": ""}
        ],
        "settled_elements": [
            {"id": "element-1", "description": "Describe the settled element",
             "category": "staging", "status": "unverified", "evidence": "",
             "evidence_items": [], "requirement_ids": ["req-1"],
             "storyboard_ref": "", "prompt_ref": "", "note": ""}
        ],
        "inspection": {
            "full_view": {"status": "unverified", "evidence": "", "evidence_items": [], "note": ""},
            "frame_zero": {"status": "unverified", "evidence": "", "evidence_items": [], "note": ""},
            "beats": [],
            "sampling": {"strategy": "", "frames_checked": [],
                         "scene_boundaries_checked": False,
                         "transitions_checked": False, "note": ""},
        },
        "references": [],
        "consistency": {
            "model_storyboard_prompt": {"status": "unverified", "evidence": "",
                                        "evidence_items": [], "note": ""},
            "contradictions": [],
        },
        # The clip artifact is always mandatory for PASS (see gate());
        # storyboard/prompt/reference artifacts are configurable via
        # required_artifacts and/or per-artifact "required": true.
        "required_artifacts": ["clip", "storyboard", "prompt"],
        "artifacts": {
            "clip": {"reference": "", "required": True},
            "storyboard": {"reference": "", "required": True},
            "prompt": {"reference": "", "required": True},
            "reference": {"reference": "", "required": False},
        },
        "failure_patterns_checked": [],
    }


# ---------------------------------------------------------------- validation

def _check_reference(ref, where, errors):
    if not _is_str(ref):
        errors.append(f"{where}: must be a string")
        return
    if not ref.strip():
        return
    p = Path(ref)
    if p.is_absolute() or ".." in p.parts:
        errors.append(f"{where}: path traversal / absolute path rejected: {ref!r}")


def _check_evidence_items(block, where, errors):
    items = block.get("evidence_items", [])
    if not isinstance(items, list):
        errors.append(f"{where}.evidence_items: must be a list")
        return
    seen = set()
    for i, item in enumerate(items):
        w = f"{where}.evidence_items[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{w}: must be an object")
            continue
        iid = item.get("id")
        if not _is_str(iid) or not iid.strip():
            errors.append(f"{w}.id: required non-empty string")
        elif iid in seen:
            errors.append(f"{w}.id: duplicate evidence id {iid!r}")
        else:
            seen.add(iid)
        _check_reference(item.get("reference", ""), f"{w}.reference", errors)
        if item.get("type", "other") not in EVIDENCE_TYPES:
            errors.append(f"{w}.type: must be one of {EVIDENCE_TYPES}")
        for f in ("claim", "location", "frame_id", "region"):
            if f in item and not _is_str(item[f]):
                errors.append(f"{w}.{f}: must be a string")
        if item.get("sufficiency", "unjudged") not in SUFFICIENCY:
            errors.append(f"{w}.sufficiency: must be one of {SUFFICIENCY}")
        if item.get("sha256") is not None and not _is_hash(item["sha256"]):
            errors.append(f"{w}.sha256: must be 64 lowercase hex chars")


def _check_status_block(block, where, errors):
    if not isinstance(block, dict):
        errors.append(f"{where}: must be an object")
        return
    if block.get("status") not in STATUSES:
        errors.append(f"{where}.status: must be one of {STATUSES}, got {block.get('status')!r}")
    for f in ("evidence", "note"):
        if f in block and not _is_str(block[f]):
            errors.append(f"{where}.{f}: must be a string")
    _check_reference(block.get("evidence", ""), f"{where}.evidence", errors)
    if block.get("evidence_sha256") is not None and not _is_hash(block["evidence_sha256"]):
        errors.append(f"{where}.evidence_sha256: must be 64 lowercase hex chars")
    _check_evidence_items(block, where, errors)


def validate(data):
    errors = []
    if not isinstance(data, dict):
        return ["checklist: top level must be a JSON object"]
    if data.get("canongate") != SCHEMA_VERSION:
        errors.append(f"canongate: must be {SCHEMA_VERSION!r}, got {data.get('canongate')!r}")
    scene = data.get("scene")
    if not isinstance(scene, dict):
        errors.append("scene: must be an object")
    else:
        if not _is_str(scene.get("id")) or not scene["id"].strip():
            errors.append("scene.id: required non-empty string")
        ins = scene.get("instruction")
        if not isinstance(ins, dict):
            errors.append("scene.instruction: must be an object")
        else:
            for f in ("base", "change"):
                if not _is_str(ins.get(f)):
                    errors.append(f"scene.instruction.{f}: must be a string")
            if not isinstance(ins.get("unchanged"), list) or not all(_is_str(x) for x in ins["unchanged"]):
                errors.append("scene.instruction.unchanged: must be a list of strings")

    req_ids = set()
    reqs = data.get("requirements", [])
    if not isinstance(reqs, list):
        errors.append("requirements: must be a list")
        reqs = []
    for i, r in enumerate(reqs):
        w = f"requirements[{i}]"
        if not isinstance(r, dict):
            errors.append(f"{w}: must be an object"); continue
        rid = r.get("id")
        if not _is_str(rid) or not rid.strip():
            errors.append(f"{w}.id: required non-empty string")
        elif rid in req_ids:
            errors.append(f"{w}.id: duplicate/conflicting requirement id {rid!r}")
        else:
            req_ids.add(rid)
        if not _is_str(r.get("description")) or not r["description"].strip():
            errors.append(f"{w}.description: required non-empty string")
        if "mandatory" in r and not isinstance(r["mandatory"], bool):
            errors.append(f"{w}.mandatory: must be a boolean")
        if "source" in r and not _is_str(r["source"]):
            errors.append(f"{w}.source: must be a string")

    elements = data.get("settled_elements")
    if not isinstance(elements, list):
        errors.append("settled_elements: must be a list")
    else:
        seen = {}
        for i, el in enumerate(elements):
            w = f"settled_elements[{i}]"
            if not isinstance(el, dict):
                errors.append(f"{w}: must be an object"); continue
            eid = el.get("id")
            if not _is_str(eid) or not eid.strip():
                errors.append(f"{w}.id: required non-empty string")
            elif eid in seen:
                errors.append(f"{w}.id: duplicate/conflicting element id {eid!r}")
            else:
                seen[eid] = el
            if not _is_str(el.get("description")) or not el["description"].strip():
                errors.append(f"{w}.description: required non-empty string")
            _check_status_block(el, w, errors)
            mapped = el.get("requirement_ids", [])
            if not isinstance(mapped, list) or not all(_is_str(x) for x in mapped):
                errors.append(f"{w}.requirement_ids: must be a list of strings")
            else:
                for rid in mapped:
                    if req_ids and rid not in req_ids:
                        errors.append(f"{w}.requirement_ids: unknown requirement {rid!r}")
            for f in ("storyboard_ref", "prompt_ref"):
                if f in el and not _is_str(el[f]):
                    errors.append(f"{w}.{f}: must be a string")

    inspection = data.get("inspection")
    if not isinstance(inspection, dict):
        errors.append("inspection: must be an object")
    else:
        for k in ("full_view", "frame_zero"):
            if k in inspection:
                _check_status_block(inspection[k], f"inspection.{k}", errors)
        beats = inspection.get("beats", [])
        if not isinstance(beats, list):
            errors.append("inspection.beats: must be a list")
        else:
            for i, b in enumerate(beats):
                w = f"inspection.beats[{i}]"
                if not isinstance(b, dict):
                    errors.append(f"{w}: must be an object"); continue
                t = b.get("time_s")
                if not isinstance(t, (int, float)) or isinstance(t, bool) or t < 0:
                    errors.append(f"{w}.time_s: must be a number >= 0")
                if not _is_str(b.get("label")) or not b["label"].strip():
                    errors.append(f"{w}.label: required non-empty string")
                _check_status_block(b, w, errors)
        sampling = inspection.get("sampling")
        if sampling is not None:
            if not isinstance(sampling, dict):
                errors.append("inspection.sampling: must be an object")
            else:
                frames = sampling.get("frames_checked", [])
                if not isinstance(frames, list):
                    errors.append("inspection.sampling.frames_checked: must be a list")
                else:
                    for i, fr in enumerate(frames):
                        w = f"inspection.sampling.frames_checked[{i}]"
                        if not isinstance(fr, dict):
                            errors.append(f"{w}: must be an object"); continue
                        t = fr.get("time_s")
                        if not isinstance(t, (int, float)) or isinstance(t, bool) or t < 0:
                            errors.append(f"{w}.time_s: must be a number >= 0")
                        for f in ("label", "evidence_id", "evidence_reference",
                                  "frame_id", "region"):
                            if f in fr and not _is_str(fr[f]):
                                errors.append(f"{w}.{f}: must be a string")

    refs = data.get("references", [])
    if not isinstance(refs, list):
        errors.append("references: must be a list")
    else:
        seen = set()
        for i, r in enumerate(refs):
            w = f"references[{i}]"
            if not isinstance(r, dict):
                errors.append(f"{w}: must be an object"); continue
            if not _is_str(r.get("id")) or not r["id"].strip():
                errors.append(f"{w}.id: required non-empty string")
            elif r["id"] in seen:
                errors.append(f"{w}.id: duplicate reference id {r['id']!r}")
            else:
                seen.add(r["id"])
            _check_status_block(r, w, errors)

    consistency = data.get("consistency")
    if not isinstance(consistency, dict):
        errors.append("consistency: must be an object")
    else:
        if "model_storyboard_prompt" in consistency:
            _check_status_block(consistency["model_storyboard_prompt"],
                                "consistency.model_storyboard_prompt", errors)
        contradictions = consistency.get("contradictions", [])
        if not isinstance(contradictions, list):
            errors.append("consistency.contradictions: must be a list")
        else:
            for i, c in enumerate(contradictions):
                w = f"consistency.contradictions[{i}]"
                if not isinstance(c, dict):
                    errors.append(f"{w}: must be an object"); continue
                if c.get("status") not in ("unresolved", "resolved"):
                    errors.append(f"{w}.status: must be unresolved|resolved")
                if not _is_str(c.get("description")) or not c["description"].strip():
                    errors.append(f"{w}.description: required non-empty string")

    required_artifacts = data.get("required_artifacts", [])
    if (not isinstance(required_artifacts, list)
            or not all(_is_str(x) and x.strip() for x in required_artifacts)):
        errors.append("required_artifacts: must be a list of non-empty strings")
    artifacts = data.get("artifacts", {})
    if not isinstance(artifacts, dict):
        errors.append("artifacts: must be an object")
    else:
        for name, art in artifacts.items():
            w = f"artifacts.{name}"
            if not isinstance(art, dict):
                errors.append(f"{w}: must be an object"); continue
            _check_reference(art.get("reference", ""), f"{w}.reference", errors)
            if art.get("sha256") is not None and not _is_hash(art["sha256"]):
                errors.append(f"{w}.sha256: must be 64 lowercase hex chars")
            if "required" in art and not isinstance(art["required"], bool):
                errors.append(f"{w}.required: must be a boolean")

    freeze = data.get("freeze")
    if freeze is not None:
        if not isinstance(freeze, dict):
            errors.append("freeze: must be an object")
        else:
            expected = {"canongate_version", "schema", "scene_id",
                        "checklist_sha256", "required_artifacts",
                        "evidence_sha256", "artifacts", "missing_evidence",
                        "missing_artifacts", "manifest_sha256"}
            if set(freeze) != expected:
                errors.append(f"freeze: fields must be exactly {sorted(expected)}")
            for f in ("canongate_version", "schema", "scene_id"):
                if not _is_str(freeze.get(f)):
                    errors.append(f"freeze.{f}: must be a string")
            for f in ("checklist_sha256", "manifest_sha256"):
                if not _is_hash(freeze.get(f)):
                    errors.append(f"freeze.{f}: must be 64 lowercase hex chars")
            for f in ("required_artifacts", "missing_evidence", "missing_artifacts"):
                if not isinstance(freeze.get(f), list) or not all(
                        _is_str(x) for x in freeze.get(f) or []):
                    errors.append(f"freeze.{f}: must be a list of strings")
            ev = freeze.get("evidence_sha256")
            if not isinstance(ev, dict) or not all(
                    _is_str(k) and (v is None or _is_hash(v)) for k, v in ev.items()):
                errors.append("freeze.evidence_sha256: must map references to sha256 or null")
            arts = freeze.get("artifacts")
            if not isinstance(arts, dict):
                errors.append("freeze.artifacts: must be an object")
            else:
                for name, art in arts.items():
                    if not isinstance(art, dict) or set(art) != {"reference", "sha256"}:
                        errors.append(f"freeze.artifacts.{name}: fields must be reference+sha256")
                    elif not _is_str(art["reference"]) or not (
                            art["sha256"] is None or _is_hash(art["sha256"])):
                        errors.append(f"freeze.artifacts.{name}: bad reference/sha256 type")

    patterns = data.get("failure_patterns_checked", [])
    if not isinstance(patterns, list) or not all(_is_str(p) for p in patterns):
        errors.append("failure_patterns_checked: must be a list of strings")
    else:
        for p in patterns:
            if p not in FAILURE_PATTERNS:
                errors.append(f"failure_patterns_checked: unknown pattern {p!r}")
    return errors


# ---------------------------------------------------------------- gate

def _sufficient_items(block):
    # Sufficient evidence must name where in the evidence the claim was
    # checked. A blank location is unscoped evidence and cannot support PASS.
    return [it for it in block.get("evidence_items") or []
            if it.get("sufficiency") == "sufficient"
            and (it.get("reference") or "").strip()
            and (it.get("claim") or "").strip()
            and (it.get("location") or "").strip()]


def required_artifact_names(data):
    """Artifacts that must be present and hash-bound for PASS.

    The video clip is always mandatory: a gate PASS about a clip that is
    not in the record is meaningless, so "clip" cannot be configured
    away. Storyboard/prompt/reference (or any other) artifacts become
    required when named in required_artifacts or marked
    "required": true on the artifact entry.
    """
    names = {"clip", "storyboard", "prompt"}
    for name in data.get("required_artifacts") or []:
        if _is_str(name) and name.strip():
            names.add(name.strip())
    for name, art in (data.get("artifacts") or {}).items():
        if isinstance(art, dict) and art.get("required") is True:
            names.add(name)
    return names


def _location_covers_time(location, time_s):
    """True if an evidence location records a timestamp covering time_s.

    Accepts "t=1.5s", "1.5s", "t=1.5s ±0.5s" / "+/-0.5s", ranges
    "1.0-2.0s", and "frame 0" for t=0. A location with no parseable
    timestamp covers nothing: sampled frames must be bound to evidence
    at a recorded time, not to prose.
    """
    if not _is_str(location) or not location.strip():
        return False
    text = location.replace("−", "-")
    tol = 0.051
    m = re.search(r"(\d+(?:\.\d+)?)\s*s\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)\s*s", text)
    if m:
        centre, delta = float(m.group(1)), float(m.group(2))
        return centre - delta - tol <= time_s <= centre + delta + tol
    m = re.search(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*s\b", text)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        return lo - tol <= time_s <= hi + tol
    times = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*s\b", text)]
    if times:
        return any(abs(t - time_s) <= tol for t in times)
    if time_s == 0 and re.search(r"\bframe\s*0\b", text, re.IGNORECASE):
        return True
    return False


# ------------------------------------------------- genuine video / image

VIDEO_EXTENSIONS = {
    ".mp4": "iso", ".m4v": "iso", ".mov": "iso", ".3gp": "iso",
    ".webm": "webm", ".mkv": "matroska", ".avi": "avi",
}


def _probe_iso(fh, size):
    """MP4/MOV: ftyp + moov + video sample table pointing into mdat.

    A fake header (ftyp/mvhd/hdlr only) fails: the video track must
    carry stsd (codec + dimensions), stts, stsz and stco/co64 whose
    sample offsets/sizes land inside a non-empty mdat payload.
    """
    duration = None
    brand = None
    mdats = []          # (payload_start, payload_end)
    tracks = []         # per-trak dicts
    current = [None]

    def boxes(start, end, depth):
        nonlocal duration, brand
        pos = start
        while pos + 8 <= end:
            fh.seek(pos)
            header = fh.read(16)
            if len(header) < 8:
                return "truncated box header"
            box_size, box_type = struct.unpack(">I4s", header[:8])
            header_len = 8
            if box_size == 1:
                if len(header) < 16:
                    return "truncated largesize box"
                box_size = struct.unpack(">Q", header[8:16])[0]
                header_len = 16
            elif box_size == 0:
                box_size = end - pos
            if box_size < header_len or pos + box_size > end:
                return f"box {box_type!r} size out of bounds"
            body, body_end = pos + header_len, pos + box_size
            if depth == 0 and pos == 0 and box_type != b"ftyp":
                return "first box is not ftyp"
            if box_type == b"ftyp":
                fh.seek(body); brand = fh.read(4)
                if len(brand) < 4 or not all(32 <= c < 127 for c in brand):
                    return "ftyp major brand unreadable"
            elif box_type == b"mdat":
                if body_end - body <= 0:
                    return "mdat payload empty (fake header, no media data)"
                mdats.append((body, body_end))
            elif box_type == b"trak" and depth < 4:
                track = {"video": False, "codec": None, "width": 0, "height": 0,
                         "stts_samples": 0, "sizes": [], "offsets": []}
                tracks.append(track)
                outer, current[0] = current[0], track
                err = boxes(body, body_end, depth + 1)
                current[0] = outer
                if err:
                    return err
            elif box_type in (b"moov", b"mdia", b"minf", b"stbl") and depth < 6:
                err = boxes(body, body_end, depth + 1)
                if err:
                    return err
            elif box_type == b"mvhd":
                fh.seek(body); data = fh.read(min(32, body_end - body))
                if len(data) < 20:
                    return "mvhd too short"
                if data[0] == 1:
                    if len(data) < 32:
                        return "mvhd v1 too short"
                    timescale, dur = struct.unpack(">IQ", data[20:32])
                else:
                    timescale, dur = struct.unpack(">II", data[12:20])
                if timescale <= 0 or dur <= 0:
                    return "mvhd timescale/duration not positive"
                duration = dur / timescale
            elif current[0] is not None and box_type == b"hdlr":
                fh.seek(body); data = fh.read(min(12, body_end - body))
                if len(data) >= 12 and data[8:12] == b"vide":
                    current[0]["video"] = True
            elif current[0] is not None and box_type == b"stsd":
                fh.seek(body); data = fh.read(min(64, body_end - body))
                # version/flags(4) entry_count(4) entry size(4) format(4)
                # reserved(6) dataref(2) predef/reserved(16) width(2) height(2)
                if len(data) < 40:
                    return "stsd too short"
                count = struct.unpack(">I", data[4:8])[0]
                entry_size = struct.unpack(">I", data[8:12])[0]
                if count < 1 or entry_size < 32 or 8 + entry_size > body_end - body:
                    return "stsd has no valid sample entry"
                codec = data[12:16]
                if not all(32 <= c < 127 for c in codec):
                    return "stsd codec format unreadable"
                width, height = struct.unpack(">HH", data[40:44]) if len(data) >= 44 else (0, 0)
                current[0].update(codec=codec, width=width, height=height)
            elif current[0] is not None and box_type == b"stts":
                fh.seek(body); data = fh.read(body_end - body)
                if len(data) < 8:
                    return "stts too short"
                count = struct.unpack(">I", data[4:8])[0]
                if len(data) < 8 + 8 * count:
                    return "stts entries truncated"
                total = 0
                for i in range(count):
                    n, delta = struct.unpack(">II", data[8+8*i:16+8*i])
                    if n <= 0 or delta <= 0:
                        return "stts sample count/delta not positive"
                    total += n
                current[0]["stts_samples"] = total
            elif current[0] is not None and box_type == b"stsz":
                fh.seek(body); data = fh.read(body_end - body)
                if len(data) < 12:
                    return "stsz too short"
                sample_size, count = struct.unpack(">II", data[4:12])
                if count <= 0:
                    return "stsz sample count not positive"
                if sample_size:
                    sizes = [sample_size] * count
                else:
                    if len(data) < 12 + 4 * count:
                        return "stsz entries truncated"
                    sizes = list(struct.unpack(f">{count}I", data[12:12+4*count]))
                if any(z <= 0 for z in sizes):
                    return "stsz contains a zero-size sample"
                current[0]["sizes"] = sizes
            elif current[0] is not None and box_type in (b"stco", b"co64"):
                fh.seek(body); data = fh.read(body_end - body)
                if len(data) < 8:
                    return f"{box_type.decode()} too short"
                count = struct.unpack(">I", data[4:8])[0]
                width = 4 if box_type == b"stco" else 8
                if count <= 0 or len(data) < 8 + width * count:
                    return f"{box_type.decode()} entries truncated"
                fmt = ">" + ("I" if width == 4 else "Q") * count
                current[0]["offsets"] = list(struct.unpack(fmt, data[8:8+width*count]))
            pos += box_size
        return None

    err = boxes(0, size, 0)
    if err:
        return None, None, err
    if brand is None:
        return None, None, "no ftyp box"
    if duration is None:
        return None, None, "no parseable moov/mvhd duration"
    if not mdats:
        return None, None, "no mdat media data (fake header is not a clip)"
    video = [t for t in tracks if t["video"]]
    if not video:
        return None, None, "no vide handler track (not a video)"
    for t in video:
        if not t["codec"] or t["width"] <= 0 or t["height"] <= 0:
            return None, None, "video track lacks stsd codec/dimensions (fake header)"
        if not t["sizes"] or not t["offsets"] or t["stts_samples"] != len(t["sizes"]):
            return None, None, "video sample table incomplete (stts/stsz/stco mismatch)"
        total = sum(t["sizes"])
        if total > sum(e - b for b, e in mdats):
            return None, None, "declared sample bytes exceed mdat payload (fake header)"
        for off in t["offsets"]:
            if not any(b <= off < e for b, e in mdats):
                return None, None, "sample chunk offset does not point into mdat"
    return "iso", duration, None

def _ebml_id(fh):
    first = fh.read(1)
    if not first:
        return None
    b = first[0]
    if b == 0:
        return None
    length = 1
    mask = 0x80
    while length <= 4 and not (b & mask):
        length += 1
        mask >>= 1
    if length > 4:
        return None
    rest = fh.read(length - 1)
    if len(rest) < length - 1:
        return None
    return first + rest


def _ebml_size(fh):
    first = fh.read(1)
    if not first:
        return None, False
    b = first[0]
    if b == 0:
        return None, False
    length = 1
    mask = 0x80
    while length <= 8 and not (b & mask):
        length += 1
        mask >>= 1
    if length > 8:
        return None, False
    rest = fh.read(length - 1)
    if len(rest) < length - 1:
        return None, False
    value = b & (mask - 1)
    for c in rest:
        value = (value << 8) | c
    unknown = value == (1 << (7 * length)) - 1
    return value, unknown


def _probe_ebml(fh, size):
    """WebM/Matroska: EBML DocType + Segment with a video track."""
    fh.seek(0)
    if fh.read(4) != b"\x1a\x45\xdf\xa3":
        return None, None, "no EBML signature"
    state = {"doctype": None, "duration": None, "scale": 1_000_000,
             "video": False, "codec": None, "width": 0, "height": 0,
             "cluster_blocks": 0, "block_bytes": 0}
    masters = {b"\x1a\x45\xdf\xa3", b"\x18\x53\x80\x67", b"\x15\x49\xa9\x66",
               b"\x16\x54\xae\x6b", b"\xae", b"\x1f\x43\xb6\x75",
               b"\xe0", b"\xa0"}

    def walk(start, end, depth, budget):
        pos = start
        while pos < end and budget[0] > 0:
            budget[0] -= 1
            fh.seek(pos)
            eid = _ebml_id(fh)
            if eid is None:
                return "unparseable EBML element id"
            esize, unknown = _ebml_size(fh)
            if esize is None:
                return "unparseable EBML element size"
            body = fh.tell()
            body_end = end if unknown else body + esize
            if body_end > size:
                return "EBML element extends past end of file"
            if eid in masters and depth < 5:
                err = walk(body, body_end, depth + 1, budget)
                if err:
                    return err
            elif eid == b"\x42\x82":  # DocType
                fh.seek(body)
                state["doctype"] = fh.read(min(esize, 64)).decode(
                    "ascii", "replace").strip("\x00")
            elif eid == b"\x2a\xd7\xb1":  # TimestampScale
                fh.seek(body)
                raw = fh.read(min(esize, 8))
                state["scale"] = int.from_bytes(raw, "big") or 1_000_000
            elif eid == b"\x44\x89":  # Duration (float, in scale units)
                fh.seek(body)
                raw = fh.read(esize)
                if len(raw) == 4:
                    state["duration"] = struct.unpack(">f", raw)[0]
                elif len(raw) == 8:
                    state["duration"] = struct.unpack(">d", raw)[0]
            elif eid == b"\x83":  # TrackType: 1 = video
                fh.seek(body)
                raw = fh.read(min(esize, 8))
                if int.from_bytes(raw, "big") == 1:
                    state["video"] = True
            elif eid == b"\x86":  # CodecID
                fh.seek(body)
                state["codec"] = fh.read(min(esize, 64)).decode(
                    "ascii", "replace").strip("\x00")
            elif eid in (b"\xb0", b"\xba"):  # PixelWidth / PixelHeight
                fh.seek(body)
                raw = fh.read(min(esize, 8))
                state["width" if eid == b"\xb0" else "height"] = int.from_bytes(raw, "big")
            elif eid in (b"\xa3", b"\xa1"):  # SimpleBlock / Block
                if esize <= 4:
                    return "EBML media block has no frame payload (fake header)"
                state["cluster_blocks"] += 1
                state["block_bytes"] += esize
            pos = body_end
            if unknown and eid not in masters:
                break
        return None

    err = walk(0, size, 0, [4096])
    if err:
        return None, None, err
    if state["doctype"] not in ("webm", "matroska"):
        return None, None, f"EBML DocType is {state['doctype']!r}, not webm/matroska"
    if not state["video"]:
        return None, None, "no video track (TrackType 1)"
    if not state["codec"] or state["width"] <= 0 or state["height"] <= 0:
        return None, None, "video track lacks CodecID/PixelWidth/PixelHeight (fake header)"
    if state["cluster_blocks"] <= 0 or state["block_bytes"] <= 4:
        return None, None, "no Cluster media blocks (fake header, no frames)"
    if state["duration"] is None or state["duration"] <= 0:
        return None, None, "no positive EBML duration"
    duration = state["duration"] * state["scale"] / 1e9
    return state["doctype"], duration, None


def _probe_avi(fh, size):
    """AVI: RIFF/AVI + avih frame count/rate + a vids stream."""
    fh.seek(0)
    head = fh.read(12)
    if len(head) < 12 or head[:4] != b"RIFF" or head[8:12] != b"AVI ":
        return None, None, "no RIFF/AVI signature"
    state = {"duration": None, "video": False, "width": 0, "height": 0, "movi_bytes": 0}

    def walk(start, end, depth):
        pos = start
        while pos + 8 <= end:
            fh.seek(pos)
            header = fh.read(8)
            if len(header) < 8:
                return "truncated RIFF chunk"
            chunk_id = header[:4]
            chunk_size = struct.unpack("<I", header[4:8])[0]
            body = pos + 8
            body_end = body + chunk_size
            if body_end > size:
                return f"RIFF chunk {chunk_id!r} extends past end of file"
            if chunk_id in (b"LIST", b"RIFF") and depth < 5:
                err = walk(body + 4, body_end, depth + 1)
                if err:
                    return err
            elif chunk_id == b"avih":
                fh.seek(body)
                data = fh.read(min(56, chunk_size))
                if len(data) < 20:
                    return "avih too short"
                usec_per_frame, total_frames = struct.unpack("<II", data[0:4] + data[16:20])
                if usec_per_frame <= 0 or total_frames <= 0:
                    return "avih frame rate/count not positive"
                state["duration"] = usec_per_frame * total_frames / 1e6
            elif chunk_id == b"strh":
                fh.seek(body)
                if fh.read(4) == b"vids":
                    state["video"] = True
            elif chunk_id == b"strf" and chunk_size >= 16:
                fh.seek(body)
                data = fh.read(min(16, chunk_size))
                # BITMAPINFOHEADER: size(4) width(4) height(4)
                w, h = struct.unpack("<ii", data[4:12])
                if w > 0 and h != 0:
                    state["width"], state["height"] = w, abs(h)
            elif len(chunk_id) == 4 and chunk_id[2:] in (b"dc", b"db") \
                    and chunk_id[:2].isdigit():
                if chunk_size <= 0:
                    return "AVI movi frame chunk empty (fake header)"
                state["movi_bytes"] += chunk_size
            pos = body_end + (chunk_size % 2)
        return None

    err = walk(12, size, 0)
    if err:
        return None, None, err
    if state["duration"] is None:
        return None, None, "no parseable avih header"
    if not state["video"]:
        return None, None, "no vids stream (not a video)"
    if state["width"] <= 0 or state["height"] <= 0:
        return None, None, "video stream lacks strf dimensions (fake header)"
    if state["movi_bytes"] <= 0:
        return None, None, "no movi frame chunks (fake header, no frames)"
    return "avi", state["duration"], None


def probe_video(path):
    """Validate that path is a genuine, readable video container.

    Returns (container, duration_s_or_None, problem_or_None). Signature
    and header structure are parsed with the standard library only:
    MP4/MOV (ftyp + moov/mvhd + vide track), WebM/Matroska (EBML
    DocType + video track), AVI (RIFF + avih + vids stream). The file
    extension must agree with the container family. This proves the
    bytes are a parseable video container with a video track — it does
    not decode frames or verify visual content.
    """
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in VIDEO_EXTENSIONS:
        return None, None, (f"clip reference extension {ext or '(none)'!r} is not a "
                            "video container extension (mp4/mov/m4v/webm/mkv/avi)")
    try:
        size = path.stat().st_size
    except OSError as exc:
        return None, None, f"clip unreadable: {exc}"
    if size < 16:
        return None, None, "clip file is empty or too small to be a video container"
    try:
        with path.open("rb") as fh:
            magic = fh.read(12)
            fh.seek(0)
            if magic[4:8] == b"ftyp":
                container, duration, problem = _probe_iso(fh, size)
            elif magic[:4] == b"\x1a\x45\xdf\xa3":
                container, duration, problem = _probe_ebml(fh, size)
            elif magic[:4] == b"RIFF":
                container, duration, problem = _probe_avi(fh, size)
            else:
                return None, None, ("clip bytes have no recognised video container "
                                    "signature (mp4/mov/webm/mkv/avi); a renamed "
                                    "image/text file is not a clip")
    except OSError as exc:
        return None, None, f"clip unreadable: {exc}"
    if problem:
        return None, None, f"clip is not a readable video container: {problem}"
    if container != VIDEO_EXTENSIONS[ext]:
        return None, None, (f"clip extension {ext!r} does not match its container "
                            f"({container}); renamed files do not pass")
    return container, duration, None


def probe_image(path):
    """True if path starts with a recognised still-image signature."""
    try:
        with Path(path).open("rb") as fh:
            magic = fh.read(16)
    except OSError:
        return False
    return (magic.startswith(b"\x89PNG\r\n\x1a\n")
            or magic.startswith(b"\xff\xd8\xff")
            or magic.startswith((b"GIF87a", b"GIF89a"))
            or magic.startswith(b"BM")
            or (magic[:4] == b"RIFF" and magic[8:12] == b"WEBP")
            or (magic[4:8] == b"ftyp" and magic[8:12] in
                (b"avif", b"avis", b"heic", b"heix", b"mif1")))


VISUAL_EVIDENCE_TYPES = ("frame", "contact-sheet")
_LABEL_STOPWORDS = {"the", "a", "an", "at", "of", "on", "in", "to", "pre",
                    "post", "and", "with", "checked", "sample", "sampled"}


def _label_keywords(label):
    words = re.findall(r"[a-z0-9]+", (label or "").lower())
    return [w for w in words if len(w) >= 3 and w not in _LABEL_STOPWORDS]


def _claim_matches_label(claim, label):
    claim_words = re.findall(r"[a-z0-9]+", (claim or "").lower())
    for kw in _label_keywords(label):
        stem = kw[:4]
        if any(w.startswith(stem) or kw.startswith(w[:4]) and len(w) >= 4
               for w in claim_words):
            return True
    return False


def _location_is_frame_specific(location, time_s):
    """Sampled-frame evidence must record that frame's time, not a span.

    A broad range/tolerance (t=1.5s ±0.5s) may support a beat claim, but
    it does not identify which sampled frame was inspected. The recorded
    centre must be the sampled time (within 0.051s), a range must be
    narrow (<=0.1s wide) and contain it, or "frame 0" for t=0.
    """
    if not _is_str(location) or not location.strip():
        return False
    text = location.replace("−", "-")
    tol = 0.051
    m = re.search(r"(\d+(?:\.\d+)?)\s*s\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)\s*s", text)
    if m:
        centre, delta = float(m.group(1)), float(m.group(2))
        return delta <= 0.051 and abs(centre - time_s) <= tol
    m = re.search(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*s\b", text)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        return hi - lo <= 0.1 and lo - tol <= time_s <= hi + tol
    times = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*s\b", text)]
    if times:
        return any(abs(t - time_s) <= tol for t in times)
    return time_s == 0 and bool(re.search(r"\bframe\s*0\b", text, re.IGNORECASE))


def _sampling_evidence_problems(data, verify_base=None):
    """Bind every sampled frame to distinct, frame-specific visual evidence.

    Each frames_checked entry must reference a sufficient evidence item
    (by evidence_id, resolving unambiguously, or evidence_reference)
    that is visual (frame/contact-sheet, not a note/log), whose file is
    a genuine still image when verified against disk, whose recorded
    location identifies that frame's exact time, and whose claim matches
    the sample label keywords — or is explicitly bound by matching
    frame_id. One still cannot represent multiple sampled frames: the
    same evidence item, reference, or file hash reused across samples
    withholds, unless it is a contact sheet and every sharing sample
    documents a distinct frame_id and region.
    """
    problems = []
    sampling = (data.get("inspection") or {}).get("sampling") or {}
    frames = sampling.get("frames_checked") or []
    if not frames:
        return problems
    by_id, by_ref = {}, {}
    for _where, block in _all_blocks(data):
        for item in _sufficient_items(block):
            by_id.setdefault(item.get("id"), []).append(item)
            by_ref.setdefault(item["reference"].strip(), []).append(item)

    bound = []  # (index, frame, item) successfully resolved
    for i, fr in enumerate(frames):
        if not isinstance(fr, dict):
            continue
        w = f"inspection.sampling.frames_checked[{i}]"
        time_s = fr.get("time_s")
        label = fr.get("label") or ""
        ev_id = (fr.get("evidence_id") or "").strip()
        ev_ref = (fr.get("evidence_reference") or "").strip()
        frame_id = (fr.get("frame_id") or "").strip()
        if not ev_id and not ev_ref:
            problems.append(
                f"{w}: sampled frame at {time_s}s references no evidence item "
                "(evidence_id/evidence_reference required; unbound sampling "
                "cannot PASS)")
            continue
        candidates = by_id.get(ev_id, []) if ev_id else by_ref.get(ev_ref, [])
        if ev_id and ev_ref:
            candidates = [c for c in candidates
                          if c["reference"].strip() == ev_ref]
        named = ev_id or ev_ref
        if not candidates:
            problems.append(
                f"{w}: sampled frame at {time_s}s references unknown or "
                f"insufficient evidence {named!r}")
            continue
        if ev_id and len(candidates) > 1 and not ev_ref:
            problems.append(
                f"{w}: evidence_id {ev_id!r} is ambiguous ({len(candidates)} "
                "sufficient items share it); use unique evidence ids or "
                "add evidence_reference to disambiguate")
            continue

        def item_problems(item):
            probs = []
            if item.get("type", "other") not in VISUAL_EVIDENCE_TYPES:
                probs.append(
                    f"evidence {named!r} is type {item.get('type')!r}, not visual "
                    "frame/contact-sheet evidence (a note cannot be a sampled frame)")
            if not _location_is_frame_specific(item.get("location"), time_s):
                probs.append(
                    f"evidence {named!r} location does not identify the sampled "
                    f"frame at {time_s}s exactly (broad ranges/tolerances and "
                    "absurd timestamps do not bind a sampled frame)")
            item_frame_id = (item.get("frame_id") or "").strip()
            if frame_id and item_frame_id and frame_id != item_frame_id:
                probs.append(
                    f"frame_id {frame_id!r} does not match evidence frame_id "
                    f"{item_frame_id!r}")
            elif not (frame_id and frame_id == item_frame_id) \
                    and not _claim_matches_label(item.get("claim"), label):
                probs.append(
                    f"evidence {named!r} claim does not match sampled frame "
                    f"label {label!r} and no explicit frame_id binding is "
                    "recorded (unrelated claim at the same timestamp cannot PASS)")
            if verify_base is not None:
                target = _resolve_within(Path(verify_base),
                                         item["reference"].strip())
                if target is not None and target.is_file() \
                        and not probe_image(target):
                    probs.append(
                        f"evidence {named!r} file {item['reference']!r} is not a "
                        "genuine still image (no PNG/JPEG/GIF/WebP/BMP/AVIF "
                        "signature); text renamed as a frame cannot PASS")
            return probs

        scored = [(item_problems(c), c) for c in candidates]
        good = [c for probs, c in scored if not probs]
        if len(good) == 1:
            bound.append((i, fr, good[0]))
        elif len(good) > 1:
            problems.append(
                f"{w}: evidence reference {named!r} matches {len(good)} sufficient "
                "items for this frame; bind by unique evidence_id")
        else:
            # Report the closest candidate's problems (fewest), prefixed.
            best = min(scored, key=lambda pair: len(pair[0]))[0]
            problems.extend(f"{w}: {p}" for p in best)

    # Distinctness: one still, one sampled frame — contact-sheet regions
    # are the only documented exception.
    def sharing_ok(group):
        return all(
            item.get("type") == "contact-sheet"
            and (fr.get("frame_id") or "").strip()
            and (fr.get("region") or "").strip()
            for _i, fr, item in group) and len(
            {(fr.get("frame_id") or "").strip() for _i, fr, _it in group}) == len(group) \
            and len({(fr.get("region") or "").strip()
                     for _i, fr, _it in group}) == len(group)

    for key_name, key_fn in (
            ("evidence item", lambda fr, it: it.get("id")),
            ("evidence reference", lambda fr, it: it["reference"].strip()),
            ("evidence file hash", lambda fr, it: it.get("sha256"))):
        groups = {}
        for entry in bound:
            _i, fr, item = entry
            key = key_fn(fr, item)
            if key:
                groups.setdefault(key, []).append(entry)
        for key, group in groups.items():
            if len(group) > 1 and not sharing_ok(group):
                times = ", ".join(f"{fr.get('time_s')}s" for _i, fr, _it in group)
                problems.append(
                    f"inspection.sampling: same {key_name} {key!r} represents "
                    f"{len(group)} sampled frames ({times}); each sampled frame "
                    "needs distinct visual evidence, or a contact sheet with a "
                    "distinct documented frame_id and region per sample")
    return problems


def _effective_status(block):
    status = block.get("status", "unverified")
    if status == "pass":
        if not (block.get("evidence") or "").strip() and not block.get("evidence_items"):
            return "unverified", "marked pass with no evidence (evidence-or-unverified)"
        if not _sufficient_items(block):
            return "unverified", ("evidence exists but none judged sufficient for an "
                                  "exact claim (exists != supports != verified)")
    return status, None


def _resolve_within(base: Path, ref: str):
    """Resolve ref under base; return Path or None if it escapes (incl. symlink)."""
    base_r = Path(base).resolve()
    target = (base_r / ref)
    try:
        resolved = target.resolve()
    except OSError:
        return None
    if resolved != base_r and base_r not in resolved.parents:
        return None
    return resolved


def _all_blocks(data):
    blocks = []
    for el in data.get("settled_elements") or []:
        blocks.append((f"settled element {el['id']!r}", el))
    ins = data.get("inspection") or {}
    for k in ("full_view", "frame_zero"):
        if ins.get(k) is not None:
            blocks.append((f"inspection.{k}", ins[k]))
    for b in ins.get("beats") or []:
        blocks.append((f"beat {b['label']!r} at {b['time_s']}s", b))
    for r in data.get("references") or []:
        blocks.append((f"reference {r['id']!r} fault check", r))
    cons = (data.get("consistency") or {}).get("model_storyboard_prompt")
    if cons is not None:
        blocks.append(("consistency.model_storyboard_prompt", cons))
    return blocks


def checklist_digest(data) -> str:
    body = {k: v for k, v in data.items() if k != "freeze"}
    return _sha_bytes(_canonical(body))


def manifest_body(data, base=None):
    evidence = {}
    missing_evidence = []
    for where, block in _all_blocks(data):
        for item in block.get("evidence_items") or []:
            ref = (item.get("reference") or "").strip()
            if ref:
                # Never silently omit a hash: unsealed evidence is recorded
                # explicitly as null, and missing files are named.
                # A missing file's null hash must not be overwritten by
                # another item/legacy entry naming the same reference.
                if ref not in evidence or item.get("sha256") is None:
                    evidence[ref] = item.get("sha256")
                if base is not None:
                    target = _resolve_within(Path(base), ref)
                    if target is None or not target.is_file():
                        missing_evidence.append(ref)
        legacy = (block.get("evidence") or "").strip()
        if legacy and block.get("evidence_sha256"):
            if legacy not in evidence:
                evidence[legacy] = block["evidence_sha256"]
            if base is not None:
                target = _resolve_within(Path(base), legacy)
                if target is None or not target.is_file():
                    missing_evidence.append(legacy)
    artifacts = {}
    missing_artifacts = []
    for name, art in (data.get("artifacts") or {}).items():
        ref = (art.get("reference") or "").strip()
        artifacts[name] = {"reference": art.get("reference", ""),
                           "sha256": art.get("sha256")}
        if ref and base is not None:
            target = _resolve_within(Path(base), ref)
            if target is None or not target.is_file():
                missing_artifacts.append(name)
    return {"canongate_version": VERSION, "schema": SCHEMA_VERSION,
            "scene_id": (data.get("scene") or {}).get("id", ""),
            "checklist_sha256": checklist_digest(data),
            "required_artifacts": sorted(required_artifact_names(data)),
            "evidence_sha256": evidence, "artifacts": artifacts,
            "missing_evidence": sorted(set(missing_evidence)),
            "missing_artifacts": sorted(set(missing_artifacts))}


def freeze_manifest(data, base=None):
    body = manifest_body(data, base=base)
    manifest = dict(body)
    manifest["manifest_sha256"] = _sha_bytes(_canonical(body))
    return manifest


def _is_text_file(path):
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return False
    if not raw.strip() or b"\x00" in raw:
        return False
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _semantic_type_problems(data, verify_base=None):
    """P1: requirements/storyboard/semantic/type coherence.

    Evidence must be the right kind of thing and say the right kind of
    thing: settled elements/beats/full-view/frame-zero need sufficient
    visual evidence whose claim shares keywords with the element/beat;
    consistency needs a note/diff naming model, storyboard and prompt;
    evidence file signatures must agree with declared type; storyboard
    artifact must be a genuine image and prompt artifact readable text.
    """
    problems = []
    def visual_claim(block, text, where):
        items = [it for it in _sufficient_items(block)
                 if it.get("type") in VISUAL_EVIDENCE_TYPES]
        if block.get("status") == "pass" and not items:
            problems.append(f"{where}: pass needs sufficient visual evidence "
                            "(frame/contact-sheet), not note/log/other")
        elif items and text and not any(
                _claim_matches_label(it.get("claim"), text) for it in items):
            problems.append(f"{where}: sufficient evidence claim is semantically "
                            f"unrelated to {text!r}")
    for el in data.get("settled_elements") or []:
        visual_claim(el, el.get("description"), f"settled element {el['id']!r}")
        if not (el.get("requirement_ids") or []):
            problems.append(f"settled element {el['id']!r}: maps to no requirement "
                            "(traceability is mandatory, not optional)")
        for f in ("storyboard_ref", "prompt_ref"):
            if not (el.get(f) or "").strip():
                problems.append(f"settled element {el['id']!r}: {f} missing "
                                "(storyboard/prompt traceability required)")
    ins = data.get("inspection") or {}
    if ins.get("full_view"):
        visual_claim(ins["full_view"], "whole clip inspected", "inspection.full_view")
    if ins.get("frame_zero"):
        visual_claim(ins["frame_zero"], "frame zero", "inspection.frame_zero")
        items = _sufficient_items(ins["frame_zero"])
        if ins["frame_zero"].get("status") == "pass" and not any(
                _location_is_frame_specific(it.get("location"), 0.0) for it in items):
            problems.append("inspection.frame_zero: sufficient evidence location "
                            "must identify t=0/frame 0 exactly")
    for b in ins.get("beats") or []:
        visual_claim(b, b.get("label"), f"beat {b['label']!r}")
    cons = (data.get("consistency") or {}).get("model_storyboard_prompt")
    if cons and cons.get("status") == "pass":
        items = _sufficient_items(cons)
        if not any(it.get("type") in ("note", "diff", "log") for it in items):
            problems.append("consistency: pass needs sufficient note/diff/log evidence")
        if not any(all(w in (it.get("claim") or "").lower()
                       for w in ("model", "storyboard", "prompt")) for it in items):
            problems.append("consistency: evidence claim must name model, "
                            "storyboard and prompt (semantic scope)")
    if verify_base is not None:
        for where, block in _all_blocks(data):
            for item in _sufficient_items(block):
                ref = item["reference"].strip()
                target = _resolve_within(Path(verify_base), ref)
                if target is None or not target.is_file():
                    continue  # missing/escape already fails in record()
                typ = item.get("type")
                if typ in VISUAL_EVIDENCE_TYPES and not probe_image(target):
                    problems.append(f"{where}: evidence {ref!r} declared {typ} "
                                    "but is not a genuine still image")
                elif typ == "clip" and probe_video(target)[2]:
                    problems.append(f"{where}: evidence {ref!r} declared clip "
                                    "but is not a genuine video container")
                elif typ in ("note", "log", "diff") and not _is_text_file(target):
                    problems.append(f"{where}: evidence {ref!r} declared {typ} "
                                    "but is not readable UTF-8 text")
        artifacts = data.get("artifacts") or {}
        for name, kind in (("storyboard", "image"), ("prompt", "text")):
            art = artifacts.get(name) or {}
            ref = (art.get("reference") or "").strip()
            if not ref:
                continue
            target = _resolve_within(Path(verify_base), ref)
            if target is None or not target.is_file():
                continue
            if kind == "image" and not probe_image(target):
                problems.append(f"artifact 'storyboard': {ref!r} is not a "
                                "genuine still image")
            if kind == "text" and not _is_text_file(target):
                problems.append(f"artifact 'prompt': {ref!r} is not readable "
                                "UTF-8 text")
    return problems


def _mandatory_sampling_problems(data, duration=None):
    """Frame zero and half-second frames around every beat are mandatory."""
    problems = []
    sampling = (data.get("inspection") or {}).get("sampling") or {}
    frames = sampling.get("frames_checked") or []
    times = [fr.get("time_s") for fr in frames if isinstance(fr, dict)
             and isinstance(fr.get("time_s"), (int, float))]
    def has(t):
        return any(abs(x - t) <= 0.051 for x in times)
    if not has(0.0):
        problems.append("inspection.sampling: frame zero (t=0) sample is mandatory")
    seen = []
    for t in times:
        if any(abs(t - x) <= 0.051 for x in seen):
            problems.append(f"inspection.sampling: duplicate sampled time {t}s")
        seen.append(t)
    for b in (data.get("inspection") or {}).get("beats") or []:
        t = b.get("time_s")
        if not isinstance(t, (int, float)):
            continue
        required = {round(max(0.0, t - 0.5), 3), round(float(t), 3)}
        upper = t + 0.5
        if duration is None or upper <= duration + 0.051:
            required.add(round(upper, 3))
        elif duration is not None:
            required.add(round(float(duration), 3))
        for r in sorted(required):
            if not has(r):
                problems.append(
                    f"inspection.sampling: mandatory half-second sample at {r}s "
                    f"around beat {b.get('label')!r} ({t}s) missing")
    return problems


def gate(data, verify_base=None):
    failures, withholds = [], []

    def verify_file(where, ref, digest):
        target = _resolve_within(Path(verify_base), ref)
        if target is None:
            failures.append(f"{where}: evidence path escapes project (traversal/symlink): {ref}")
            return
        if not target.is_file():
            failures.append(f"{where}: evidence file missing: {ref}")
        elif digest and _sha_bytes(target.read_bytes()) != digest:
            failures.append(f"{where}: evidence hash mismatch: {ref} changed since sealed/frozen")

    def record(where, block):
        status, reason = _effective_status(block)
        if status == "fail":
            failures.append(f"{where}: FAIL" + (f" — {reason}" if reason else ""))
        elif status == "unverified":
            withholds.append(f"{where}: unverified" + (f" — {reason}" if reason else ""))
        elif verify_base is None:
            # PASS is a release verdict: it is never issued from the record
            # alone. Without a base directory the evidence files cannot be
            # shown to exist or to match their seals.
            withholds.append(f"{where}: evidence not verified against disk — "
                             "PASS requires existing, hash-sealed evidence files")
        else:
            for item in _sufficient_items(block):
                ref = item["reference"].strip()
                if not item.get("sha256"):
                    withholds.append(f"{where}: sufficient evidence {ref!r} without sha256 "
                                     "(unsealed evidence cannot PASS; seal it)")
                else:
                    verify_file(where, ref, item["sha256"])
            legacy = (block.get("evidence") or "").strip()
            if legacy and block.get("evidence_sha256"):
                verify_file(where, legacy, block["evidence_sha256"])

    elements = data.get("settled_elements") or []
    if not elements:
        withholds.append("settled_elements: empty — nothing was settled, so nothing can pass")
    for el in elements:
        record(f"settled element {el['id']!r}", el)

    # Requirement traceability
    mapped = set()
    for el in elements:
        mapped.update(el.get("requirement_ids") or [])
    reqs = data.get("requirements") or []
    if not reqs:
        withholds.append("requirements: empty — record mandatory requirements "
                         "before generation (traceability)")
    if reqs and not any(r.get("mandatory", True) for r in reqs):
        withholds.append("requirements: no mandatory requirement recorded")
    seen_desc = set()
    for req in reqs:
        desc = " ".join((req.get("description") or "").lower().split())
        if desc in seen_desc:
            withholds.append(f"requirement {req['id']!r}: duplicate requirement "
                             "description (semantic duplicate)")
        seen_desc.add(desc)
        if req.get("mandatory", True):
            if req["id"] not in mapped:
                withholds.append(f"requirement {req['id']!r}: mandatory but unmapped to any "
                                 "settled element (traceability)")
            if not (req.get("source") or "").strip():
                withholds.append(f"requirement {req['id']!r}: mandatory requirement "
                                 "needs a recorded source")

    ins = data.get("inspection") or {}
    if ins.get("full_view") is None:
        withholds.append("inspection.full_view: missing — inspect whole result before detail")
    else:
        record("inspection.full_view", ins["full_view"])
    if ins.get("frame_zero") is None:
        withholds.append("inspection.frame_zero: missing — frame zero itself must be inspected")
    else:
        record("inspection.frame_zero", ins["frame_zero"])
    beats = ins.get("beats") or []
    if not beats:
        withholds.append("inspection.beats: empty — list critical beats and inspect "
                         "half-second frames around each")
    for b in beats:
        record(f"beat {b['label']!r} at {b['time_s']}s", b)

    sampling = ins.get("sampling")
    if not sampling:
        withholds.append("inspection.sampling: missing — record actual frames/timestamps "
                         "checked and sampling strategy")
    else:
        if not (sampling.get("strategy") or "").strip():
            withholds.append("inspection.sampling.strategy: missing")
        if not sampling.get("frames_checked"):
            withholds.append("inspection.sampling.frames_checked: empty — no sampled "
                             "frames recorded")
        if not sampling.get("scene_boundaries_checked"):
            withholds.append("inspection.sampling.scene_boundaries_checked: not checked")
        if not sampling.get("transitions_checked"):
            withholds.append("inspection.sampling.transitions_checked: not checked")
        withholds.extend(_sampling_evidence_problems(data, verify_base=verify_base))

    for r in data.get("references") or []:
        record(f"reference {r['id']!r} fault check", r)

    cons = (data.get("consistency") or {}).get("model_storyboard_prompt")
    if cons is None:
        withholds.append("consistency.model_storyboard_prompt: missing")
    else:
        record("consistency.model_storyboard_prompt", cons)
    for c in (data.get("consistency") or {}).get("contradictions") or []:
        if c.get("status") == "unresolved":
            failures.append(f"contradiction {c.get('id', '?')!r}: unresolved — "
                            f"{c.get('description', '')} (storyboard/prompt/model "
                            "contradiction cannot pass)")

    withholds.extend(_semantic_type_problems(data, verify_base=verify_base))
    if not data.get("failure_patterns_checked"):
        withholds.append("failure_patterns_checked: empty — check against failure-pattern catalog")

    # Required artifacts are part of the release record. The clip is
    # always required (artifacts empty cannot PASS); storyboard /
    # prompt / reference are required only when configured. A required
    # artifact absent from the record withholds; a named artifact whose
    # file is missing or changed fails; unsealed withholds. Optional
    # artifacts with no reference are simply not part of the record.
    artifacts = data.get("artifacts") or {}
    required_names = required_artifact_names(data)
    for name in sorted(required_names):
        art = artifacts.get(name)
        if not isinstance(art, dict) or not (art.get("reference") or "").strip():
            withholds.append(
                f"artifact {name!r}: required artifact missing from record "
                "(clip is always mandatory; configure storyboard/prompt/"
                "reference via required_artifacts)")
    clip_info = None
    for name, art in artifacts.items():
        ref = (art.get("reference") or "").strip()
        if not ref:
            continue  # required case already withheld above
        elif verify_base is None:
            withholds.append(f"artifact {name!r}: not verified against disk — "
                             "PASS requires existing, hash-sealed artifacts")
        elif not art.get("sha256"):
            withholds.append(f"artifact {name!r}: reference {ref!r} without sha256 "
                             "(unsealed artifact cannot PASS; freeze seals it)")
        else:
            before = len(failures)
            verify_file(f"artifact {name!r}", ref, art["sha256"])
            if name == "clip" and len(failures) == before:
                # The clip must be a genuine readable video container,
                # not a renamed image/text file with a matching hash.
                target = _resolve_within(Path(verify_base), ref)
                container, duration, problem = probe_video(target)
                if problem:
                    failures.append(f"artifact 'clip': {problem}")
                else:
                    clip_info = {"container": container, "duration_s": duration}
                    if duration is not None:
                        for fr in (sampling or {}).get("frames_checked") or []:
                            t = fr.get("time_s")
                            if isinstance(t, (int, float)) and t > duration + 0.051:
                                withholds.append(
                                    f"inspection.sampling: sampled frame at {t}s is "
                                    f"beyond clip duration {duration:.3f}s")
                        for b in beats:
                            if b.get("time_s", 0) > duration + 0.051:
                                withholds.append(
                                    f"beat {b['label']!r} at {b['time_s']}s is beyond "
                                    f"clip duration {duration:.3f}s")

    withholds.extend(_mandatory_sampling_problems(
        data, duration=(clip_info or {}).get("duration_s")))

    # Freeze / manifest integrity
    freeze = data.get("freeze")
    if freeze:
        body = {k: v for k, v in freeze.items() if k != "manifest_sha256"}
        if _sha_bytes(_canonical(body)) != freeze.get("manifest_sha256"):
            failures.append("freeze manifest: digest mismatch — manifest tampered")
        else:
            expected = manifest_body(data, base=verify_base)
            for field, want in expected.items():
                if freeze.get(field) != want:
                    failures.append(
                        f"freeze field {field!r}: does not match recomputed "
                        "manifest (freeze fields are integrity-checked, not "
                        "self-certifying; re-freeze required)")
            if freeze.get("checklist_sha256") != checklist_digest(data):
                failures.append("freeze: checklist/prompt/evidence record changed after "
                                "freeze — approval does not transfer; re-freeze required")
            # An incomplete freeze is explicit in the manifest and can
            # never PASS: missing files fail, unsealed entries withhold.
            for ref in freeze.get("missing_evidence") or []:
                failures.append(f"freeze: evidence file missing at freeze: {ref}")
            for name in freeze.get("missing_artifacts") or []:
                failures.append(f"freeze: artifact {name!r} missing at freeze")
            for ref, digest in (freeze.get("evidence_sha256") or {}).items():
                if not digest:
                    withholds.append(f"freeze evidence {ref!r}: no sha256 recorded "
                                     "(incomplete freeze cannot PASS)")
                elif verify_base is not None:
                    verify_file("freeze evidence", ref, digest)
            for name, art in (freeze.get("artifacts") or {}).items():
                ref = (art.get("reference") or "").strip()
                if ref and art.get("sha256") and verify_base is not None:
                    verify_file(f"freeze artifact {name!r}", ref, art["sha256"])
                elif ref and not art.get("sha256"):
                    withholds.append(f"freeze artifact {name!r}: no sha256 recorded "
                                     "(incomplete freeze cannot PASS)")

    verdict = "FAIL" if failures else ("WITHHOLD" if withholds else "PASS")
    # Dedupe preserve order
    failures = list(dict.fromkeys(failures))
    withholds = list(dict.fromkeys(withholds))
    return {"verdict": verdict, "failures": failures, "withholds": withholds,
            "version": VERSION, "clip": clip_info,
            "manifest_sha256": (freeze or {}).get("manifest_sha256")}


# ---------------------------------------------------------------- report

def _status_line(block):
    status, reason = _effective_status(block)
    parts = [status.upper()]
    for item in block.get("evidence_items") or []:
        parts.append(f"evidence[{item.get('id')}]: `{item.get('reference')}` "
                     f"({item.get('type')}, {item.get('location')}) "
                     f"claim: {item.get('claim')} — sufficiency: {item.get('sufficiency')}")
    if (block.get("evidence") or "").strip():
        parts.append(f"evidence: `{block['evidence'].strip()}`")
    if (block.get("note") or "").strip():
        parts.append(block["note"].strip())
    if reason:
        parts.append(f"({reason})")
    return " — ".join(parts)


def render_report(data, result):
    scene = data.get("scene") or {}
    ins = scene.get("instruction") or {}
    lines = [f"# CanonGate report — {scene.get('id', '?')}", "",
             f"CanonGate version: {VERSION} (schema {SCHEMA_VERSION})", ""]
    if scene.get("title"):
        lines += [f"**Scene:** {scene['title']}", ""]
    freeze = data.get("freeze")
    if freeze:
        lines += [f"Frozen manifest SHA-256: `{freeze.get('manifest_sha256')}`",
                  f"Frozen checklist SHA-256: `{freeze.get('checklist_sha256')}`",
                  f"Frozen CanonGate version: {freeze.get('canongate_version')}", ""]
    else:
        lines += ["Not frozen: approval is not bound to artifact hashes. "
                  "Run `freeze` before relying on this report.", ""]
    lines += [f"## Verdict: {result['verdict']}", ""]
    if result["verdict"] == "PASS":
        lines += ["Every settled element passed with sufficient evidence for its exact "
                  "claim, mandatory requirements are mapped, sampled frames passed, "
                  "and no unresolved contradiction is recorded.",
                  "",
                  "**Sampling honesty:** this PASS covers the sampled frames/timestamps "
                  "listed below, each bound to distinct visual evidence whose claim or "
                  "frame_id matches that sample. It is not a guarantee that every frame "
                  "of the whole clip is correct, and CanonGate does not decode the clip "
                  "or verify that evidence stills were extracted from it. Evidence "
                  "exists != evidence supports != verified; sufficiency judgements "
                  "are recorded per claim.",
                  "",
                  "**Hash integrity != reviewer authenticity:** SHA-256 seals prove the "
                  "evidence/artifact bytes are unchanged since sealing. They do not prove "
                  "who reviewed them, that the evidence came from this clip/take, or that "
                  "the sufficiency judgement was honest. CanonGate has no signing keys; "
                  "reviewer identity and judgement remain matters of trust and record.", ""]
    if result["failures"]:
        lines += ["### Failures", ""] + [f"- {x}" for x in result["failures"]] + [""]
    if result["withholds"]:
        lines += ["### Withheld (unverified)", ""] + [f"- {x}" for x in result["withholds"]] + [""]
    lines += ["## Instruction", "",
              f"- **Base / source:** {ins.get('base') or '(not recorded)'}",
              f"- **Change:** {ins.get('change') or '(not recorded)'}",
              "- **Must remain unchanged:** " + (", ".join(ins.get("unchanged") or []) or "(not recorded)"),
              "", "## Requirements (traceability)", ""]
    reqs = data.get("requirements") or []
    mapped = {}
    for el in data.get("settled_elements") or []:
        for rid in el.get("requirement_ids") or []:
            mapped.setdefault(rid, []).append(el["id"])
    if reqs:
        for r in reqs:
            lines.append(f"- `{r['id']}` {'mandatory' if r.get('mandatory', True) else 'optional'}: "
                         f"{r['description']} — mapped to: {', '.join(mapped.get(r['id'], [])) or 'UNMAPPED'}")
    else:
        lines.append("- (none recorded)")
    lines += ["", "## Settled elements", ""]
    elements = data.get("settled_elements") or []
    if elements:
        for el in elements:
            trace = []
            if el.get("requirement_ids"):
                trace.append("requirements: " + ",".join(el["requirement_ids"]))
            if el.get("storyboard_ref"):
                trace.append(f"storyboard: {el['storyboard_ref']}")
            if el.get("prompt_ref"):
                trace.append(f"prompt: {el['prompt_ref']}")
            lines.append(f"- `{el['id']}` {el['description']} — {_status_line(el)}"
                         + (f" [{'; '.join(trace)}]" if trace else ""))
    else:
        lines.append("- (none recorded)")
    inspection = data.get("inspection") or {}
    lines += ["", "## Inspection (sampled)", ""]
    for k, label in (("full_view", "Full view"), ("frame_zero", "Frame zero")):
        block = inspection.get(k)
        lines.append(f"- **{label}:** " + (_status_line(block) if block else "MISSING"))
    beats = inspection.get("beats") or []
    if beats:
        for b in beats:
            lines.append(f"- **Beat {b['label']} @ {b['time_s']}s:** {_status_line(b)}")
    else:
        lines.append("- **Critical beats:** none recorded")
    sampling = inspection.get("sampling") or {}
    lines += ["", "### Sampling record", "",
              f"- Strategy: {sampling.get('strategy') or '(not recorded)'}",
              f"- Scene boundaries checked: {bool(sampling.get('scene_boundaries_checked'))}",
              f"- Transitions checked: {bool(sampling.get('transitions_checked'))}",
              "- Frames/timestamps actually checked:"]
    frames = sampling.get("frames_checked") or []
    if frames:
        for fr in frames:
            bound = fr.get("evidence_id") or fr.get("evidence_reference") or "UNBOUND"
            extra = ""
            if fr.get("frame_id"):
                extra += f" frame_id: {fr['frame_id']}"
            if fr.get("region"):
                extra += f" region: {fr['region']}"
            lines.append(f"  - {fr.get('time_s')}s {fr.get('label', '')} "
                         f"[evidence: {bound}{extra}]".rstrip())
    else:
        lines.append("  - (none recorded)")
    lines += ["", "Sampled frames passed is the claim; the whole clip is not thereby guaranteed.", "",
              "## References checked for carried faults", ""]
    refs = data.get("references") or []
    lines += [f"- `{r['id']}` — {_status_line(r)}" for r in refs] or ["- (none recorded)"]
    cons = (data.get("consistency") or {}).get("model_storyboard_prompt")
    lines += ["", "## Three-way consistency (model / storyboard / prompt)", "",
              "- " + (_status_line(cons) if cons else "MISSING")]
    contradictions = (data.get("consistency") or {}).get("contradictions") or []
    if contradictions:
        lines += ["", "### Contradictions", ""]
        for c in contradictions:
            lines.append(f"- `{c.get('id', '?')}` {c.get('status')}: {c.get('description')}")
    lines += ["", "## Artifacts (clip always required)", ""]
    artifacts = data.get("artifacts") or {}
    required_names = required_artifact_names(data)
    for name in sorted(set(artifacts) | required_names):
        art = artifacts.get(name) or {}
        ref = (art.get("reference") or "").strip()
        line = (f"- `{name}` {'required' if name in required_names else 'optional'}: "
                + (f"`{ref}` sha256: {art.get('sha256') or 'UNSEALED'}"
                   if ref else "MISSING from record"))
        if name == "clip" and result.get("clip"):
            dur = result["clip"].get("duration_s")
            line += (f" container: {result['clip']['container']}"
                     + (f", duration: {dur:.3f}s" if dur is not None else "")
                     + " (signature/header parsed; frames not decoded)")
        lines.append(line)
    lines += ["", "## Failure patterns checked", ""]
    patterns = data.get("failure_patterns_checked") or []
    lines += [f"- `{p}`" for p in patterns] or ["- (none recorded)"]
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- IO / commands

def load_checklist(path: Path):
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, [f"cannot read {path}: {exc}"]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [f"{path}: invalid JSON (partial/interrupted state never passes) — {exc}"]
    return data, validate(data)


def atomic_write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _print_errors(errors):
    for e in errors:
        print(f"invalid: {e}", file=sys.stderr)


def cmd_init(args):
    path = Path(args.path)
    if path.exists() and not args.force:
        print(f"refusing to overwrite {path} (use --force)", file=sys.stderr)
        return 2
    atomic_write(path, json.dumps(blank_checklist(args.scene, args.title), indent=2) + "\n")
    print(f"wrote blank checklist to {path}")
    print("Fill in instruction, requirements and settled elements BEFORE generating.")
    return 0


def cmd_check(args):
    data, errors = load_checklist(Path(args.path))
    if errors:
        _print_errors(errors); return 2
    # Default check/report always verify evidence against disk:
    # PASS is never issued from the record alone (--verify-evidence
    # is retained for compatibility and is now the default).
    result = gate(data, verify_base=Path(args.path).parent)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"verdict: {result['verdict']}")
        if result.get("manifest_sha256"):
            print(f"manifest_sha256: {result['manifest_sha256']}")
        for x in result["failures"]:
            print(f"  FAIL     {x}")
        for x in result["withholds"]:
            print(f"  WITHHOLD {x}")
    return 0 if result["verdict"] == "PASS" else 1


def cmd_report(args):
    data, errors = load_checklist(Path(args.path))
    if errors:
        _print_errors(errors); return 2
    # Default check/report always verify evidence against disk:
    # PASS is never issued from the record alone (--verify-evidence
    # is retained for compatibility and is now the default).
    result = gate(data, verify_base=Path(args.path).parent)
    report = render_report(data, result)
    if args.output:
        atomic_write(Path(args.output), report)
        print(f"wrote {args.output} (verdict: {result['verdict']})")
    else:
        print(report)
    return 0 if result["verdict"] == "PASS" else 1


def cmd_mark(args):
    path = Path(args.path)
    data, errors = load_checklist(path)
    if errors:
        _print_errors(errors); return 2
    for el in data.get("settled_elements") or []:
        if el["id"] != args.element:
            continue
        if args.sufficiency == "sufficient" and not (args.location or "").strip():
            print("rejected: sufficient evidence requires a non-empty --location "
                  "(timestamp/frame/location where the claim was checked)",
                  file=sys.stderr)
            return 2
        if args.sufficiency == "sufficient" and not (args.claim or "").strip():
            print("rejected: sufficient evidence requires a non-empty --claim",
                  file=sys.stderr)
            return 2
        # Build prospective state; reject invalid transitions without writing.
        import copy
        new_el = copy.deepcopy(el)
        new_el["status"] = args.status
        if args.evidence is not None:
            new_el["evidence"] = args.evidence
            item = {"id": args.evidence_id or f"ev-{len(new_el.get('evidence_items') or []) + 1}",
                    "reference": args.evidence, "type": args.evidence_type,
                    "claim": args.claim or "", "location": args.location or "",
                    "sufficiency": args.sufficiency}
            if args.seal:
                target = _resolve_within(path.parent, args.evidence)
                if target is None:
                    print("cannot seal: evidence path escapes project", file=sys.stderr); return 2
                if not target.is_file():
                    print(f"cannot seal: evidence file not found: {args.evidence}", file=sys.stderr); return 2
                digest = _sha_bytes(target.read_bytes())
                item["sha256"] = digest
                new_el["evidence_sha256"] = digest
            items = [it for it in new_el.get("evidence_items") or [] if it.get("id") != item["id"]]
            items.append(item)
            new_el["evidence_items"] = items
        elif args.seal:
            evidence = (new_el.get("evidence") or "").strip()
            target = _resolve_within(path.parent, evidence) if evidence else None
            if target is None or not target.is_file():
                print(f"cannot seal: evidence file not found within project: {evidence}", file=sys.stderr); return 2
            new_el["evidence_sha256"] = _sha_bytes(target.read_bytes())
        if args.note is not None:
            new_el["note"] = args.note
        if args.status == "pass" and not _sufficient_items(new_el):
            print("rejected transition: pass requires evidence judged sufficient for an "
                  "exact claim (--evidence --claim --location --sufficiency sufficient). "
                  "WITHHOLD cannot be manually overridden to PASS.", file=sys.stderr)
            return 2
        el.clear(); el.update(new_el)
        # Any edit after freeze invalidates freeze explicitly.
        if "freeze" in data:
            del data["freeze"]
            print("note: freeze removed — checklist changed after freeze; re-freeze required")
        atomic_write(path, json.dumps(data, indent=2) + "\n")
        print(f"{args.element}: {args.status}")
        return 0
    print(f"no settled element with id {args.element!r}", file=sys.stderr)
    return 2


def cmd_freeze(args):
    path = Path(args.path)
    data, errors = load_checklist(path)
    if errors:
        _print_errors(errors); return 2
    # Seal artifact/evidence hashes from disk where files exist. Missing
    # files are never silently omitted: without --require-pass they are
    # recorded explicitly in the manifest (missing_evidence /
    # missing_artifacts, hash null) and the verdict cannot PASS; with
    # --require-pass freeze refuses unless every required evidence file
    # and artifact exists, is hash-bound, and the gate verdict is PASS.
    base = path.parent
    for name, art in (data.get("artifacts") or {}).items():
        ref = (art.get("reference") or "").strip()
        if ref:
            target = _resolve_within(base, ref)
            if target is None:
                print(f"cannot freeze: artifact {name!r} escapes project: {ref}", file=sys.stderr); return 2
            if target.is_file():
                # Seal unsealed artifacts; never reseal over an existing
                # hash — a mismatch must fail, not be silently rebound.
                if not art.get("sha256"):
                    art["sha256"] = _sha_bytes(target.read_bytes())
            else:
                art["sha256"] = None
    for _where, block in _all_blocks(data):
        legacy = (block.get("evidence") or "").strip()
        if legacy:
            target = _resolve_within(base, legacy)
            if target is None or not target.is_file():
                block["evidence_sha256"] = None
        for item in block.get("evidence_items") or []:
            ref = (item.get("reference") or "").strip()
            if ref:
                target = _resolve_within(base, ref)
                if target is None:
                    print(f"cannot freeze: evidence escapes project: {ref}", file=sys.stderr); return 2
                if target.is_file():
                    if not item.get("sha256"):
                        item["sha256"] = _sha_bytes(target.read_bytes())
                else:
                    item["sha256"] = None
    # Freeze always verifies against disk; --verify-evidence is retained
    # for compatibility and is now the default.
    result = gate(data, verify_base=base)
    if args.require_pass and result["verdict"] != "PASS":
        print(f"refusing to freeze --require-pass: verdict {result['verdict']} — "
              "all required evidence/artifacts must exist and be hash-bound "
              "(use without --require-pass to freeze a withheld/failed record)",
              file=sys.stderr)
        for x in result["failures"]:
            print(f"  FAIL     {x}", file=sys.stderr)
        for x in result["withholds"]:
            print(f"  WITHHOLD {x}", file=sys.stderr)
        return 1
    data["freeze"] = freeze_manifest(data, base=base)
    atomic_write(path, json.dumps(data, indent=2) + "\n")
    print(f"frozen: manifest_sha256 {data['freeze']['manifest_sha256']}")
    print(f"checklist_sha256 {data['freeze']['checklist_sha256']}")
    print(f"verdict at freeze: {result['verdict']}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="canongate",
        description="Verification gate for AI video production. Refuses PASS while any "
                    "settled element is failed, unverified, or lacking sufficient evidence.")
    parser.add_argument("--version", action="version", version=f"canongate {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init", help="create a blank checklist JSON")
    p.add_argument("path"); p.add_argument("--scene", default="scene-001")
    p.add_argument("--title", default=""); p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)
    p = sub.add_parser("check", help="validate and print the verdict")
    p.add_argument("path"); p.add_argument("--json", action="store_true")
    p.add_argument("--verify-evidence", action="store_true",
                   help="verify evidence against disk (now the default; retained for compatibility)")
    p.set_defaults(func=cmd_check)
    p = sub.add_parser("report", help="write a Markdown gate report")
    p.add_argument("path"); p.add_argument("-o", "--output", default="")
    p.add_argument("--verify-evidence", action="store_true")
    p.set_defaults(func=cmd_report)
    p = sub.add_parser("mark", help="record a verdict for one element")
    p.add_argument("path"); p.add_argument("--element", required=True)
    p.add_argument("--status", required=True, choices=STATUSES)
    p.add_argument("--evidence", default=None)
    p.add_argument("--evidence-id", default=None)
    p.add_argument("--evidence-type", default="frame", choices=EVIDENCE_TYPES)
    p.add_argument("--claim", default=None, help="exact claim this evidence supports")
    p.add_argument("--location", default=None, help="timestamp/frame/location in evidence")
    p.add_argument("--sufficiency", default="unjudged", choices=SUFFICIENCY)
    p.add_argument("--note", default=None)
    p.add_argument("--seal", action="store_true", help="record SHA-256 of evidence file")
    p.set_defaults(func=cmd_mark)
    p = sub.add_parser("freeze", help="bind approval to checklist/evidence/artifact hashes")
    p.add_argument("path")
    p.add_argument("--verify-evidence", action="store_true")
    p.add_argument("--require-pass", action="store_true",
                   help="only freeze if gate verdict is PASS")
    p.set_defaults(func=cmd_freeze)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
