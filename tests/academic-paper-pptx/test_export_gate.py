import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from deck_state import capture, freeze, save_new
from export_deck import export, PIN

class ExportGateTests(unittest.TestCase):
    def test_unapproved_or_changed_source_blocks_converter(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); source = root/"source"; source.mkdir()
            converter = root/"converter"; converter.mkdir()
            entry = source/"deck.html"
            entry.write_text('<section class="slide" data-slide-id="s1">Evidence</section>')
            receipt = root/"receipt.json"; save_new(receipt, freeze(source, capture(source), "fixture approval"))
            entry.write_text(entry.read_text()+"Changed")
            with patch("export_deck.subprocess.check_output") as git, patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "approved revision"):
                    export(source, receipt, converter, root/"out")
                git.assert_not_called(); run.assert_not_called()
    def test_pinned_adapter_rejects_modified_audited_html(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); source = root/"source"; source.mkdir()
            converter = root/"converter"; converter.mkdir()
            entry = source/"deck.html"
            entry.write_text('<section class="slide" data-slide-id="s1">Evidence</section>')
            receipt = root/"receipt.json"; save_new(receipt, freeze(source, capture(source), "fixture approval"))
            def fake_run(cmd, **kwargs):
                work = Path(cmd[2])
                work.with_name("deck.audited.html").write_text(work.read_text()+"Changed")
                Path(cmd[4]).write_bytes(b"fixture")
            with patch("export_deck.subprocess.check_output", side_effect=[PIN+"\n",""]), patch("export_deck.subprocess.run", side_effect=fake_run):
                with self.assertRaisesRegex(ValueError, "audited HTML differs"):
                    export(source, receipt, converter, root/"out")
            self.assertEqual(entry.read_text(), '<section class="slide" data-slide-id="s1">Evidence</section>')

if __name__ == "__main__":
    unittest.main()
