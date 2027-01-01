"""Produce a replacement kit from the v1 release without its signing key."""
from hashlib import sha256
import lzma
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

NAME = 'jre/lib/libiconv.so'


def relink(archive, library, dest):
    data = library.read_bytes()
    if data[:6] != b'\x7fELF\x02\x01' or data[16:20] != b'\x03\x00\xb7\x00':
        raise ValueError('Expected an ARM64 shared library')
    dest.mkdir()
    with TemporaryDirectory(dir=dest) as tmp:
        raw = Path(tmp)/'original.zip'
        with lzma.open(archive) as src, raw.open('wb') as out:
            shutil.copyfileobj(src, out, 1048576)
        changed = Path(tmp)/'modified.zip'
        with ZipFile(raw) as src, ZipFile(changed, 'w') as out:
            if src.namelist().count(NAME) != 1:
                raise ValueError('Unexpected library layout')
            for item in src.infolist():
                out.writestr(item, data if item.filename == NAME else src.read(item))
        with ZipFile(changed) as image:
            if image.read(NAME) != data or image.testzip():
                raise ValueError('Failed replacement')
        packed = dest/'kit.xz'
        with changed.open('rb') as src, lzma.open(packed, 'xb', preset=5) as out:
            shutil.copyfileobj(src, out, 1048576)
        (dest/'kit.id').write_text(sha256(packed.read_bytes()).hexdigest())
        (dest/'platform.id').write_bytes(b'platform-36_r02')


if __name__ == '__main__':
    relink(*map(Path, sys.argv[1:]))
