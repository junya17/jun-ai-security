"""Offline streaming SHA-256 inspection; never deserialize model files."""
import argparse
import hashlib
import hmac
import json
import os
import re
import stat
from pathlib import Path

def inspect_format(name, prefix, size):
    ext = Path(name).suffix.lower()
    if ext in {".pkl", ".pickle", ".pt", ".pth", ".bin", ".ckpt", ".joblib"} or (
        len(prefix) >= 2 and prefix[0] == 0x80 and prefix[1] <= 5
    ):
        return "WARNING", "Possible pickle or unsafe serialization; do not load untrusted files."
    if ext == ".gguf":
        return ("UNVERIFIED", "GGUF magic matches; structure and provenance unverified.") if prefix.startswith(b"GGUF") else ("WARNING", "GGUF magic mismatch.")
    if ext == ".safetensors":
        if len(prefix) < 9:
            return "WARNING", "Header too short."
        n = int.from_bytes(prefix[:8], "little")
        if not 2 <= n <= min(size - 8, 100_000_000) or prefix[8] != 123:
            return "WARNING", "Invalid header length or first byte."
        return "UNVERIFIED", "Plausible header prefix; full structure and provenance unverified."
    if prefix.startswith(b"PK"):
        return "WARNING", "ZIP-like container; embedded pickle content unverified."
    return "UNVERIFIED", "Unknown format; safety unverified."

def audit_file(path, expected=None):
    if expected is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
        raise ValueError("Expected SHA-256 must be exactly 64 hex characters.")
    # Nonblocking open avoids waiting on a FIFO; only regular files are read.
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("Only regular files are supported.")
        prefix = f.read(16)
        status, detail = inspect_format(path, prefix, before.st_size)
        digest = hashlib.sha256(prefix)
        count = len(prefix)
        while count < before.st_size:
            chunk = f.read(min(1024 * 1024, before.st_size - count))
            if not chunk:
                break
            digest.update(chunk)
            count += len(chunk)
        after = os.fstat(f.fileno())
        if count != before.st_size or (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("File changed during inspection. Retry with a stable file.")
    actual = digest.hexdigest()
    integrity = "UNVERIFIED" if expected is None else ("PASS" if hmac.compare_digest(actual, expected.lower()) else "DANGER")
    return {"size_bytes": count, "sha256": actual, "format": {"status": status, "detail": detail}, "integrity": integrity,
            "scope": "Hash comparison only; authenticity, signature and runtime safety are not verified."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", help="Local regular model file")
    parser.add_argument("--expected", help="Trusted reference SHA-256 (64 hex characters)")
    args = parser.parse_args()
    try:
        report = audit_file(args.path, args.expected)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Inspection failed: {exc}\n")
    print(json.dumps(report, indent=2))
    return 1 if report["integrity"] == "DANGER" or report["format"]["status"] == "WARNING" else 0

if __name__ == "__main__":
    raise SystemExit(main())
