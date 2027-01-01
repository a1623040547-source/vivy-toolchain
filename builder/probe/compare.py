"""Read only a local public API reference. Never package the reference."""
from collections import Counter
from pathlib import Path
from subprocess import check_output, run
from tempfile import TemporaryDirectory
from sys import argv
from platform_probe import checked, symbols, HERE

# AOSP platform/prebuilts/sdk android-16.0.0_r4, 36/public/api/android.txt
REFERENCE = '86a9623bd9415aec21cf302c117e4a771c2e50a897510a857d39ec13cfa9c4c9'


def compare(reference, jar, asm, local_sdk=None):
    declarations = checked(reference, REFERENCE).read_text()
    names, signatures = symbols(declarations)
    with TemporaryDirectory() as out:
        run(['javac', '-cp', asm, '-d', out, HERE/'Inspect.java', HERE/'Resolve.java'], check=True)
        lines = check_output(['java', '-cp', f'{out}:{asm}', 'Inspect', jar], text=True)
        if local_sdk:
            report = check_output(['java', '-cp', f'{out}:{asm}', 'Resolve', local_sdk, jar], text=True)
            counts = Counter(tuple(line.split('\t')[:2]) for line in report.splitlines())
            for category, count in sorted(counts.items()):
                print(*category, count)
            def abi(source):
                data = check_output(['java', '-cp', f'{out}:{asm}', 'Inspect', source, 'abi'], text=True)
                return {x for x in data.splitlines() if ' ' in x and ' <clinit>' not in x}
            expected, provided = abi(local_sdk), abi(jar)
            print(f'Local SDK member descriptors: common {len(expected & provided)}, '
                  f'unmatched {len(expected-provided)}, extra {len(provided-expected)}')
    actual = set(lines.splitlines())
    classes = {s for s in names if ' ' not in s}
    emitted = {s for s in actual if ' ' not in s}
    print(f'Types {len(classes & emitted)} missing {len(classes-emitted)} extra {len(emitted-classes)}')
    methods = {s for s in actual if '(' in s}
    print(f'Declared method keys only: common {len(methods & signatures)}, '
          f'unmatched {len(signatures-methods)}, extra {len(methods-signatures)}')
    if classes != emitted:
        raise SystemExit('Type mismatch')
    if methods != signatures or (local_sdk and expected != provided):
        raise SystemExit('Member comparison failed. This is not a release candidate.')


if __name__ == '__main__':
    compare(*map(Path, argv[1:]))
