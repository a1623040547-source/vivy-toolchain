"""Stage private builder inputs without the Android SDK. No signing or publication."""
import argparse
import hashlib
import lzma
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, ZipFile

PLATFORM = b'platform-36_r02'


def digest(stream):
    sha = hashlib.sha256()
    for block in iter(lambda: stream.read(1048576), b''):
        sha.update(block)
    return sha.hexdigest()


def stage(kit, expected, assets):
    with kit.open('rb') as stream:
        if digest(stream) != expected:
            raise ValueError('Unreviewed source kit')
    with TemporaryDirectory(dir=assets.parent) as work:
        work = Path(work)
        out = work / 'assets'
        out.mkdir()
        with ZipFile(kit) as src, ZipFile(work/'kit.zip', 'w', ZIP_STORED) as dest:
            names = src.namelist()
            platform = [n for n in names if n in ('android/android.jar', 'android/android.jar.flat')]
            if len(platform) != 1 or len(names) != len(set(names)):
                raise ValueError('Expected exactly one platform')
            for name in names:
                if name in platform:
                    continue
                if name.startswith('android/') and name not in ('android/d8.jar', 'android/d8.jar.flat'):
                    raise ValueError('Unexpected Android SDK material')
                if name.startswith('/') or '\\' in name or set(name.split('/')) & {'', '.', '..'}:
                    raise ValueError('Invalid kit entry')
                with src.open(name) as data, dest.open(name, 'w') as entry:
                    shutil.copyfileobj(data, entry, 1048576)
        with (work/'kit.zip').open('rb') as raw, lzma.open(out/'kit.xz', 'wb', preset=5) as compressed:
            shutil.copyfileobj(raw, compressed, 1048576)
        with (out/'kit.xz').open('rb') as stream:
            (out/'kit.id').write_text(digest(stream))
        (out/'platform.id').write_bytes(PLATFORM)
        if assets.exists():
            raise FileExistsError(assets)
        out.rename(assets)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path)
    parser.add_argument('sha256')
    parser.add_argument('assets', type=Path)
    args = parser.parse_args()
    stage(args.kit, args.sha256, args.assets)
