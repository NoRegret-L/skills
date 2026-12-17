import json
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"))
from deck_state import capture, freeze, save_new
import export_deck
from export_deck import export

STATIC_HTML = '<section class="slide" data-slide-id="s1">Evidence</section>'


def fake_snapshot(slide_html=STATIC_HTML, blocked=None):
    """Factory for a patchable export_deck.build_snapshot returning a fake snapshot."""
    def _build(source, entry, out_dir, browser_factory=None):
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / entry).write_text(slide_html, encoding="utf-8")
        return {"snapshot_dir": str(out), "entry": entry, "html": slide_html,
                "metrics": {"slide_count": slide_html.count('class="slide"')},
                "network_log": {"allowed": [], "blocked": blocked or [], "source": str(source)}}
    return _build


def audit_from(workspace):
    return json.loads((Path(workspace) / "export_audit.json").read_text(encoding="utf-8"))


class ExportGateTests(unittest.TestCase):
    def make_tree(self, root, html='<section class="slide" data-slide-id="s1">Evidence</section>'):
        source = root / "source"
        source.mkdir()
        (source / "deck.html").write_text(html, encoding="utf-8")
        converter = root / "converter"
        converter.mkdir()
        (converter / "package.json").write_text(
            json.dumps({"name": "dom-to-pptx", "version": "2.1.3"}), encoding="utf-8")
        (converter / "bin").mkdir()
        (converter / "bin" / "cli-exporter.js").write_text("", encoding="utf-8")
        receipt = root / "receipt.json"
        save_new(receipt, freeze(source, capture(source), "fixture approval"))
        return source, converter, receipt

    def test_unapproved_or_changed_source_blocks_converter(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root)
            (source / "deck.html").write_text(
                (source / "deck.html").read_text() + "Changed", encoding="utf-8")
            with patch("export_deck.build_snapshot", side_effect=fake_snapshot()), \
                 patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "approved revision"):
                    export(source, receipt, converter, root / "out")
                run.assert_not_called()

    def test_wrong_converter_version_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root)
            (converter / "package.json").write_text(
                json.dumps({"name": "dom-to-pptx", "version": "9.9.9"}), encoding="utf-8")
            with patch("export_deck.build_snapshot", side_effect=fake_snapshot()), \
                 patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "not pinned"):
                    export(source, receipt, converter, root / "out")
                run.assert_not_called()

    def test_external_resource_is_rejected_before_conversion(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(
                root, '<section class="slide" data-slide-id="s1"><img src="https://cdn.example/x.png"></section>')
            with patch("export_deck.build_snapshot", side_effect=fake_snapshot()), \
                 patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "External network resources rejected"):
                    export(source, receipt, converter, root / "out")
                run.assert_not_called()

    def test_preview_scripts_allowed_in_source_and_removed_in_snapshot(self):
        html = ('<script src="js/preview.js"></script><script>window.MathJax={}</script>'
                '<section class="slide" data-slide-id="s1">Evidence</section>')
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root, html)
            with patch("export_deck.build_snapshot", side_effect=fake_snapshot()) as snap, \
                 patch("export_deck.subprocess.run", side_effect=self._run_ok()):
                result = export(source, receipt, converter, root / "out")
            # Snapshot was built from the approved source; converter never saw scripts.
            snap.assert_called_once()
            self.assertEqual(snap.call_args.args[0], source)
            audit = audit_from(root / "out")
            self.assertEqual(audit["static_snapshot"]["script_count"], 0)
            self.assertEqual(audit["snapshot_slide_count"], 1)
            self.assertEqual(audit["static_snapshot"]["blocked_external_count"], 0)
            self.assertTrue(audit["source_unchanged"])
            self.assertEqual(result["status"], "PPTX_CANDIDATE_REQUIRES_QA")

    def test_blocked_external_request_from_snapshot_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root)
            blocked = [{"url": "https://cdn.example/x.js", "type": "script"}]
            with patch("export_deck.build_snapshot",
                       side_effect=fake_snapshot(blocked=blocked)), \
                 patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "Blocked external requests"):
                    export(source, receipt, converter, root / "out")
                run.assert_not_called()

    def test_snapshot_slide_count_change_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root)
            changed = STATIC_HTML.replace("</section>", "</section><section class=\"slide\">x</section>")
            with patch("export_deck.build_snapshot",
                       side_effect=fake_snapshot(slide_html=changed)), \
                 patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "slide count differs"):
                    export(source, receipt, converter, root / "out")
                run.assert_not_called()

    def test_source_changed_during_export_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root)

            def mutate(cmd, **kwargs):
                (source / "deck.html").write_text(
                    (source / "deck.html").read_text() + "Mutated", encoding="utf-8")
                Path(cmd[cmd.index("--output") + 1]).write_bytes(b"pptx")

            with patch("export_deck.build_snapshot", side_effect=fake_snapshot()), \
                 patch("export_deck.subprocess.run", side_effect=mutate):
                with self.assertRaisesRegex(ValueError, "Source changed during export"):
                    export(source, receipt, converter, root / "out")

    def test_loopback_candidate_written_and_working_copy_intact(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root)
            before = {p.relative_to(source).as_posix(): p.read_bytes() for p in source.rglob("*") if p.is_file()}

            with patch("export_deck.build_snapshot", side_effect=fake_snapshot()), \
                 patch("export_deck.subprocess.run", side_effect=self._run_ok()):
                result = export(source, receipt, converter, root / "out")
            self.assertEqual(result["converter_version"], "2.1.3")
            self.assertTrue(Path(result["export_audit"]).is_file())
            after = {p.relative_to(source).as_posix(): p.read_bytes() for p in source.rglob("*") if p.is_file()}
            self.assertEqual(after, before)

    @staticmethod
    def _run_ok():
        def run(cmd, **kwargs):
            url = cmd[2]
            assert url.startswith("http://127.0.0.1:"), url
            for flag in ("--selector", "--width", "--height", "--browser-width", "--browser-height"):
                assert flag in cmd, flag
            assert kwargs["cwd"].endswith("static"), kwargs["cwd"]
            Path(cmd[cmd.index("--output") + 1]).write_bytes(b"pptx")
        return run


if __name__ == "__main__":
    unittest.main()
