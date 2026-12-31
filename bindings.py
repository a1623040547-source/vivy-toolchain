"""Check the pinned release inputs and the actual generated Android Rust output."""
from hashlib import sha256
from pathlib import Path
import sys

from registry import graph, require


def verify(root):
    target = root / 'local/codex-rs/target/aarch64-linux-android/release'
    outputs = list(target.glob('build/codex-code-mode-protocol/*/out/codex.code_mode.v1.rs'))
    require(len(outputs) == 1, 'Expected one release output')
    proto = 'codex-rs/code-mode-protocol/src/grpc/codex.code_mode.v1.proto'
    hashes = {
        target / 'codex-app-server': '820922ad84724700f32d1b4ae78722aab73de987ba5e80f7187c8e02029f5f6f',
        outputs[0]: '572b70e713a8582f9ce9fbebb66afc1baab13807e6826375b149514547fdd96a',
        root / 'local' / proto: '9f7ab31882b79af9391a67581f486c650a4e694c251706f365ac8345b42f776d',
        root / 'local/codex-rs/code-mode-protocol/build.rs': '92171dbc25135066d8a17dbdab947566f56e44d8ff39629de67842fa01856658',
        root / 'vendor/prost-build-0.14.3/src/config.rs': 'bcc4a956aded56bb843c7caec63aaf77e9b1c5b4737b7ea2fd3ab57e2343a8e8',
        root / 'vendor/schemafy_lib-0.5.2/src/lib.rs': '73f6b3582e41ef715c8066559ffab123bc679b984c81f0d226686e7f577bd18f',
        root / 'vendor/debugserver-types-0.5.0/src/lib.rs': 'db852b48aedef90a6918f079f1e39d6745de37118cdaded43f20e9790912139a',
    }
    for path, expected in hashes.items():
        require(sha256(path.read_bytes()).hexdigest() == expected, str(path))
    require((root / 'upstream' / proto).read_bytes() == (root / 'local' / proto).read_bytes(), proto)
    schema = (root / 'vendor/debugserver-types-0.5.0/src/schema.json').read_bytes()
    require(sha256(schema.replace(b'\r\n', b'\n')).hexdigest() ==
            '60b8cb58487d1198e70c2bda40f191ae4eebb812925c0f4270d1df01c2818ab9', 'DAP source changed')
    normal = graph(root, 'normal,no-proc-macro')
    require('debugserver-types-0.5.0' in normal, 'Recheck DAP usage')
    require(not any(n.startswith(('Inflector-', 'protoc-bin-vendored-')) for n in normal),
            'Build tool now in target dependencies')


if __name__ == '__main__':
    verify(Path(sys.argv[1]).resolve())
