from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from stat import S_IFREG
from energyforecast.release import build, verify, validate, collect


class ReleaseTests(TestCase):
    def test_repeatable_and_verified(self):
        root = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.zip", Path(tmp)/"b.zip"
            one, two = build(root, a), build(root, b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(one, two)
            self.assertEqual(verify(a), one)
            self.assertGreater(one["files"], 50)
            with ZipFile(a) as z:
                self.assertNotIn("artifacts/demo/runs.db", z.namelist())
                self.assertIn("energyforecast/web/index.html", z.namelist())

    def test_rejects_unsafe_member(self):
        with TemporaryDirectory() as tmp:
            archive = Path(tmp)/"bad.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("../escape", "unsafe")
            with self.assertRaises(ValueError):
                verify(archive)

    def test_rejects_modified_source(self):
        root = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"valid.zip", Path(tmp)/"tampered.zip"
            build(root, a)
            with ZipFile(a) as original, ZipFile(b, "w", compression=ZIP_DEFLATED) as other:
                for info in original.infolist():
                    data = original.read(info.filename)
                    if info.filename == "README.md":
                        data += b"\nchanged"
                    other.writestr(info, data)
            with self.assertRaisesRegex(ValueError, "manifest mismatch"):
                verify(b)

    def test_rejects_broken_documentation_link(self):
        files = collect(Path(__file__).resolve().parents[1])
        files["README.md"] += b"\n[missing](docs/does-not-exist.md)\n"
        with self.assertRaisesRegex(ValueError, "Broken source link"):
            validate(files)
