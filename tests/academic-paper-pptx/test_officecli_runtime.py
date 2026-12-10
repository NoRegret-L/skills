import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from officecli_runtime import probe_version,_version

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        _version.cache_clear()
        self.addCleanup(_version.cache_clear)
    def test_success_cached_for_same_binary_only(self):
        with tempfile.TemporaryDirectory() as td:
            cli=Path(td)/"officecli";cli.write_bytes(b"one")
            with patch("officecli_runtime.subprocess.run",return_value=subprocess.CompletedProcess([],0,"1.0.153\n","")) as run:
                self.assertEqual(probe_version(cli),"1.0.153")
                self.assertEqual(probe_version(cli),"1.0.153")
                self.assertEqual(run.call_count,1)
                self.assertEqual(run.call_args.kwargs["env"]["OFFICECLI_NO_AUTO_RESIDENT"],"1")
                self.assertEqual(run.call_args.kwargs["env"]["OFFICECLI_SKIP_UPDATE"],"1")
                cli.write_bytes(b"replacement")
                probe_version(cli)
                self.assertEqual(run.call_count,2)
    def test_failed_probe_is_not_cached_or_swallowed(self):
        with tempfile.TemporaryDirectory() as td:
            cli=Path(td)/"officecli";cli.write_bytes(b"one")
            error=subprocess.CalledProcessError(-6,[str(cli),"--version"])
            with patch("officecli_runtime.subprocess.run",side_effect=[error,subprocess.CompletedProcess([],0,"1.0.153","")]) as run:
                with self.assertRaises(subprocess.CalledProcessError):probe_version(cli)
                self.assertEqual(probe_version(cli),"1.0.153")
                self.assertEqual(run.call_count,2)

if __name__=="__main__":unittest.main()
