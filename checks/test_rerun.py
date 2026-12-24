"""Offline checks for the source staging helper."""
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
tool = runpy.run_path(str(HERE / "rerun.py"))
stage = tool["stage"]


class Staging(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "source files"
        self.pins = {n: ("https://example.invalid/" + n, sha256(n.encode()).hexdigest())
                     for n in ("one", "two")}
        patcher = patch.dict(stage.__globals__, urlopen=self.block_network)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def block_network(*args, **kwargs):
        raise AssertionError("Network access attempted")

    def test_offline_missing(self):
        with self.assertRaisesRegex(ValueError, "add --fetch"):
            stage(self.folder, self.pins, False)
        self.assertFalse(self.folder.exists())

    def test_cached(self):
        self.folder.mkdir()
        for name in self.pins:
            (self.folder / name).write_bytes(name.encode())
        stage(self.folder, self.pins, False)
        stage(self.folder, self.pins, True)

    def test_corrupt_cache_before_fetch(self):
        self.folder.mkdir()
        path = self.folder / "two"
        path.write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            stage(self.folder, self.pins, True)
        self.assertEqual(path.read_bytes(), b"bad")
        self.assertFalse((self.folder / "one").exists())

    def test_bad_download_before_write(self):
        def response(url, timeout):
            obj = BytesIO(b"one")
            obj.status = 200
            obj.geturl = lambda: url
            return obj

        with patch.dict(stage.__globals__, urlopen=response):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch for two"):
                stage(self.folder, self.pins, True)
        self.assertFalse(self.folder.exists())

    def test_partial_cache(self):
        self.folder.mkdir()
        (self.folder / "one").write_bytes(b"one")
        untouched = self.folder / "notes"
        untouched.write_bytes(b"keep me")
        calls = []

        def response(url, timeout):
            calls.append(url)
            obj = BytesIO(b"two")
            obj.status = 200
            obj.geturl = lambda: url
            return obj

        with patch.dict(stage.__globals__, urlopen=response):
            stage(self.folder, self.pins, True)
        self.assertEqual(calls, ["https://example.invalid/two"])
        self.assertEqual(untouched.read_bytes(), b"keep me")
        stage(self.folder, self.pins, False)

    def test_non_file(self):
        (self.folder / "two").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "regular file"):
            stage(self.folder, self.pins, True)

    def test_unexpected_response(self):
        for status, target in ((404, self.pins["one"][0]), (200, "https://example.invalid/moved")):
            def response(url, timeout):
                obj = BytesIO(b"one")
                obj.status = status
                obj.geturl = lambda: target
                return obj
            with patch.dict(stage.__globals__, urlopen=response):
                with self.assertRaisesRegex(ValueError, "Unexpected response"):
                    stage(self.folder, self.pins, True)
            self.assertFalse(self.folder.exists())

    def test_real_manifests(self):
        for study, count in (("gpt-oss", 5), ("deepinfer", 4)):
            pins = dict(tool["sources"](study))
            self.assertEqual(len(pins), count)
            readme = (tool["STUDIES"][study] / "README.md").read_text("utf-8")
            for name, (url, digest) in pins.items():
                self.assertIn(f"[{name}]({url})", readme)
                self.assertRegex(url, r"^https://raw[.]githubusercontent[.]com/[^/]+/[^/]+/[a-f0-9]{40}/")
                self.assertRegex(digest, r"^[a-f0-9]{64}$")


if __name__ == "__main__":
    unit_output = StringIO()
    report = unittest.TextTestRunner(stream=unit_output).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Staging))
    if not report.wasSuccessful():
        raise SystemExit(unit_output.getvalue())
    print(f"{report.testsRun} offline helper checks passed.")
