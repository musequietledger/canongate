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

# Genuine 1s tiny.webm generated with ffmpeg (test fixture).
TINY_WEBM_B64 = (
    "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"
)

# Genuine 1s tiny.mkv generated with ffmpeg (test fixture).
TINY_MKV_B64 = (
    "GkXfo6NChoEBQveBAULygQRC84EIQoKIbWF0cm9za2FCh4EEQoWBAhhTgGcBAAAAAAAOHxFNm3TA"
    "v4QBSxq0TbuLU6uEFUmpZlOsgaFNu4tTq4QWVK5rU6yB8U27jFOrhBJUw2dTrIIBjk27jFOrhBxT"
    "u2tTrIIOA+wBAAAAAAAAUwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFUmpZsu/hBu8aMkq17GD"
    "D0JATYCNTGF2ZjYzLjE2LjEwMFdBjUxhdmY2My4xNi4xMDBzpJCPpLX+c6S6zqZnp14momTXRImI"
    "QI9AAAAAAAAWVK5rQJe/hG/SsC2uAQAAAAAAAIjXgQFzxYi39p6ONVOn6pyBACK1nIN1bmSIgQCG"
    "j1ZfTVBFRzQvSVNPL0FWQ4OBASPjg4QdzWUA4JCwgUC6gUCagQJVsIRVuYEBVe6BAOwBAAAAAAAA"
    "AgAAY6KtAWQACv/hABhnZAAKrNlEJsBEAAADAAQAAAMAEDxIllgBAAZo6+PLIsD9+PgAElTDZ0CD"
    "v4R56TlTc3OgY8CAZ8iaRaOHRU5DT0RFUkSHjUxhdmY2My4xNi4xMDBzc9djwItjxYi39p6ONVOn"
    "6mfIokWjh0VOQ09ERVJEh5VMYXZjNjMuMjQuMTAwIGxpYngyNjRnyKFFo4hEVVJBVElPTkSHkzAw"
    "OjAwOjAxLjAwMDAwMDAwMAAfQ7Z1S+a/hMJCqVPngQCjSHaBAACAAAACrQYF//+p3EXpvebZSLeW"
    "LNgg2SPu73gyNjQgLSBjb3JlIDE2NCByMzEwOCAzMWUxOWY5IC0gSC4yNjQvTVBFRy00IEFWQyBj"
    "b2RlYyAtIENvcHlsZWZ0IDIwMDMtMjAyMyAtIGh0dHA6Ly93d3cudmlkZW9sYW4ub3JnL3gyNjQu"
    "aHRtbCAtIG9wdGlvbnM6IGNhYmFjPTEgcmVmPTMgZGVibG9jaz0xOjA6MCBhbmFseXNlPTB4Mzow"
    "eDExMyBtZT1oZXggc3VibWU9NyBwc3k9MSBwc3lfcmQ9MS4wMDowLjAwIG1peGVkX3JlZj0xIG1l"
    "X3JhbmdlPTE2IGNocm9tYV9tZT0xIHRyZWxsaXM9MSA4eDhkY3Q9MSBjcW09MCBkZWFkem9uZT0y"
    "MSwxMSBmYXN0X3Bza2lwPTEgY2hyb21hX3FwX29mZnNldD0tMiB0aHJlYWRzPTIgbG9va2FoZWFk"
    "X3RocmVhZHM9MSBzbGljZWRfdGhyZWFkcz0wIG5yPTAgZGVjaW1hdGU9MSBpbnRlcmxhY2VkPTAg"
    "Ymx1cmF5X2NvbXBhdD0wIGNvbnN0cmFpbmVkX2ludHJhPTAgYmZyYW1lcz0zIGJfcHlyYW1pZD0y"
    "IGJfYWRhcHQ9MSBiX2JpYXM9MCBkaXJlY3Q9MSB3ZWlnaHRiPTEgb3Blbl9nb3A9MCB3ZWlnaHRw"
    "PTIga2V5aW50PTI1MCBrZXlpbnRfbWluPTIgc2NlbmVjdXQ9NDAgaW50cmFfcmVmcmVzaD0wIHJj"
    "X2xvb2thaGVhZD00MCByYz1jcmYgbWJ0cmVlPTEgY3JmPTIzLjAgcWNvbXA9MC42MCBxcG1pbj0w"
    "IHFwbWF4PTY5IHFwc3RlcD00IGlwX3JhdGlvPTEuNDAgYXE9MToxLjAwAIAAAAW9ZYiEA//Rt219"
    "2nbTbjfcnwgnqeQfhP/GZpttJYYYeHIT18KUT0JtrtNCVouvnCLZ7Yd3jthN1ptBZChfoK8sSGJc"
    "/51GAEmTsS5uX1ELCfXO9VyoKnGKfc8SMfsfq8/3VEagumA6deiIu132+uDeUKqSluPYQOY+5ZLN"
    "m3oq41QTDidZDTzs0hNmOQER82L+/4H+LHV2M9rra2Ht8yZysGSXqSgoW2bP97wXgbLUdRdYAU2S"
    "nu4dVeBfAHHHybHEcHcDMV3rb74M2WqWgpEoF8wWsIcydojyxwk4P8xosvJehsl+EoCqFKXOme2f"
    "RiWBVB4X+k/cmScdjtcyE1k44kA+pGzbwW2dy8L/al3eyHI06qYN40eAVku08/auS1V1Zm/pTfbZ"
    "T6O/6bhfqQIInyVY1wUvyc1EfrVjuEkTyzMin7qP+biK4K4fK6YiprTMgO0CsqWWB28x7LmiCE3O"
    "5XeGCUIHGnMvGt1DK9uYD5l20UhaqxUrt4v0uz5f7xaVD0ghaKln7Ng/4FPTmBIS3TAOXjUmKeWn"
    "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"
    "/rK7j7OBALeK94EB8YICF/CBCQ=="
)

# Genuine 1s tiny.avi generated with ffmpeg (test fixture).
TINY_AVI_B64 = (
    "UklGRvwWAABBVkkgTElTVDgSAABoZHJsYXZpaDgAAABAQg8AqGEAAAAAAAAQCQAAAQAAAAAAAAAB"
    "AAAAAAAQABAAAAAQAAAAAAAAAAAAAAAAAAAAAAAAAExJU1TgEAAAc3RybHN0cmg4AAAAdmlkc0ZN"
    "UDQAAAAAAAAAAAAAAAABAAAAAQAAAAAAAAABAAAAaQAAAP////8AAAAAAAAAABAAEABzdHJmKAAA"
    "ACgAAAAQAAAAEAAAAAEAGABGTVA0AAMAAAAAAAAAAAAAAAAAAAAAAABKVU5LGBAAAAQAAAAAAAAA"
    "MDBkYwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAB2cHJwRAAAAAAAAAAAAAAAAQAAABAAAAAQAAAAAQABABAAAAAQAAAAAQAAABAAAAAQ"
    "AAAAEAAAABAAAAAAAAAAAAAAAAAAAAAAAAAASlVOSwQBAABvZG1sZG1saPgAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAExJU1QaAAAASU5GT0lTRlQOAAAATGF2ZjYzLjE2LjEwMABKVU5L+AMAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAATElTVHYAAABtb3ZpMDBk"
    "Y2kAAAAAAAGwAQAAAbWJEwAAAQAAAAEgAMSNiAANAIQCFGMAAAGyTGF2YzYzLjI0LjEwMAAAAbMA"
    "EAcAAAG2Fj7ZNbh36WWC5CjNcI1NApQ1XNH7EVSgRKSVRzoxE3GsWByAB4JwzKiAkDqDiF8AaWR4"
    "MRAAAAAwMGRjEAAAAAQAAABpAAAA"
)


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
        # Genuine example tree (real clip + frame stills), already sealed.
        import shutil
        shutil.copytree(EXAMPLE.parent, tmp, dirs_exist_ok=True)
        return load_example()

    def test_verify_evidence_passes_when_hashes_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = self._sealed_checklist(tmp)
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "PASS")

    def test_swapped_evidence_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = self._sealed_checklist(tmp)
            (Path(tmp) / "frames" / "frame-0000.png").write_bytes(b"different take")
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "FAIL")
            self.assertTrue(
                any("hash mismatch" in f for f in result["failures"])
            )

    def test_missing_evidence_file_fails_in_verify_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = self._sealed_checklist(tmp)
            (Path(tmp) / "frames" / "frame-0000.png").unlink()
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
        import shutil
        shutil.copytree(EXAMPLE.parent, tmp, dirs_exist_ok=True)
        data = load_example()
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
            (Path(tmp) / "frames" / "frame-0000.png").write_bytes(b"swapped take")
            self.assertEqual(self.run_cli("check", str(path), "--verify-evidence"), 1)

    def test_changed_prompt_cannot_inherit_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._frozen(tmp)
            (Path(tmp) / "notes" / "prompt-v1.md").write_text("prompt v2 changed")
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
        self.assertTrue(any("does not identify the sampled frame" in w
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
        self.assertIn("[evidence: ev-frame-zero frame_id: f-0000]", text)
        self.assertIn("`clip` required", text)


class Audit023RegressionTests(unittest.TestCase):
    """GPT audit: genuine video clip, frame-specific sampling evidence."""

    def run_cli(self, *argv):
        return canongate.main(list(argv))

    def _example_copy(self, tmp):
        import shutil
        shutil.copytree(EXAMPLE.parent, tmp, dirs_exist_ok=True)
        return Path(tmp) / "lighthouse-keeper.json"

    def _reseal_clip(self, tmp, data, ref):
        import hashlib
        data["artifacts"]["clip"] = {
            "reference": ref,
            "sha256": hashlib.sha256((Path(tmp) / ref).read_bytes()).hexdigest(),
            "required": True}

    def test_png_text_empty_as_clip_fail(self):
        import hashlib
        for name, payload in (
                ("clips/fake.mp4", (EXAMPLE.parent / "frames/frame-0000.png").read_bytes()),
                ("clips/fake.mp4", b"not a video at all, just text padding...."),
                ("clips/fake.mp4", b"")):
            with tempfile.TemporaryDirectory() as tmp:
                path = self._example_copy(tmp)
                (Path(tmp) / name).write_bytes(payload)
                data = json.loads(path.read_text())
                self._reseal_clip(tmp, data, name)
                result = canongate.gate(data, verify_base=Path(tmp))
                self.assertEqual(result["verdict"], "FAIL", payload[:20])
                self.assertTrue(any("clip" in f for f in result["failures"]))

    def test_video_bytes_with_image_extension_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._example_copy(tmp)
            clip = (Path(tmp) / "clips/lighthouse-keeper-take1.mp4").read_bytes()
            (Path(tmp) / "clips/take.png").write_bytes(clip)
            data = json.loads(path.read_text())
            self._reseal_clip(tmp, data, "clips/take.png")
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "FAIL")

    def test_truncated_mp4_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._example_copy(tmp)
            clip = (Path(tmp) / "clips/lighthouse-keeper-take1.mp4").read_bytes()
            (Path(tmp) / "clips/trunc.mp4").write_bytes(clip[:64])
            data = json.loads(path.read_text())
            self._reseal_clip(tmp, data, "clips/trunc.mp4")
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "FAIL")
            self.assertTrue(any("clip" in f for f in result["failures"]))

    def test_genuine_containers_probe(self):
        import base64
        fixtures = {
            "tiny.webm": ("webm", TINY_WEBM_B64),
            "tiny.mkv": ("matroska", TINY_MKV_B64),
            "tiny.avi": ("avi", TINY_AVI_B64),
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, (container, b64) in fixtures.items():
                target = Path(tmp) / name
                target.write_bytes(base64.b64decode(b64))
                got, duration, problem = canongate.probe_video(target)
                self.assertIsNone(problem, name)
                self.assertEqual(got, container, name)
                self.assertIsNotNone(duration, name)
                self.assertGreater(duration, 0, name)
            got, duration, problem = canongate.probe_video(
                EXAMPLE.parent / "clips/lighthouse-keeper-take1.mp4")
            self.assertEqual((got, problem), ("iso", None))
            self.assertAlmostEqual(duration, 10.0, places=2)

    def test_sample_beyond_clip_duration_withholds(self):
        data = load_example()
        frame = data["inspection"]["sampling"]["frames_checked"][-1]
        frame["time_s"] = 999.0
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("beyond clip duration" in w
                            for w in result["withholds"]))

    def test_note_type_sampling_evidence_withholds(self):
        data = load_example()
        data["inspection"]["frame_zero"]["evidence_items"][0]["type"] = "note"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("not visual" in w for w in result["withholds"]))

    def test_same_evidence_item_multiple_frames_withholds(self):
        data = load_example()
        frames = data["inspection"]["sampling"]["frames_checked"]
        frames[1]["evidence_id"] = frames[0]["evidence_id"]
        frames[1]["frame_id"] = frames[0]["frame_id"]
        frames[1]["time_s"] = 0.0
        frames[1]["label"] = "frame zero"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("distinct visual evidence" in w
                            for w in result["withholds"]))

    def test_distinct_items_same_still_multiple_frames_withholds(self):
        data = load_example()
        # Point pre-door evidence at the frame-zero still (resealed in
        # record) with its own claim/location: one still, two frames.
        import hashlib
        digest = hashlib.sha256(
            (EXAMPLE.parent / "frames/frame-0000.png").read_bytes()).hexdigest()
        item = data["inspection"]["beats"][0]["evidence_items"][0]
        item["reference"] = "frames/frame-0000.png"
        item["sha256"] = digest
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("distinct visual evidence" in w
                            for w in result["withholds"]))

    def test_contact_sheet_regions_may_share(self):
        data = load_example()
        import hashlib
        digest = hashlib.sha256(
            (EXAMPLE.parent / "contact-sheet.png").read_bytes()).hexdigest()
        # Two samples share one contact-sheet item, distinct frame_id+region.
        shared = {"id": "ev-sheet", "reference": "contact-sheet.png",
                  "type": "contact-sheet",
                  "claim": "Contact sheet panels for sampled frames",
                  "location": "t=1.0s", "frame_id": "f-0100",
                  "sufficiency": "sufficient",
                  "sha256": digest}
        data["inspection"]["beats"][0]["evidence_items"][0] = dict(shared)
        frames = data["inspection"]["sampling"]["frames_checked"]
        # Rebind pre-door (1.0s) and post-door (2.0s) to the sheet via
        # distinct items is not sharing; instead bind both samples to
        # ev-sheet with regions. Location must identify each frame, so
        # use two sheet items at exact times sharing the file: allowed
        # only with distinct frame_id and region per sample.
        sheet2 = dict(shared, id="ev-sheet-2", location="t=2.0s", frame_id="f-0200")
        data["inspection"]["beats"][0]["evidence_items"][2] = sheet2
        frames[1].update({"evidence_id": "ev-sheet", "region": "panel-2"})
        frames[3].update({"evidence_id": "ev-sheet-2", "region": "panel-3"})
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "PASS", result["withholds"])

    def test_contact_sheet_sharing_without_region_withholds(self):
        data = load_example()
        import hashlib
        digest = hashlib.sha256(
            (EXAMPLE.parent / "contact-sheet.png").read_bytes()).hexdigest()
        for idx, t in ((0, 1.0), (2, 2.0)):
            item = data["inspection"]["beats"][0]["evidence_items"][idx]
            item.update({"reference": "contact-sheet.png",
                         "type": "contact-sheet", "sha256": digest,
                         "location": f"t={t}s"})
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("distinct visual evidence" in w
                            for w in result["withholds"]))

    def test_unrelated_claim_same_timestamp_withholds(self):
        data = load_example()
        item = data["inspection"]["beats"][0]["evidence_items"][1]
        item["claim"] = "Keeper wears a yellow coat and grey beard"
        del item["frame_id"]
        frame = data["inspection"]["sampling"]["frames_checked"][2]
        del frame["frame_id"]
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("claim does not match" in w
                            for w in result["withholds"]))

    def test_explicit_frame_id_binding_satisfies_claim_match(self):
        data = load_example()
        item = data["inspection"]["beats"][0]["evidence_items"][1]
        item["claim"] = "Keeper wears a yellow coat and grey beard"
        # frame_id f-0150 matches on both sides: explicit binding.
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "PASS", result["withholds"])

    def test_frame_id_mismatch_withholds(self):
        data = load_example()
        data["inspection"]["sampling"]["frames_checked"][2]["frame_id"] = "f-9999"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("frame_id" in w for w in result["withholds"]))

    def test_broad_range_location_not_frame_specific(self):
        data = load_example()
        item = data["inspection"]["beats"][0]["evidence_items"][1]
        item["location"] = "t=1.5s ±0.5s"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("does not identify the sampled frame" in w
                            for w in result["withholds"]))

    def test_text_renamed_as_frame_evidence_withholds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._example_copy(tmp)
            import hashlib
            payload = b"frame bytes, honestly"
            (Path(tmp) / "frames/frame-0000.png").write_bytes(payload)
            data = json.loads(path.read_text())
            digest = hashlib.sha256(payload).hexdigest()
            for _where, block in canongate._all_blocks(data):
                if (block.get("evidence") or "").strip() == "frames/frame-0000.png":
                    block["evidence_sha256"] = digest
                for item in block.get("evidence_items") or []:
                    if item["reference"] == "frames/frame-0000.png":
                        item["sha256"] = digest
            result = canongate.gate(data, verify_base=Path(tmp))
            self.assertEqual(result["verdict"], "WITHHOLD")
            self.assertTrue(any("not a genuine still image" in w
                                for w in result["withholds"]))

    def test_report_pass_language_no_overclaim(self):
        data = load_example()
        text = canongate.render_report(
            data, canongate.gate(data, verify_base=EXAMPLE.parent))
        self.assertIn("does not decode the clip", text)
        self.assertIn("container: iso", text)
        self.assertIn("frames not decoded", text)


class Audit024RegressionTests(unittest.TestCase):
    """v0.2.4: fake headers, mandatory sampling, freeze fields, P1."""

    def _box(self, typ, payload):
        import struct
        return struct.pack(">I4s", 8 + len(payload), typ) + payload

    def test_fake_mp4_header_without_mdat_fails(self):
        import struct
        mvhd = self._box(b"mvhd", b"\x00\x00\x00\x00" + b"\x00" * 8
                         + struct.pack(">II", 1000, 10000) + b"\x00" * 80)
        hdlr = self._box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12)
        fake = (self._box(b"ftyp", b"isom\x00\x00\x02\x00isomiso2")
                + self._box(b"moov", mvhd + self._box(
                    b"trak", self._box(b"mdia", hdlr))))
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "fake.mp4"
            target.write_bytes(fake)
            _c, _d, problem = canongate.probe_video(target)
            self.assertIsNotNone(problem)
            self.assertIn("mdat", problem)

    def test_mp4_sample_offset_outside_mdat_fails(self):
        data = (EXAMPLE.parent / "clips/lighthouse-keeper-take1.mp4").read_bytes()
        # Corrupt the single stco entry to point at the ftyp box.
        idx = data.index(b"stco")
        import struct
        patched = bytearray(data)
        patched[idx + 8:idx + 12] = struct.pack(">I", 1)      # entry count
        patched[idx + 12:idx + 16] = struct.pack(">I", 0)     # offset 0
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "patched.mp4"
            target.write_bytes(bytes(patched))
            _c, _d, problem = canongate.probe_video(target)
            self.assertIsNotNone(problem)
            self.assertIn("mdat", problem)

    def test_missing_frame_zero_sample_withholds(self):
        data = load_example()
        frames = data["inspection"]["sampling"]["frames_checked"]
        data["inspection"]["sampling"]["frames_checked"] = [
            f for f in frames if f["time_s"] != 0.0]
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("frame zero" in w and "mandatory" in w
                            for w in result["withholds"]))

    def test_missing_half_second_around_beat_withholds(self):
        data = load_example()
        frames = data["inspection"]["sampling"]["frames_checked"]
        data["inspection"]["sampling"]["frames_checked"] = [
            f for f in frames if f["time_s"] != 4.0]  # beat 4.5 needs 4.0
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("half-second" in w for w in result["withholds"]))

    def test_freeze_field_tamper_with_recomputed_digest_fails(self):
        data = load_example()
        data["freeze"] = canongate.freeze_manifest(data, base=EXAMPLE.parent)
        self.assertEqual(canongate.gate(
            data, verify_base=EXAMPLE.parent)["verdict"], "PASS")
        data["freeze"]["scene_id"] = "someone-elses-scene"
        body = {k: v for k, v in data["freeze"].items()
                if k != "manifest_sha256"}
        data["freeze"]["manifest_sha256"] = canongate._sha_bytes(
            canongate._canonical(body))
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "FAIL")
        self.assertTrue(any("freeze field" in f for f in result["failures"]))

    def test_freeze_unknown_field_invalid(self):
        data = load_example()
        data["freeze"] = canongate.freeze_manifest(data, base=EXAMPLE.parent)
        data["freeze"]["approved_by"] = "trust-me"
        self.assertTrue(any("freeze" in e for e in canongate.validate(data)))

    def test_requirements_p1_withholds(self):
        for mutate in (
                lambda d: d.update(requirements=[]),
                lambda d: d["requirements"][0].update(source=""),
                lambda d: d["settled_elements"][0].update(requirement_ids=[]),
                lambda d: d["settled_elements"][0].update(storyboard_ref=""),
                lambda d: d["settled_elements"][0].update(prompt_ref="")):
            data = load_example()
            mutate(data)
            result = canongate.gate(data, verify_base=EXAMPLE.parent)
            self.assertEqual(result["verdict"], "WITHHOLD", result)

    def test_storyboard_prompt_artifacts_always_required(self):
        data = load_example()
        data["required_artifacts"] = ["clip"]
        for name in ("storyboard", "prompt"):
            data["artifacts"][name]["required"] = False
            data["artifacts"][name]["reference"] = ""
            data["artifacts"][name].pop("sha256", None)
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("storyboard" in w for w in result["withholds"]))

    def test_semantic_unrelated_element_claim_withholds(self):
        data = load_example()
        data["settled_elements"][0]["evidence_items"][0]["claim"] = \
            "Banana bread recipe with walnuts"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("semantically unrelated" in w
                            for w in result["withholds"]))

    def test_type_mismatches_withhold(self):
        # Element pass on a note; storyboard artifact is text;
        # consistency claim omits prompt.
        data = load_example()
        data["settled_elements"][0]["evidence_items"][0]["type"] = "note"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        data = load_example()
        import hashlib
        ref = "notes/prompt-v1.md"
        data["artifacts"]["storyboard"] = {
            "reference": ref, "required": True,
            "sha256": hashlib.sha256((EXAMPLE.parent / ref).read_bytes()).hexdigest()}
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("storyboard" in w and "image" in w
                            for w in result["withholds"]))
        data = load_example()
        data["consistency"]["model_storyboard_prompt"]["evidence_items"][0]["claim"] = \
            "Model and storyboard agree"
        result = canongate.gate(data, verify_base=EXAMPLE.parent)
        self.assertEqual(result["verdict"], "WITHHOLD")
        self.assertTrue(any("consistency" in w for w in result["withholds"]))
