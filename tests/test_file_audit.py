import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from jun_ai_security.file_audit import audit_file, inspect_format

class FileAuditTests(unittest.TestCase):
    def test_streaming_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.gguf"
            content=b"GGUF"+b"x"*2_100_000
            p.write_bytes(content)
            expected=hashlib.sha256(content).hexdigest()
            result=audit_file(p,expected.upper())
            self.assertEqual(result["sha256"],expected)
            self.assertEqual(result["integrity"],"PASS")
            self.assertEqual(result["format"]["status"],"UNVERIFIED")
            self.assertEqual(audit_file(p,"0"*64)["integrity"],"DANGER")
            self.assertEqual(audit_file(p)["integrity"],"UNVERIFIED")
            with self.assertRaises(ValueError):
                audit_file(p,"bad")
    def test_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"x"
            p.touch()
            self.assertEqual(audit_file(p)["sha256"],hashlib.sha256(b"").hexdigest())
    def test_format(self):
        self.assertEqual(inspect_format("x.pt",b"GGUF",4)[0],"WARNING")
        self.assertEqual(inspect_format("x.gguf",b"bad",3)[0],"WARNING")
        self.assertEqual(inspect_format("x.txt",b"\x80\x04",2)[0],"WARNING")
        self.assertEqual(inspect_format("x.safetensors",(2).to_bytes(8,"little")+b"{}",10)[0],"UNVERIFIED")
        self.assertEqual(inspect_format("x.safetensors",(50).to_bytes(8,"little")+b"{}",10)[0],"WARNING")
    def test_nonregular(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises((OSError,ValueError)):
                audit_file(tmp)
            if hasattr(os,"mkfifo"):
                p=Path(tmp)/"fifo"
                os.mkfifo(p)
                with self.assertRaises(ValueError):
                    audit_file(p)
            if hasattr(os,"O_NOFOLLOW"):
                p=Path(tmp)/"link"
                p.symlink_to(Path(tmp))
                with self.assertRaises(OSError):
                    audit_file(p)
