"""CanonGate tests. Run from the repo root:

    python3 -m unittest discover -s tests -v
"""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import canongate  # noqa: E402

EXAMPLE = (
    Path(__file__).resolve().parent.parent
    / "examples"
    / "lighthouse-keeper.json"
)


def load_example() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


class GateVerdictTests(unittest.TestCase):
    def test_example_passes(self):
        data = load_example()
        self.assertEqual(canongate.validate(data), [])
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["withholds"], [])

    def test_failed_element_fails_gate(self):
        data = load_example()
        data["settled_elements"][0]["status"] = "fail"
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "FAIL")
        self.assertTrue(any("coat-and-beard" in f for f in result["failures"]))

    def test_unverified_element_blocks_pass(self):
        data = load_example()
        data["settled_elements"][1]["status"] = "unverified"
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("door-entry" in w for w in result["withholds"]))

    def test_pass_without_evidence_counts_as_unverified(self):
        data = load_example()
        data["settled_elements"][0]["evidence"] = ""
        data["settled_elements"][0]["evidence_items"] = []
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(
            any("evidence-or-unverified" in w for w in result["withholds"])
        )

    def test_missing_frame_zero_blocks_pass(self):
        data = load_example()
        del data["inspection"]["frame_zero"]
        self.assertEqual(canongate.validate(data), [])
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("frame_zero" in w for w in result["withholds"]))

    def test_unverified_frame_zero_blocks_pass(self):
        data = load_example()
        data["inspection"]["frame_zero"]["status"] = "unverified"
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "WITHHOLD")

    def test_failed_beat_fails_gate(self):
        data = load_example()
        data["inspection"]["beats"][2]["status"] = "fail"
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "FAIL")

    def test_reference_carrying_fault_fails_gate(self):
        data = load_example()
        data["references"][0]["status"] = "fail"
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "FAIL")

    def test_empty_settled_elements_withholds(self):
        data = load_example()
        data["settled_elements"] = []
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "WITHHOLD")

    def test_blank_checklist_withholds_not_passes(self):
        data = canongate.blank_checklist()
        data["settled_elements"][0]["description"] = "something settled"
        self.assertEqual(canongate.validate(data), [])
        self.assertEqual(canongate.gate(data)["verdict"], "WITHHOLD")


class ValidationTests(unittest.TestCase):
    def test_bad_status_is_invalid(self):
        data = load_example()
        data["settled_elements"][0]["status"] = "probably-fine"
        self.assertTrue(canongate.validate(data))

    def test_duplicate_element_ids_invalid(self):
        data = load_example()
        data["settled_elements"][1]["id"] = data["settled_elements"][0]["id"]
        self.assertTrue(canongate.validate(data))

    def test_unknown_failure_pattern_invalid(self):
        data = load_example()
        data["failure_patterns_checked"] = ["vibes"]
        self.assertTrue(canongate.validate(data))

    def test_wrong_schema_version_invalid(self):
        data = load_example()
        data["canongate"] = "9.9"
        self.assertTrue(canongate.validate(data))


class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        return canongate.main(list(argv))

    def test_check_example_exit_zero(self):
        self.assertEqual(self.run_cli("check", str(EXAMPLE)), 0)

    def test_init_then_check_withholds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "scene.json")
            self.assertEqual(self.run_cli("init", path, "--scene", "s1"), 0)
            # Blank template must WITHHOLD (exit 1), never PASS untouched.
            self.assertEqual(self.run_cli("check", path), 1)
            # Refuses to overwrite without --force.
            self.assertEqual(self.run_cli("init", path), 2)

    def test_mark_and_report_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            checklist = Path(tmp) / "scene.json"
            data = load_example()
            data["settled_elements"][0]["status"] = "unverified"
            data["settled_elements"][0]["evidence"] = ""
            checklist.write_text(json.dumps(data), encoding="utf-8")
            import shutil
            shutil.copytree(EXAMPLE.parent, tmp, dirs_exist_ok=True)
            checklist.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(self.run_cli("check", str(checklist)), 1)

            self.assertEqual(
                self.run_cli(
                    "mark", str(checklist),
                    "--element", "coat-and-beard",
                    "--status", "pass",
                    "--evidence", "frames/frame-0000.png",
                    "--claim", "Keeper wears yellow oilskin coat, grey beard, no hat",
                    "--location", "t=0.0s frame 0",
                    "--sufficiency", "sufficient",
                    "--seal",
                ),
                0,
            )
            self.assertEqual(self.run_cli("check", str(checklist)), 0)

            report = Path(tmp) / "report.md"
            self.assertEqual(
                self.run_cli("report", str(checklist), "-o", str(report)), 0
            )
            text = report.read_text(encoding="utf-8")
            self.assertIn("Verdict: PASS", text)
            self.assertIn("coat-and-beard", text)

    def test_report_of_failure_names_the_fault(self):
        data = load_example()
        data = copy.deepcopy(data)
        data["settled_elements"][3]["status"] = "fail"
        data["settled_elements"][3]["note"] = "lamp glows at 6s"
        result = canongate.gate(data)
        text = canongate.render_report(data, result)
        self.assertIn("Verdict: FAIL", text)
        self.assertIn("lamp-dark-until-match", text)


if __name__ == "__main__":
    unittest.main()


class HashLockTests(unittest.TestCase):
    """Evidence hash-locking (Gemini review, 2026-12-25)."""

    def _sealed_checklist(self, tmp):
        frame = Path(tmp) / "frame-0000.png"
        frame.write_bytes(b"fake frame bytes")
        import hashlib

        digest = hashlib.sha256(frame.read_bytes()).hexdigest()
        data = load_example()
        blocks = (
            list(data["settled_elements"])
            + [data["inspection"]["full_view"], data["inspection"]["frame_zero"]]
            + list(data["inspection"]["beats"])
            + list(data["references"])
            + [data["consistency"]["model_storyboard_prompt"]]
        )
        for block in blocks:
            block["evidence"] = "frame-0000.png"
            block["evidence_sha256"] = digest
            for item in block.get("evidence_items") or []:
                item["reference"] = "frame-0000.png"
                item["sha256"] = digest
        data["required_artifacts"] = ["clip"]
        data["artifacts"] = {"clip": {"reference": "frame-0000.png",
                                      "sha256": digest, "required": True}}
        return data

    def test_verify_evidence_passes_when_hashes_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = self._sealed_checklist(tmp)
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "PASS")

    def test_swapped_evidence_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = self._sealed_checklist(tmp)
            (Path(tmp) / "frame-0000.png").write_bytes(b"different take")
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "FAIL")
            self.assertTrue(
                any("hash mismatch" in f for f in result["failures"])
            )

    def test_missing_evidence_file_fails_in_verify_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = self._sealed_checklist(tmp)
            (Path(tmp) / "frame-0000.png").unlink()
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "FAIL")

    def test_unsealed_pass_withholds_in_verify_mode(self):
        data = load_example()
        for _where, block in canongate._all_blocks(data):
            block.pop("evidence_sha256", None)
            for item in block.get("evidence_items") or []:
                item.pop("sha256", None)
        for art in data["artifacts"].values():
            art.pop("sha256", None)
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")

    def test_bad_hash_shape_invalid(self):
        data = load_example()
        data["settled_elements"][0]["evidence_sha256"] = "not-a-hash"
        self.assertTrue(canongate.validate(data))


class AdversarialTests(unittest.TestCase):
    """GPT adversarial review, 2026-12-25."""

    def run_cli(self, *argv):
        return canongate.main(list(argv))

    def _write(self, tmp, data, name="scene.json"):
        path = Path(tmp) / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_missing_evidence_cannot_pass(self):
        data = load_example()
        data["settled_elements"][0]["evidence"] = ""
        data["settled_elements"][0]["evidence_items"] = []
        self.assertEqual(canongate.gate(data)["verdict"], "WITHHOLD")

    def test_insufficient_evidence_cannot_pass(self):
        data = load_example()
        data["settled_elements"][0]["evidence_items"][0]["sufficiency"] = "insufficient"
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("exists != supports" in w for w in result["withholds"]))

    def test_unmapped_mandatory_requirement_withholds(self):
        data = load_example()
        data["requirements"].append({"id": "req-extra", "description": "x", "mandatory": True})
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("req-extra" in w and "unmapped" in w for w in result["withholds"]))

    def test_conflicting_duplicate_ids_invalid(self):
        data = load_example()
        dup = copy.deepcopy(data["settled_elements"][0])
        dup["description"] = "conflicting description"
        data["settled_elements"].append(dup)
        self.assertTrue(canongate.validate(data))
        data = load_example()
        data["requirements"].append({"id": "req-identity", "description": "other", "mandatory": True})
        self.assertTrue(canongate.validate(data))

    def test_unresolved_contradiction_cannot_pass(self):
        data = load_example()
        data["consistency"]["contradictions"] = [
            {"id": "c1", "status": "unresolved",
             "description": "Storyboard door left, prompt door right"}]
        result = canongate.gate(data)
        self.assertEqual(result["verdict"], "FAIL")
        self.assertTrue(any("contradiction" in f for f in result["failures"]))

    def test_sampling_missing_withholds(self):
        data = load_example()
        del data["inspection"]["sampling"]
        self.assertEqual(canongate.gate(data)["verdict"], "WITHHOLD")
        data = load_example()
        data["inspection"]["sampling"]["frames_checked"] = []
        self.assertEqual(canongate.gate(data)["verdict"], "WITHHOLD")

    def test_report_sampling_honesty(self):
        data = load_example()
        text = canongate.render_report(data, canongate.gate(data, verify_base=EXAMPLE.parent))
        self.assertIn("not a guarantee", text)
        self.assertIn("Frames/timestamps actually checked", text)

    def test_mark_cannot_override_withhold_without_sufficiency(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = load_example()
            data["settled_elements"][0]["status"] = "unverified"
            data["settled_elements"][0]["evidence"] = ""
            data["settled_elements"][0]["evidence_items"] = []
            path = self._write(tmp, data)
            before = path.read_text()
            self.assertEqual(self.run_cli("mark", str(path), "--element", "coat-and-beard",
                                          "--status", "pass",
                                          "--evidence", "frames/frame-0000.png"), 2)
            self.assertEqual(path.read_text(), before)  # rejected transition writes nothing

    def _frozen(self, tmp):
        # Evidence + artifact files on disk, sealed, frozen.
        import hashlib
        frame = Path(tmp) / "frame-0000.png"; frame.write_bytes(b"frame")
        prompt = Path(tmp) / "prompt.md"; prompt.write_text("prompt v1")
        digest = hashlib.sha256(frame.read_bytes()).hexdigest()
        data = load_example()
        blocks = (list(data["settled_elements"])
                  + [data["inspection"]["full_view"], data["inspection"]["frame_zero"]]
                  + list(data["inspection"]["beats"]) + list(data["references"])
                  + [data["consistency"]["model_storyboard_prompt"]])
        for block in blocks:
            block["evidence"] = "frame-0000.png"
            block["evidence_sha256"] = digest
            for item in block.get("evidence_items") or []:
                item["reference"] = "frame-0000.png"; item["sha256"] = digest
        data["required_artifacts"] = ["clip", "prompt"]
        data["artifacts"] = {"prompt": {"reference": "prompt.md", "required": True},
                             "clip": {"reference": "frame-0000.png", "required": True}}
        path = self._write(tmp, data)
        self.assertEqual(self.run_cli("freeze", str(path), "--verify-evidence",
                                      "--require-pass"), 0)
        return path

    def test_freeze_then_check_passes_and_report_names_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._frozen(tmp)
            self.assertEqual(self.run_cli("check", str(path), "--verify-evidence"), 0)
            report = Path(tmp) / "r.md"
            self.assertEqual(self.run_cli("report", str(path), "-o", str(report),
                                          "--verify-evidence"), 0)
            text = report.read_text()
            data = json.loads(path.read_text())
            self.assertIn(data["freeze"]["manifest_sha256"], text)

    def test_replaced_evidence_invalidates_freeze(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._frozen(tmp)
            (Path(tmp) / "frame-0000.png").write_bytes(b"swapped take")
            self.assertEqual(self.run_cli("check", str(path), "--verify-evidence"), 1)

    def test_changed_prompt_cannot_inherit_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._frozen(tmp)
            (Path(tmp) / "prompt.md").write_text("prompt v2 changed")
            self.assertEqual(self.run_cli("check", str(path), "--verify-evidence"), 1)

    def test_changed_checklist_after_freeze_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._frozen(tmp)
            data = json.loads(path.read_text())
            data["scene"]["instruction"]["change"] = "different instruction"
            path.write_text(json.dumps(data))
            result = canongate.gate(data)
            self.assertEqual(result["verdict"], "FAIL")

    def test_tampered_manifest_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._frozen(tmp)
            data = json.loads(path.read_text())
            data["freeze"]["checklist_sha256"] = "0" * 64
            result = canongate.gate(data)
            self.assertEqual(result["verdict"], "FAIL")
            self.assertTrue(any("manifest" in f for f in result["failures"]))

    def test_path_traversal_rejected(self):
        data = load_example()
        data["settled_elements"][0]["evidence_items"][0]["reference"] = "../secret.png"
        self.assertTrue(canongate.validate(data))
        data = load_example()
        data["artifacts"]["prompt"]["reference"] = "/etc/passwd"
        self.assertTrue(canongate.validate(data))

    def test_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            secret = Path(outside) / "secret.png"; secret.write_bytes(b"x")
            link = Path(tmp) / "frame-0000.png"
            try:
                link.symlink_to(secret)
            except OSError:
                self.skipTest("symlinks unavailable")
            import hashlib
            digest = hashlib.sha256(b"x").hexdigest()
            data = load_example()
            for block in data["settled_elements"]:
                block["evidence"] = "frame-0000.png"; block["evidence_sha256"] = digest
                for item in block.get("evidence_items") or []:
                    item["reference"] = "frame-0000.png"; item["sha256"] = digest
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "FAIL")
            self.assertTrue(any("escapes" in f for f in result["failures"]))

    def test_partial_state_no_false_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scene.json"
            path.write_text('{"canongate": "0.2", "settled_elem')  # interrupted write
            self.assertEqual(self.run_cli("check", str(path)), 2)
            path.write_text("")
            self.assertEqual(self.run_cli("check", str(path)), 2)

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            import shutil
            shutil.copytree(EXAMPLE.parent, tmp, dirs_exist_ok=True)
            ok = self._write(tmp, load_example(), "ok.json")
            self.assertEqual(self.run_cli("check", str(ok)), 0)
            bad = load_example(); bad["settled_elements"][0]["status"] = "fail"
            self.assertEqual(self.run_cli("check", str(self._write(tmp, bad, "bad.json"))), 1)
            inv = load_example(); inv["canongate"] = "9.9"
            self.assertEqual(self.run_cli("check", str(self._write(tmp, inv, "inv.json"))), 2)


class Audit021RegressionTests(unittest.TestCase):
    """GPT code audit 2026-12-25: default PASS must verify evidence."""

    def run_cli(self, *argv):
        return canongate.main(list(argv))

    def _example_copy(self, tmp):
        import shutil
        shutil.copytree(EXAMPLE.parent, tmp, dirs_exist_ok=True)
        return Path(tmp) / "lighthouse-keeper.json"

    def test_missing_evidence_file_no_pass_default_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._example_copy(tmp)
            self.assertEqual(self.run_cli("check", str(path)), 0)
            (Path(tmp) / "frames" / "frame-0000.png").unlink()
            # No --verify-evidence flag: default check must not PASS.
            self.assertEqual(self.run_cli("check", str(path)), 1)
            data = json.loads(path.read_text())
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "FAIL")
            self.assertTrue(any("missing" in f for f in result["failures"]))

    def test_record_alone_never_passes(self):
        data = load_example()
        result = canongate.gate(data)  # no disk verification possible
        self.assertEqual(result["verdict"], "WITHHOLD")

    def test_unsealed_evidence_no_pass_default_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._example_copy(tmp)
            data = json.loads(path.read_text())
            data["settled_elements"][0]["evidence_items"][0].pop("sha256")
            path.write_text(json.dumps(data))
            self.assertEqual(self.run_cli("check", str(path)), 1)
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "WITHHOLD")
            self.assertTrue(any("unsealed" in w for w in result["withholds"]))

    def test_blank_location_no_pass_and_mark_rejected(self):
        data = load_example()
        data["settled_elements"][0]["evidence_items"][0]["location"] = "  "
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        with tempfile.TemporaryDirectory() as tmp:
            path = self._example_copy(tmp)
            before = path.read_text()
            self.assertEqual(
                self.run_cli("mark", str(path), "--element", "coat-and-beard",
                             "--status", "pass",
                             "--evidence", "frames/frame-0000.png",
                             "--claim", "coat holds", "--location", " ",
                             "--sufficiency", "sufficient", "--seal"), 2)
            self.assertEqual(path.read_text(), before)

    def test_incomplete_freeze_records_missing_and_cannot_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._example_copy(tmp)
            (Path(tmp) / "frames" / "frame-0000.png").unlink()
            (Path(tmp) / "clips" / "lighthouse-keeper-take1.mp4").unlink()
            self.assertEqual(self.run_cli("freeze", str(path)), 0)
            data = json.loads(path.read_text())
            self.assertIn("frames/frame-0000.png",
                          data["freeze"]["missing_evidence"])
            self.assertIn("clip", data["freeze"]["missing_artifacts"])
            self.assertIsNone(
                data["freeze"]["evidence_sha256"]["frames/frame-0000.png"])
            self.assertEqual(self.run_cli("check", str(path)), 1)

    def test_freeze_require_pass_refuses_incomplete_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._example_copy(tmp)
            (Path(tmp) / "frames" / "frame-0000.png").unlink()
            before = path.read_text()
            self.assertEqual(
                self.run_cli("freeze", str(path), "--require-pass"), 1)
            self.assertEqual(path.read_text(), before)  # nothing frozen


class Audit022RegressionTests(unittest.TestCase):
    """GPT exact-commit audit: clip mandatory, sampling bound to evidence."""

    def run_cli(self, *argv):
        return canongate.main(list(argv))

    def test_artifacts_empty_cannot_pass(self):
        data = load_example()
        data["artifacts"] = {}
        data["required_artifacts"] = []
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("'clip'" in w and "required artifact" in w
                            for w in result["withholds"]))

    def test_clip_cannot_be_configured_away(self):
        data = load_example()
        del data["artifacts"]["clip"]
        data["required_artifacts"] = ["storyboard", "prompt"]
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("'clip'" in w for w in result["withholds"]))

    def test_clip_unsealed_or_missing_file_cannot_pass(self):
        data = load_example()
        data["artifacts"]["clip"].pop("sha256")
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        data = load_example()
        data["artifacts"]["clip"]["reference"] = "clips/no-such-take.mp4"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "FAIL")

    def test_configured_storyboard_prompt_reference_required(self):
        for name in ("storyboard", "prompt", "reference"):
            data = load_example()
            data["required_artifacts"] = ["clip", name]
            data["artifacts"].pop(name, None)
            result = canongate.gate(data, verify_base=EXAMPLE.parent)
            self.assertEqual(result["verdict"], "WITHHOLD", name)
            self.assertTrue(any(f"'{name}'" in w for w in result["withholds"]))
        # Per-artifact flag also configures requirement.
        data = load_example()
        data["required_artifacts"] = ["clip"]
        data["artifacts"]["reference"] = {"reference": "", "required": True}
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        # Optional empty artifacts do not block an otherwise valid PASS.
        data = load_example()
        data["required_artifacts"] = ["clip"]
        for art in data["artifacts"].values():
            art.pop("required", None)
        data["artifacts"]["reference"] = {"reference": "", "required": False}
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "PASS")

    def test_sampling_frame_without_evidence_reference_withholds(self):
        data = load_example()
        del data["inspection"]["sampling"]["frames_checked"][0]["evidence_id"]
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("references no evidence" in w
                            for w in result["withholds"]))

    def test_sampling_absurd_timestamp_cannot_pass(self):
        data = load_example()
        frame = data["inspection"]["sampling"]["frames_checked"][0]
        frame["time_s"] = 9999.0  # evidence location is t=0.0s
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("does not record a timestamp covering" in w
                            for w in result["withholds"]))

    def test_sampling_unknown_or_insufficient_evidence_withholds(self):
        data = load_example()
        data["inspection"]["sampling"]["frames_checked"][0]["evidence_id"] = "ev-nope"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        data = load_example()
        data["inspection"]["frame_zero"]["evidence_items"][0]["sufficiency"] = "insufficient"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")

    def test_sampling_evidence_reference_binding_passes(self):
        data = load_example()
        frame = data["inspection"]["sampling"]["frames_checked"][0]
        del frame["evidence_id"]
        frame["evidence_reference"] = "frames/frame-0000.png"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "PASS")

    def test_sampling_ambiguous_evidence_id_withholds(self):
        data = load_example()
        # Duplicate the frame-zero evidence id on another sufficient item.
        data["settled_elements"][0]["evidence_items"][0]["id"] = "ev-frame-zero"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("ambiguous" in w for w in result["withholds"]))

    def test_freeze_require_pass_refuses_missing_clip(self):
        with tempfile.TemporaryDirectory() as tmp:
            import shutil
            shutil.copytree(EXAMPLE.parent, tmp, dirs_exist_ok=True)
            path = Path(tmp) / "lighthouse-keeper.json"
            data = json.loads(path.read_text())
            data["artifacts"] = {}
            path.write_text(json.dumps(data))
            before = path.read_text()
            self.assertEqual(self.run_cli("freeze", str(path), "--require-pass"), 1)
            self.assertEqual(path.read_text(), before)

    def test_report_distinguishes_hash_integrity_from_authenticity(self):
        data = load_example()
        text = canongate.render_report(
            data, canongate.gate(data, verify_base=EXAMPLE.parent))
        self.assertIn("Hash integrity != reviewer authenticity", text)
        self.assertIn("[evidence: ev-frame-zero]", text)
        self.assertIn("`clip` required", text)
