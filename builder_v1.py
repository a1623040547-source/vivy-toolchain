"""Assemble an unsigned ARM64 provider and its corresponding source as a pair."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile
from providers import assemble

root = Path(__file__).resolve().parent
b = root/'builder'


def pinned(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError('Unexpected release input: '+path.name)
    return data


def build(assets, rebuilt, dex, apksig, compiler, runtime, sources, out):
    out.mkdir()
    paired = out/'builder-source.zip'
    with ZipFile(sources) as src, ZipFile(paired, 'x') as dest:
        allowed = {'source/'+row.split()[0]:row.split()[2] for row in (b/'sources.lock').read_text().splitlines()}
        allowed.update({'Vivy/ddfd468d5dfbb2c9f486f0152aaf160ac19874ce/'+row.split()[1]:row.split()[0]
                        for row in (b/'host_scripts.lock').read_text().splitlines()})
        for name, expected in allowed.items():
            data = src.read(name)
            if sha256(data).hexdigest() != expected:
                raise ValueError('Source changed: '+name)
            dest.writestr(name,data)
        for item in ['jdk17u','jdk21u']:
            for n in ('ADDITIONAL_LICENSE_INFO','ASSEMBLY_EXCEPTION','LICENSE'):
                path = 'notices/'+item+'/'+n
                dest.writestr(path,src.read(path))
        for path in ('notices/libiconv/COPYING.LIB','notices/libiconv/NOTICE','recipes/openjdk-17/build.sh',
                     'recipes/openjdk-21/build.sh','recipes/libiconv/build.sh'):
            dest.writestr(path,src.read(path))
        for path in ('LICENSE','builder_v1.py','providers.py','verify_probe.py','bench/iconv/build.sh',
                     'bench/iconv/Check.java','bench/iconv/compile.sh'):
            dest.write(root/path,path if path!='LICENSE' else 'LICENSE.vivy-toolchain')
        for path in sorted(b.iterdir()):
            if path.is_file() and path.suffix in {'.py','.txt','.lock','.gradle'}:
                dest.write(path,path.name if path.name == 'REBUILD.txt' else 'builder/'+path.name)
    with ZipFile(paired) as check:
        if check.testzip() or len(set(check.namelist())) != len(check.namelist()):
            raise ValueError('Invalid source set')
        extra = {'assets/'+n:check.read(n) for n in check.namelist() if n.startswith('notices/')}
    kit = pinned(assets/'kit.xz','d42cc2bbc036355e50e768e42819cd20d7d1c9a4de8ea880a60a78baf8c573e5')
    if (assets/'kit.id').read_text()!=sha256(kit).hexdigest() or (assets/'platform.id').read_bytes()!=b'platform-36_r02':
        raise ValueError('Invalid platform contract')
    pinned(apksig,'c070ed1394629d74641aa0906f60b2ffa1ee77e6366a1f93437f59717b1aeb89')
    with ZipFile(apksig) as jar:
        extra['assets/apksig-LICENSE.txt'] = jar.read('LICENSE')
    extra.update({
        'assets/kit.xz':kit, 'assets/kit.id':(assets/'kit.id').read_bytes(),
        'assets/platform.id':(assets/'platform.id').read_bytes(),
        'assets/compiler.bin':pinned(dex,'7c151fe1e1ae33c330f7dd3f431c15c35241496018afa1efb83924c2ffb83f3d'),
        'lib/arm64-v8a/libjrun.so':pinned(rebuilt/'libjrun.so','83ae52ba90a8d6f81d8f6915ae23c2a90d34eed16acd16b0a95129822930d109'),
        'lib/arm64-v8a/libaapt2.so':pinned(rebuilt/'aapt2','6d68696ee55e5f6946e3aab9cf1fc4cdd2e44a841ca78f2189943d542cb638e2'),
        'assets/compiler-notices.zip':pinned(compiler,'cd98349256b3b853596b6058782b11c7172d28a09002332794a0fb07d6ffd302'),
        'assets/runtime-notices.zip':pinned(runtime,'142adb18c12e3aa0bdf459e9d234afa0ec92ad6d688ac55febfec9b7c0a37eb7'),
        'assets/LICENSE.Vivy':(root/'LICENSE').read_bytes(),
        'assets/COMPONENTS.txt':(b/'COMPONENTS.txt').read_bytes(),
        'assets/NOTICE-AAPT2.txt':pinned(b/'NOTICE-AAPT2.txt','34136e65743e6a5b138b9113ac1622da40c31705b216a48bf9983274e3478261'),
        'assets/D8-LICENSE.txt':(b/'D8-LICENSE.txt').read_bytes(),
        'assets/builder-source.sha256':(sha256(paired.read_bytes()).hexdigest()+'  builder-source.zip\n').encode()
    })
    apk = assemble(None,'builder',set(),out,1,extra)
    with ZipFile(apk) as z:
        if set(z.namelist()) != set(extra)|{'resources.arsc','AndroidManifest.xml'} or any(
                z.read(n)!=data for n,data in extra.items()):
            raise ValueError('Unexpected APK contents')
    print('Unsigned builder and source verified:',apk.stat().st_size,paired.stat().st_size)


if __name__ == '__main__':
    build(*map(Path,sys.argv[1:]))
