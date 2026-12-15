from __future__ import annotations

import subprocess
from pathlib import Path


def blob_bytes_fed(root: Path, oids: list, opts: dict) -> bytes:
    proc = subprocess.Popen(["git", "-C", str(root), "cat-file", "--batch"], **opts)
    out, _err = proc.communicate("".join(f"{oid}\n" for oid in oids).encode("ascii"))
    return out
