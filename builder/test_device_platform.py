import lzma
from io import BytesIO
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from device_platform import stage


class DevicePlatformTest(unittest.TestCase):
    def test_filter(self):
        for name in ('android/android.jar', 'android/android.jar.flat', 'android/unknown.jar',
                     'android/../android.jar', 'android/android.jar.bak'):
            with self.subTest(name=name), TemporaryDirectory() as directory:
                root = Path(directory)
                src, assets = root/'input.zip', root/'assets'
                with ZipFile(src, 'w') as kit:
                    kit.writestr(name, b'platform')
                    kit.writestr('android/d8.jar.flat', b'compiler')
                with self.assertRaises(ValueError):
                    stage(src, 'wrong', assets)
                expected = sha256(src.read_bytes()).hexdigest()
                if name not in ('android/android.jar', 'android/android.jar.flat'):
                    with self.assertRaises(ValueError):
                        stage(src, expected, assets)
                    self.assertFalse(assets.exists())
                    continue
                stage(src, expected, assets)
                self.assertEqual((assets/'platform.id').read_bytes(), b'platform-36_r02')
                data = (assets/'kit.xz').read_bytes()
                self.assertEqual((assets/'kit.id').read_text(), sha256(data).hexdigest())
                with ZipFile(BytesIO(lzma.decompress(data))) as checked:
                    self.assertEqual(checked.namelist(), ['android/d8.jar.flat'])
                    self.assertEqual(checked.read('android/d8.jar.flat'), b'compiler')


if __name__ == '__main__':
    unittest.main()
