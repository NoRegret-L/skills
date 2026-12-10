"""Shared OfficeCLI direct-mode environment and process-local version probe.

Only successful probes are cached, keyed by the resolved executable's file
identity. Each actual mutation still runs and undergoes its existing guard.
"""
import os
from pathlib import Path
from functools import lru_cache
import subprocess

def direct_env():
    return {**os.environ,"OFFICECLI_NO_AUTO_RESIDENT":"1","OFFICECLI_SKIP_UPDATE":"1"}

@lru_cache(maxsize=None)
def _version(path,identity):
    result=subprocess.run([path,"--version"],check=True,capture_output=True,text=True,timeout=30,env=direct_env())
    value=result.stdout.strip()
    if not value:
        raise RuntimeError("OfficeCLI returned no version")
    return value

def probe_version(cli):
    path=Path(cli).resolve(strict=True)
    st=path.stat()
    return _version(str(path),(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns))
