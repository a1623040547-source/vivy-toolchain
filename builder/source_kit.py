"""Stage versioned corresponding-source inputs locally. No upload or signing."""
import argparse
import hashlib
from pathlib import Path
import tarfile
from zipfile import ZipFile, ZIP_DEFLATED
from verify import verify, here

ICONV = 'jre/lib/libiconv.so'
PIN = '540df15e445f9117ce757dedf54fefd93c4db34ecf2caf06ef1cb397ac6fc940'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def entry(archive, name):
    with tarfile.open(archive) as tar:
        match, = [e for e in tar if e.isfile() and e.name.split('/', 1)[-1] == name]
        return tar.extractfile(match).read()


def replace(kit, library, output):
    data = library.read_bytes()
    if data[:6] != b'\x7fELF\x02\x01' or data[16:20] != b'\x03\x00\xb7\x00':
        raise ValueError('Expected an arm64 shared library')
    with ZipFile(kit) as src:
        if digest(src.read(ICONV)) != PIN or len(set(src.namelist())) != len(src.namelist()):
            raise ValueError('Unexpected or ambiguous kit')
        with ZipFile(output, 'x') as out:
            for item in src.infolist():
                out.writestr(item, data if item.filename == ICONV else src.read(item))
        with ZipFile(output) as check:
            if check.read(ICONV) != data or check.testzip() is not None:
                raise ValueError('Repack failed')
    print('Repacked local unsigned kit:', digest(data))


def host_scripts(host):
    import subprocess
    revision = 'ddfd468d5dfbb2c9f486f0152aaf160ac19874ce'
    for line in (here/'host_scripts.lock').read_text().splitlines():
        expected, path = line.split()
        data = subprocess.check_output(['git', '-C', host, 'show', revision+':'+path])
        if digest(data) != expected:
            raise ValueError('Host build input changed: '+path)
        yield 'Vivy/'+revision+'/'+path, data


def stage(sources, d8, host, output):
    verify(sources, d8)
    scripts = list(host_scripts(host))
    with ZipFile(output, 'x') as out:
        for name, data in scripts:
            out.writestr(name, data)
        out.write(here.parent/'LICENSE','LICENSE.vivy-toolchain')
        out.write(here/'host_scripts.lock','builder/host_scripts.lock')
        for row in (here/'sources.lock').read_text().splitlines():
            name = row.split()[0]
            out.write(sources/name, 'source/'+name)
        for jdk in ['jdk17u', 'jdk21u']:
            for name in ['LICENSE','ADDITIONAL_LICENSE_INFO','ASSEMBLY_EXCEPTION']:
                out.writestr('notices/'+jdk+'/'+name, entry(sources/(jdk+'.tar.gz'), name))
        out.writestr('notices/libiconv/COPYING.LIB', entry(sources/'libiconv.tar.gz','COPYING.LIB'))
        for name in ['openjdk-17','openjdk-21','libiconv']:
            recipe = entry(sources/'termux-packages.tar.gz','packages/'+name+'/build.sh')
            out.writestr('recipes/'+name+'/build.sh', recipe)
        out.writestr('notices/libiconv/NOTICE', b'GNU libiconv 1.19.1, Copyright (C) 1999-2026 Free Software Foundation, Inc. LGPL 2.1 or later. See COPYING.LIB.\n')
        for name in ['sources.lock','NOTICE-AAPT2.txt','D8-LICENSE.txt']:
            out.write(here/name, name)
        for f in sorted((here.parent/'bench/iconv').glob('*')):
            out.write(f, 'bench/iconv/'+f.name)
        for f in [here/'source_kit.py',here/'verify.py',here/'device_platform.py',here/'test_device_platform.py']:
            if f.is_file() and f.suffix in {'.py','.java','.kt','.tsv','.txt'}:
                out.write(f, 'builder/'+str(f.relative_to(here)), compress_type=ZIP_DEFLATED)
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError('Archive readback failed')
        print('Local source inputs, not cleared for distribution:', len(archive.namelist()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name, fields in [('stage', ['sources','d8','host']), ('replace', ['kit','library'])]:
        p = commands.add_parser(name)
        for field in fields+['output']:
            p.add_argument(field, type=Path)
    a = parser.parse_args()
    if a.command == 'replace':
        replace(a.kit, a.library, a.output)
    else:
        stage(a.sources, a.d8, a.host, a.output)
