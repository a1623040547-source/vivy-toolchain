"""Rebuild only an experimental API surface. No Google SDK jar or release APK input."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED, ZipInfo
import argparse
import re

HERE = Path(__file__).resolve().parent
ROBO = 'ead18e465e8a4c2b93a59d7d7a68c1830f3cd8f1b6bcdfd96f45d658ba979ce3'


def symbols(declarations):
    names, signatures = set(), set()
    for line in declarations.splitlines():
        if line.startswith('package '):
            package = line.split()[1].replace('.', '/')
        elif line.startswith('  ') and not line.startswith('   ') and line.endswith('{'):
            cls = package + '/' + re.search(r'(?:class|interface|enum) ([\w.]+)', line)[1].replace('.', '$')
            names.add(cls)
            bounds = dict(re.findall(r'(?:<|, )([A-Z]) extends ([\w.]+)', line))
            if ' enum ' in line:
                names.update({cls+' values', cls+' valueOf'})
                signatures.update({cls+' values()', cls+' valueOf(java.lang.String)'})
        elif line.startswith(('    field ', '    enum_constant ')):
            names.add(cls+' '+line.split(' = ')[0].rstrip(';').split()[-1])
        elif line.startswith(('    method ', '    ctor ')):
            decl = line.split(') default ')[0] + ')'
            for _ in range(5):
                decl = re.sub(r'@[\w.]+\((?:[^()]|\([^()]*\))*\)', '', decl)
                decl = re.sub(r'<[^<>]*>', '', decl)
            decl = re.sub(r'@[\w.]+', '', decl)
            if '(' not in decl:
                continue
            method = '<init>' if line.startswith('    ctor ') else decl.split('(')[0].split()[-1]
            key = cls+' '+method
            names.add(key)
            params = decl.split('(', 1)[1].split(')')[0]
            values = []
            for item in params.split(',') if params.strip() else []:
                item = item.replace('...', '[]').strip()
                if re.fullmatch('[A-Z](?:[0-9])?', item):
                    item = bounds.get(item, 'java.lang.Object')
                if re.fullmatch(r'[A-Z]\w+(?:\[\])*', item):
                    item = 'java.lang.' + item
                values.append(item)
            signatures.add(key+'('+','.join(values)+')')
    return names, signatures


def build(args):
    allowed, members = set(), set()
    for row in (HERE/'sources.tsv').read_text().splitlines():
        digest, url = row.split()
        raw = (args.cache/digest).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(url)
        data = raw.decode()
        if 'android-14.0.0_r1' in url:
            data = re.search(r'^package android.graphics.pdf .*?^}', data, re.S | re.M).group()
        names, sigs = symbols(data)
        allowed.update(names)
        members.update(sigs)
    if sha256(args.robo.read_bytes()).hexdigest() != ROBO:
        raise ValueError('Unexpected Robolectric build')
    path = args.output.resolve()
    path.mkdir()
    (path/'allow').write_text('\n'.join(sorted(allowed)))
    (path/'members').write_text('\n'.join(sorted(members)))
    jmods = sorted(args.jmods.resolve().glob('java.*.jmod'))
    if not jmods:
        raise ValueError('Missing Java modules')
    run(['javac','-cp',args.asm,'-d',path,HERE/'Trim.java'], check=True)
    run(['java','-cp',str(path)+':'+str(args.asm.resolve()),'Trim',args.robo.resolve(),*jmods],
        check=True, cwd=path)
    with ZipFile(args.robo) as src, ZipFile(path/'resources.apk','x') as out:
        for name in src.namelist():
            if name.startswith('res/') or name in ('resources.arsc','AndroidManifest.xml'):
                out.writestr(name,src.read(name))
    run([args.aapt2,'optimize','-c','en','--target-densities','xhdpi','-o',path/'symbols.apk',
         path/'resources.apk'],check=True)
    with ZipFile(path/'android-probe.jar','x') as out:
        with ZipFile(path/'symbols.apk') as resources:
            for name in ('resources.arsc','AndroidManifest.xml'):
                out.writestr(ZipInfo(name),resources.read(name),
                             compress_type=ZIP_STORED if name.endswith('arsc') else ZIP_DEFLATED)
        with ZipFile(path/'slim.jar') as classes:
            for name in classes.namelist():
                out.writestr(ZipInfo(name),classes.read(name),compress_type=ZIP_DEFLATED)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['cache','robo','jmods','asm','aapt2','output']:
        parser.add_argument(name,type=Path)
    build(parser.parse_args())
