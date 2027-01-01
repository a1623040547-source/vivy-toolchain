"""Verify offline Gradle runtime inputs and the kit they contributed to. Local use only."""
from io import BytesIO
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree
import sys
import struct
import re


def dex_types(data):
    # Only class definitions are evidence of inclusion, never arbitrary type references.
    def word(offset):
        return struct.unpack_from('<I', data, offset)[0]
    strings, types, count, start = map(word, (60, 68, 96, 100))
    for i in range(count):
        offset = word(strings + word(types + word(start + i * 32) * 4) * 4)
        while data[offset] & 128:
            offset += 1
        name = data[offset+2:data.index(b'\0', offset+1)-1].decode('utf-8')
        yield name, bool(word(start+i*32+4) & 0x1000)


def inventory(records):
    entries = {}
    for record in json.loads(records.read_text()):
        coordinate, file = record['coordinate'], Path(record['file'])
        if entries.setdefault(coordinate, file) != file:
            raise ValueError('Multiple artifacts for '+coordinate)
    for key, file in sorted(entries.items()):
        if ':'.join(file.parts[-5:-2]) != key:
            raise ValueError('Wrong dependency path: '+key)
        pom, = file.parent.parent.glob('*/*.pom')
        poms = [pom]
        doc = ElementTree.parse(pom)
        license_names = sorted({n.text for n in doc.findall('./{*}licenses/{*}license/{*}name')})
        if not license_names:
            parts = [doc.findtext('./{*}parent/{*}'+key) for key in ('groupId','artifactId','version')]
            if all(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9.-]*', x or '') for x in parts):
                parent, = file.parents[4].joinpath(*parts).glob('*/*.pom')
                poms.append(parent)
                license_names = sorted({n.text for n in ElementTree.parse(parent).findall('./{*}licenses/{*}license/{*}name')})
        if not license_names:
            raise ValueError('Missing license: '+key)
        yield [key, sha256(file.read_bytes()).hexdigest(), ','.join(sha256(x.read_bytes()).hexdigest() for x in poms),
               ', '.join(license_names)], file, poms


def verify(records, kit, exported, output):
    inputs = list(inventory(records))
    lock = Path(__file__).with_name('runtime.lock')
    if lock.read_text().splitlines() != ['\t'.join(row) for row, _, _ in inputs]:
        raise ValueError('Runtime library identities changed')
    classes, files = set(), {}
    supplemental = {}
    supplemental[lock.name] = lock.read_bytes()
    for row, file, poms in inputs:
        prefix = row[0].replace(':','/')+'/'
        for pom in poms:
            supplemental[prefix+pom.name] = pom.read_bytes()
        with ZipFile(file) as archive:
            for name in archive.namelist():
                if name.endswith('.so'):
                    files[name] = sha256(archive.read(name)).digest()
                if not name.endswith('/') and re.match(r'(license|copying|notice)([.-]|$)', Path(name).name, re.I):
                    supplemental[prefix+name] = archive.read(name)
            jars = [file] if file.suffix == '.jar' else [BytesIO(archive.read(n)) for n in
                    archive.namelist() if n == 'classes.jar' or n.startswith('libs/') and n.endswith('.jar')]
            for i, jar in enumerate(jars):
                with ZipFile(jar) as java:
                    for name in java.namelist():
                        if name.endswith('.class'):
                            classes.add(name[:-6])
                        elif file.suffix != '.jar' and not name.endswith('/') and re.match(r'(license|copying|notice)([.-]|$)', Path(name).name, re.I):
                            supplemental[prefix+str(i)+'/'+name] = java.read(name)
    defined = {}
    pins = {'runtime/classes.dex': '3364070e2175df5c9555210e73163215045af6a5ffb73e818c63e6d1d5f47505',
            'runtime/classes2.dex': 'a8aabd61e13e73d1af58eacf3e21e8f66643719db458fe7425cd9753faa30906'}
    with ZipFile(kit) as built:
        for name in ['runtime/classes.dex','runtime/classes2.dex','libs.zip','packages.txt']:
            data = built.read(name)
            if data != (exported/name).read_bytes():
                raise ValueError('Changed Gradle output: '+name)
            if name.endswith('.dex'):
                if sha256(data).hexdigest() != pins[name]:
                    raise ValueError('Review compiler-generated definitions in '+name)
                for cls, synthetic in dex_types(data):
                    if cls in defined:
                        raise ValueError('Duplicate DEX definition: '+cls)
                    defined[cls] = synthetic
        with ZipFile(BytesIO(built.read('resources.jar.flat'))) as r, ZipFile(exported/'resources.jar') as original:
            if sorted(r.namelist()) != sorted(original.namelist()):
                raise ValueError('Resource set changed')
            for name in r.namelist():
                data = r.read(name)
                if data != original.read(name):
                    raise ValueError('Resource changed: '+name)
                if name.endswith('.so') and files.get('jni/'+name[4:]) != sha256(data).digest():
                    raise ValueError('Unknown native library: '+name)
    generated = set()
    for name in defined.keys()-classes:
        match = re.fullmatch(r'(.+)\$\$ExternalSynthetic(?:Lambda|Backport|BackportWithForwarding)\d+', name)
        if match and defined[name] and match[1] in classes:
            generated.add(name)
    unknown = sorted(defined.keys()-classes-generated)
    print(len(inputs),'libraries,',len(defined),'DEX classes,',len(generated),'compiler-generated,',len(unknown),'unknown')
    if unknown:
        print(*unknown[:6],sep='\n')
        raise ValueError('Review unmatched definitions. This inventory does not authorize distribution.')
    with ZipFile(output, 'x') as out:
        for name, data in sorted(supplemental.items()):
            out.writestr(name, data)


if __name__ == '__main__':
    if len(sys.argv) == 2:
        for row, _, _ in inventory(Path(sys.argv[1])):
            print(*row, sep='\t')
    else:
        verify(*map(Path, sys.argv[1:]))
