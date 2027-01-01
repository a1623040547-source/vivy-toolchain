"""Rebuild only an experimental API surface. No Google SDK jar or release APK input."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED, ZipInfo
from declarations import compile_extensions, modifiers
import argparse
import re

HERE = Path(__file__).resolve().parent
ROBO = 'ead18e465e8a4c2b93a59d7d7a68c1830f3cd8f1b6bcdfd96f45d658ba979ce3'


def symbols(declarations, fields=None):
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
            key = cls+' '+line.split(' = ')[0].rstrip(';').split()[-1]
            names.add(key)
            if fields is not None:
                fields.add(key)
        elif line.startswith(('    method ', '    ctor ')):
            local_bounds = bounds | dict(re.findall(r'(?:<|, )([A-Z]) extends ([\w.]+)', line))
            decl = re.sub(r'"(?:\\.|[^"\\])*"', '""', line).split(') default ')[0] + ')'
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
                array = item[len(item.rstrip('[]')):]
                base = item.removesuffix(array)
                if re.fullmatch('[A-Z](?:[0-9])?|Params|Progress|Result|KeyType|ValueType|T_CONS', base):
                    item = local_bounds.get(base, 'java.lang.Object') + array
                if re.fullmatch(r'[A-Z]\w+(?:\[\])*', item):
                    item = 'java.lang.' + item
                values.append(item)
            signatures.add(key+'('+','.join(values)+')')
    return names, signatures


def checked(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'Unverified input: {path}')
    return path.resolve()


def supplements(cache, path, allowed, members):
    files = {}
    for row in (HERE/'supplements.tsv').read_text().splitlines():
        key, digest, url = row.split()
        files[key] = checked(cache/digest, digest)
    # The pinned module exposes these two methods and one constant in source.
    ext = files['se.java'].read_text()
    owner = 'android/os/ext/SdkExtensions'
    allowed.add(owner)
    for signature in ['getExtensionVersion(int)', 'getAllExtensionVersions()', 'AD_SERVICES']:
        name = signature.split('(')[0]
        if not re.search(r'public static [^;{]*? ' + name + r'[( ]', ext):
            raise ValueError(name)
        allowed.add(owner+' '+name)
        if '(' in signature:
            members.add(owner+' '+signature)
    source = path/'NumericShaper.java'
    source.write_bytes(files[source.name].read_bytes())
    run(['javac','-proc:none','--patch-module',f'java.desktop={path}','-d',path,source],check=True)
    with ZipFile(path/'numeric.jar','x') as out:
        for name in ['NumericShaper','NumericShaper$Range']:
            cls = 'java/awt/font/'+name+'.class'
            out.writestr(cls,(path/cls).read_bytes())
    return files['base21'], [path/'numeric.jar', files['google.jar'], files['legacy.jar']]


def binary_surface(allowed, members):
    # Additional JVM entries present in the API 36 compiler, absent from current.txt.
    # Trim resolves only actual definitions from the pinned android-all input.
    flag = 'android/annotation/FlaggedApi'
    allowed.update({flag, flag+' value'})
    members.add(flag+' value()')
    for cls in ['EthernetNetworkSpecifier', 'L2capNetworkSpecifier',
                'wifi/WifiNetworkSpecifier', 'wifi/aware/WifiAwareNetworkSpecifier']:
        owner = 'android/net/'+cls
        allowed.add(owner+' canBeSatisfiedBy')
        members.add(owner+' canBeSatisfiedBy(android.net.NetworkSpecifier)')
        if cls in {'L2capNetworkSpecifier', 'wifi/WifiNetworkSpecifier'}:
            allowed.add(owner+' redact')
            members.add(owner+' redact()')


def build(args):
    allowed, members, fields = set(), set(), {'android/os/ext/SdkExtensions AD_SERVICES'}
    for row in (HERE/'sources.tsv').read_text().splitlines():
        digest, url = row.split()
        raw = (args.cache/digest).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(url)
        data = raw.decode()
        if 'android-14.0.0_r1' in url:
            data = re.search(r'^package android.graphics.pdf .*?^}', data, re.S | re.M).group()
        if '/pdf/framework/api/' in url:
            # Resolve the shared PDF surface on the actual class, never copy implementations.
            shared = '\n'.join(line for line in data.splitlines()
                               if 'enable_edit_pdf_' not in line and 'enable_get_top_pdf_' not in line)
            data = shared + '\n' + shared.replace('PdfRendererPreV', 'PdfRenderer')
        local_fields = set()
        names, sigs = symbols(data, local_fields)
        if 'android-10.0.0_r1' in url:
            fallback = {'android/graphics/ColorMatrix'}
            names = {x for x in names if x.split()[0] in fallback}
            sigs = {x for x in sigs if x.split()[0] in fallback}
        fields.update(names & local_fields)
        allowed.update(names)
        members.update(sigs)
    if sha256(args.robo.read_bytes()).hexdigest() != ROBO:
        raise ValueError('Unexpected Robolectric build')
    path = args.output.resolve()
    path.mkdir()
    base21, fallback = supplements(args.cache, path, allowed, members)
    excluded = set((HERE/'unreleased.txt').read_text().splitlines())
    allowed = {x for x in allowed if x.split()[0] not in excluded}
    members = {x for x in members if x.split()[0] not in excluded}
    (path/'hidden-bridges').write_bytes((HERE/'hidden-bridges.txt').read_bytes())
    (path/'exclude').write_bytes((HERE/'unreleased-members.txt').read_bytes())
    (path/"modifiers").write_text(modifiers(HERE, args.cache))
    (path/'extensions').write_text(compile_extensions(HERE, args.cache))
    if args.binary:
        binary_surface(allowed, members)
    (path/'allow').write_text('\n'.join(sorted(allowed)))
    (path/'fields').write_text('\n'.join(sorted(fields & allowed)))
    (path/'members').write_text('\n'.join(sorted(members)))
    jmods = [checked(args.jmods/name, digest) for digest, name in
             (line.split() for line in (HERE/'jmods.tsv').read_text().splitlines())]
    run(['javac','-cp',args.asm,'-d',path,HERE/'Trim.java',HERE/'Ancestors.java'], check=True)
    run(['java','-Dprobe.binary='+str(args.binary).lower(),'-cp',str(path)+':'+str(args.asm.resolve()),'Trim',args.robo.resolve(),base21,*jmods,*fallback],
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
    parser.add_argument("--binary", action="store_true", help="Probe API 36 JVM-only declarations separately")
    build(parser.parse_args())
