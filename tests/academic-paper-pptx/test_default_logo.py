import sys
from pathlib import Path
from hashlib import sha256
import tempfile
import unittest
from unittest.mock import patch
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
import prepare_default_logo as logo

class DefaultLogoTests(unittest.TestCase):
    def test_resolve_and_extract_exact_bytes(self):
        # Synthetic bytes exercise asset identity policy, not actual TYUT artwork.
        blob=b"fixture logo"
        with tempfile.TemporaryDirectory() as td, patch.object(logo,"TYUT_SHA256",sha256(blob).hexdigest()):
            d=Path(td);src=d/"original.pptx";asset=d/"installed.png";out=d/"deck/assets/tyut-logo.png"
            asset.write_bytes(blob)
            with zipfile.ZipFile(src,"w") as z:
                z.writestr("ppt/media/image1.png",b"other")
                z.writestr("ppt/media/image2.png",blob)
            with patch.object(logo,"BUNDLED",asset):
                self.assertEqual(logo.resolve(),blob)
            logo.prepare(out,src)
            self.assertEqual(out.read_bytes(),blob)
            logo.prepare(out,asset)
            out.write_bytes(b"unrelated")
            with self.assertRaises(FileExistsError):logo.prepare(out,src)
            asset.write_bytes(b"wrong")
            with self.assertRaises(ValueError):logo.resolve(asset)
            with self.assertRaises(FileNotFoundError):logo.resolve(d/"missing.png")

if __name__=="__main__":unittest.main()
