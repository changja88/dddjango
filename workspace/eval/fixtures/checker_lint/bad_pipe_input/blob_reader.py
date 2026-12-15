from __future__ import annotations

import subprocess
from pathlib import Path


def blob_bytes(root: Path, oids: list) -> bytes:
    return subprocess.run(["git", "-C", str(root), "cat-file", "--batch"],
                          input="".join(f"{oid}\n" for oid in oids).encode("ascii"), capture_output=True).stdout
