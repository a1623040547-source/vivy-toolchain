"""Check candidate sources and notices. No SDK binaries are accepted for redistribution."""
from pathlib import Path
from hashlib import sha256
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent


def check(data, expected, label):
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Review changed input: {label}")


def verify(sources, d8):
    for row in (here/'sources.lock').read_text().splitlines():
        name, url, digest, size, *_ = row.split()
        data = (sources/name).read_bytes()
        check(data, digest, url)
        if len(data) != int(size):
            raise ValueError(name)
    check(d8.read_bytes(), '4097ff9c46c185c6e7214da7fe9b1befb5adeea5cc9ca349270e0249904f9240', d8)
    with ZipFile(d8) as jar:
        if jar.read('LICENSE') != (here/'D8-LICENSE.txt').read_bytes():
            raise ValueError('Retain complete R8 licensing terms')
    check((here/'NOTICE-AAPT2.txt').read_bytes(),
          '34136e65743e6a5b138b9113ac1622da40c31705b216a48bf9983274e3478261', 'ARM64 notices')
    print('Verified source archives and notices only. Builder publication remains blocked.')


if __name__ == '__main__':
    verify(*map(Path, sys.argv[1:]))
