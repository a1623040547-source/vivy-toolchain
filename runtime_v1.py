"""Assemble a reviewed Android app-server from a locked offline port, without signing."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tomllib
import tarfile
from zipfile import ZIP_DEFLATED, ZipFile
import registry
from registry import graph, require
from providers import ABI, RUNTIME, assemble, check_contents

HERE = Path(__file__).resolve().parent
REMOVED = {'schemafy-0.5.2', 'schemafy_lib-0.5.2', 'schemafy_core-0.5.2',
           'Inflector-0.11.4', 'debugserver-types-0.5.0'}
TARGET = Path('local/codex-rs/target/aarch64-linux-android/release')


def pinned(path, expected):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, str(path))
    return data


def review(base, root, archive):
    pinned(root/'local/codex-rs/Cargo.lock', '0bfc5c616f26c08445a30c5cfa164403c49f74bb2c806f8c95ebd4725d46eed5')
    pinned(root/'local/codex-rs/Cargo.toml', '37f95a309dbd23380c4829e91046c3953e7156f5a000cf83f808b7b3a6d324dc')
    pinned(root/'starlark/Cargo.toml', 'a4339f8558facfeb4b4cf8f051635b471c61b4f3bdc891f210a31281ccadb73e')
    pinned(root/'starlark/src/debug.rs', '7ac3d0681666592bb64970748a49e82b55b469a1077c73eb6737c117311f4f83')
    subprocess.run(['git','apply','--no-index','--reverse','--check',HERE/'runtime.patch'], cwd=root, check=True)
    generated, = (root/TARGET).glob('build/codex-code-mode-protocol/*/out/codex.code_mode.v1.rs')
    pinned(generated, '572b70e713a8582f9ce9fbebb66afc1baab13807e6826375b149514547fdd96a')
    original = registry.evidence(base)
    require(original == (HERE/'REGISTRY-NOTICES.txt').read_bytes(), 'Registry evidence changed')
    edges = graph(root, 'normal,build')
    baseline = graph(base, 'normal,build')
    require(baseline - edges == REMOVED and not edges - baseline, 'Unexpected graph delta')
    sources = (HERE/'RUNTIME-NOTICES.txt').read_text()
    sources = sources[:sources.index('schemafy_core-')] + sources[sources.index('include_dir-0.7.4,'):]
    lock = tomllib.loads((base/'upstream/codex-rs/Cargo.lock').read_text())
    crates = {p['name']+'-'+p['version']:p['checksum'] for p in lock['package'] if 'checksum' in p}
    mpl = {}
    groups = defaultdict(list)
    for package in sorted(edges):
        folder = root/'vendor'/package
        if not folder.exists():
            require(package.startswith('codex-') or package in sources, package)
            continue
        if tomllib.loads((folder/'Cargo.toml').read_text())['package'].get('license') == 'MPL-2.0':
            path = base/'archives'/(package+'.crate')
            mpl['source/'+path.name] = pinned(path, crates[package])
            with tarfile.open(path, 'r:gz') as tar:
                for member in tar:
                    if member.isfile():
                        require((root/'vendor'/member.name).read_bytes() == tar.extractfile(member).read(),
                                member.name)
        texts = [f for f in sorted(folder.rglob('*')) if f.is_file() and
                 f.name.upper().startswith(('LICENCE','LICENSE','NOTICE','COPYING','COPYRIGHT','AUTHORS'))]
        require(texts or package.encode() in original, package)
        for file in texts:
            groups[file.read_text(errors='replace').strip()].append(package)
    require(len(mpl) == 10, 'Review MPL source set')
    notices = ['OpenAI Codex f8cc658d4616a071489aa0d2d67a04b57cb20412, Vivy Android port.',
               'MPL-2.0 crate sources are included under assets/source/ in this APK (tar.gz).',
               'Starlark 0.14.2 modified to omit the DAP adapter. See runtime.patch.']
    notices.extend((base/'upstream'/f).read_text() for f in ('LICENSE','NOTICE'))
    notices.extend(', '.join(names)+'\n'+text for text, names in groups.items())
    registry_text = b'\n'.join(line for line in original.split(b'\n')
                               if not any(line.startswith(k.encode()+b' ') for k in REMOVED))
    bindings = (HERE/'BINDING-NOTICES.txt').read_bytes()
    rust, = (root/'rust/toolchains').glob('stable-*/share/doc/rust')
    assets = {'CODEX-NOTICES.txt': '\n\n'.join(notices).encode(),
              'REGISTRY-NOTICES.txt': registry_text,
              'RUNTIME-NOTICES.txt': sources.encode(),
              'BINDING-NOTICES.txt': bindings[bindings.index(b'protoc-bin-vendored 3.2.0'):],
              'runtime.patch': (HERE/'runtime.patch').read_bytes(),
              'nucleo-source.tar.gz': pinned(archive, 'd1676ac33a82c5903ffede68ce73c9d924666aa8a102bb649a8fb926a7a61ce1'),
              'COPYRIGHT-library.html': pinned(rust/'COPYRIGHT-library.html',
                  '6ff267b906703be75054cd9148037ad347f3afa78f189108e60bd9933a0e3766')}
    assets.update(mpl)
    for filename, digest in (
        ('NOTICE', '4d5224d1c0b54ffa88b0dc0088191638fdbb7227835095dfb98f7f66b416a323'),
        ('NOTICE.toolchain', 'cbe3237be53c0a819f8df6aac5358fdee848eee3b6571b4e2ca20767ebd7465e'),
    ):
        assets['ndk-r27d/'+filename] = pinned(root/'android-ndk-r27d'/filename, digest)
    for file in sorted((rust/'licenses').glob('*.txt')):
        assets['licenses/'+file.name] = file.read_bytes()
    return {'assets/'+k: v for k,v in assets.items()}


if __name__ == '__main__':
    base, root, archive, out = [Path(x).resolve() for x in sys.argv[1:]]
    extra = review(base, root, archive)
    out.mkdir()
    with ZipFile(out/'payload.zip', 'x', ZIP_DEFLATED) as z:
        z.write(root/TARGET/'codex-app-server', ABI+'libvivycore.so')
    with ZipFile(out/'payload.zip') as z:
        apk = assemble(z, 'runtime', RUNTIME, out, 1, extra)
        check_contents(z, apk, RUNTIME, extra)
        print(apk, sha256(apk.read_bytes()).hexdigest())
