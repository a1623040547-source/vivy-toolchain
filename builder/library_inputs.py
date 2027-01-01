"""Match the classes actually shipped in a compiler kit against cached Maven inputs."""
import argparse
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from xml.etree import ElementTree
from zipfile import ZipFile


def fingerprint(jar):
    digest = sha256()
    names = sorted(n for n in jar.namelist()
                   if (n.endswith(('.class','.version')) or n.endswith('/pom.properties')) and not re.search(r'(^|/)R(\$[^/]*)?\.class$', n))
    if not names or len(names) != len(set(names)):
        return None
    for name in names:
        digest.update(name.encode()+b'\0'+sha256(jar.read(name)).digest())
    return digest.hexdigest()


def match(kit, cache):
    required = {}
    candidates = defaultdict(list)
    with ZipFile(kit) as archive:
        for item in archive.namelist():
            if not item.startswith(('api/', 'compiler/')) or not item.endswith(('.jar','.jar.flat')):
                continue
            with ZipFile(BytesIO(archive.read(item))) as jar:
                required[item] = fingerprint(jar)
    targets = set(required.values()) - {None}
    for f in sorted(cache.glob('*/*/*/*/*')):
        if f.suffix not in ('.jar','.aar'):
            continue
        with ZipFile(f) as outer:
            if f.suffix == '.aar':
                if 'classes.jar' not in outer.namelist():
                    continue
                with ZipFile(BytesIO(outer.read('classes.jar'))) as inner:
                    result = fingerprint(inner)
            else:
                result = fingerprint(outer)
        if result not in targets:
            continue
        coordinate = ':'.join(f.relative_to(cache).parts[:3])
        licenses = set()
        for pom in f.parents[1].glob('*/*.pom'):
            root = ElementTree.parse(pom)
            licenses.update(x.text or '' for x in root.findall('./{*}licenses/{*}license/{*}name'))
            parent = root.find('./{*}parent')
            if not licenses and parent is not None:
                parts = [parent.findtext('{*}'+k) for k in ('groupId','artifactId','version')]
                if all(v and re.fullmatch(r'[a-zA-Z0-9.-]+', v) and v not in {'.','..'} for v in parts):
                    for base in cache.joinpath(*parts).glob('*/*.pom'):
                        doc = ElementTree.parse(base)
                        licenses.update(x.text or '' for x in doc.findall('./{*}licenses/{*}license/{*}name'))
        candidates[result].append((coordinate,sha256(f.read_bytes()).hexdigest(),','.join(sorted(licenses))))
    for item, key in sorted(required.items()):
        matches = candidates[key]
        if len(matches) == 1:
            yield (item, key, *matches[0])
        else:
            yield (item,key or 'empty','unresolved',str(len(matches)),'')


def notices(kit, cache, kotlin, output):
    rows = list(match(kit, cache))
    lock = Path(__file__).with_name('libraries.lock')
    if ['\t'.join(row) for row in rows] != lock.read_text().splitlines():
        raise ValueError('Unexpected dependency identity or license metadata')
    if sha256(kotlin.read_bytes()).hexdigest() != 'a623871f1cd9c938946948b70ef9170879f0758043885bbd30c32f024e511714':
        raise ValueError('Expected JetBrains kotlin-compiler-2.2.21.zip from the upstream GitHub release')
    with ZipFile(output, 'x') as out:
        out.write(lock, 'libraries.lock')
        with ZipFile(kotlin) as src:
            for n in src.namelist():
                if n.startswith('kotlinc/license/') and not n.endswith('/'):
                    out.writestr(n, src.read(n))
        for coordinate, digest in sorted({(row[2], row[3]) for row in rows}):
            directory = cache.joinpath(*coordinate.split(':'))
            artifact, = [f for f in directory.glob('*/*') if f.suffix in {'.jar','.aar'}
                         and sha256(f.read_bytes()).hexdigest() == digest]
            prefix = 'maven/'+coordinate.replace(':','/')+'/'
            for pom in directory.glob('*/*.pom'):
                out.write(pom, prefix+pom.parent.name+"/"+pom.name)
            with ZipFile(artifact) as src:
                for n in src.namelist():
                    if not n.endswith('/') and re.search(r'(^|/)(license|notice|copying)([.-]|$)', n, re.I):
                        out.writestr(prefix+n, src.read(n))
    with ZipFile(output) as check:
        if len(set(check.namelist())) != len(check.namelist()) or check.testzip() is not None:
            raise ValueError('Unreadable notice file')
        print(f'{len(rows)} inputs, {len(check.namelist())} metadata files. Redistribution review still required.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('kit', type=Path)
    p.add_argument('cache', type=Path)
    p.add_argument('--notices', nargs=2, type=Path, metavar=('KOTLIN_ZIP','NEW_ZIP'))
    args = p.parse_args()
    if args.notices:
        notices(args.kit, args.cache, *args.notices)
        raise SystemExit(0)
    for row in match(args.kit, args.cache):
        print(*row, sep='\t')
