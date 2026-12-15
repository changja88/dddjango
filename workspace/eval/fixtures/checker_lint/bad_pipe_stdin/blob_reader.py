from __future__ import annotations

import subprocess
from pathlib import Path


def blob_bytes_piped(root: Path, oids: list) -> bytes:
    proc = subprocess.Popen(["git", "-C", str(root), "cat-file", "--batch"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert proc.stdin is not None
    proc.stdin.write("".join(f"{oid}\n" for oid in oids).encode("ascii"))
    proc.stdin.close()
    return proc.stdout.read() if proc.stdout else b""
