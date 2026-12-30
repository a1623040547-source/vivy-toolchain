import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import providers as p


class ProviderTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.pins = {}
        for name in p.COMPONENTS:
            data = name.encode()
            (self.folder / (name + ".apk")).write_bytes(data)
            self.pins[name] = hashlib.sha256(data).hexdigest()
        self.manifest = self.folder / "components.properties"
        self.manifest.write_text(p.properties(dict.fromkeys(p.COMPONENTS, 1), self.pins, {}))

    def test_mixed_versions(self):
        for new, old in (("builder", "runtime"), ("runtime", "builder")):
            versions = {new: 2, old: 1}
            current = {new: "new", old: "same"}
            required = (f"{new}=2,1\napp.vivy.components.{new}.v2=new\n"
                        f"app.vivy.components.{new}.v1={self.pins[new]}\n"
                        f"{old}=1\napp.vivy.components.{old}.v1=same\n")
            self.assertEqual(p.properties(versions, current, self.pins), required)
            self.assertNotIn("2,1", p.properties(versions, current, {}))

    @patch("providers.identity", return_value=("1", [p.PUBLIC_SIGNER]))
    def test_previous_digest_and_duplicate(self, identity):
        self.assertEqual(p.previous_pair(self.folder), self.pins)
        identity.assert_called_with(self.folder / "runtime.apk", "app.vivy.components.runtime.v1")
        text = self.manifest.read_text()
        for invalid in (text + "runtime=1\n", text.replace(self.pins["builder"], "wrong")):
            self.manifest.write_text(invalid)
            with self.assertRaisesRegex(ValueError, "manifest"):
                p.previous_pair(self.folder)

    def test_previous_identity(self):
        for result in (("2", [p.PUBLIC_SIGNER]), ("1", ["wrong"])):
            with patch("providers.identity", return_value=result), self.assertRaisesRegex(ValueError, "identity"):
                p.previous_pair(self.folder)

    def test_no_overwrite(self):
        with patch("sys.argv", ["providers.py", "host", str(self.folder), "--identity", "key",
                                "--nucleo-source", "archive", "--sha256", "unused", "--builder-version", "2"]):
            with self.assertRaises(FileExistsError):
                p.main()
        self.assertEqual((self.folder / "builder.apk").read_bytes(), b"builder")

    def test_reject_wrong_runtime_and_source(self):
        host = self.folder / "host.zip"
        with p.ZipFile(host, "w") as z:
            z.writestr(p.ABI + "libvivycore.so", b"other")
        with p.ZipFile(host) as z:
            with self.assertRaisesRegex(ValueError, "new Android runtime"):
                p.runtime_assets(z, self.manifest)
            with patch("providers.digest", return_value="820922ad84724700f32d1b4ae78722aab73de987ba5e80f7187c8e02029f5f6f"):
                with self.assertRaisesRegex(ValueError, "source archive"):
                    p.runtime_assets(z, self.manifest)

    def test_signed_payload_requires_exact_supplement(self):
        path = self.folder / "trial.zip"
        with p.ZipFile(path, "w") as z:
            for entry in ("AndroidManifest.xml", "resources.arsc", "assets/source"):
                z.writestr(entry, b"data")
        p.check_contents(None, path, set(), {"assets/source": b"data"})
        with self.assertRaisesRegex(ValueError, "Supplement mismatch"):
            p.check_contents(None, path, set(), {"assets/source": b"wrong"})
