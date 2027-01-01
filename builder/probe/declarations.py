"""Compile a narrow set of reviewed AOSP signatures absent from OpenJDK and legacy jars."""

import re


def descriptor(t):
    basic = {'int': 'I', 'void': 'V', 'boolean': 'Z', 'String': 'Ljava/lang/String;',
             'Class<?>': 'Ljava/lang/Class;', 'ClassLoader': 'Ljava/lang/ClassLoader;',
             'java.nio.Buffer': 'Ljava/nio/Buffer;', 'java.time.chrono.Era': 'Ljava/time/chrono/Era;',
             'Class<? extends java.lang.annotation.Annotation>': 'Ljava/lang/Class;',
             'Object': 'Ljava/lang/Object;', 'android.content.Context': 'Landroid/content/Context;'}
    return basic[t]


def compile_extensions(root, cache):
    rows = []
    for row in (root/'extensions.tsv').read_text().splitlines():
        prefix, owner, line = row.split('\t')
        source, = [s.split()[0] for s in (root/'sources.tsv').read_text().splitlines() if s.startswith(prefix)]
        text = (cache/source).read_text()
        package, cls = owner.rsplit('/', 1)
        block = text.split('package '+package.replace('/', '.')+' {', 1)[1].split('\n}', 1)[0]
        body = re.split(r'^  [^ ].*?(?:class|interface) '+cls+r'\b[^\n]*\{\n', block, flags=re.M)[1].split('\n  }', 1)[0]
        if '    '+line not in body.splitlines():
            raise ValueError(row)
        kind, decl = line.rstrip(';').split(' ', 1)
        decl = decl.replace('@NonNull ', '').replace('@Deprecated ', '')
        access = (1 if decl.startswith('public ') else 4) | (8 if ' static ' in decl else 0)
        if ' final ' in decl:
            access |= 16
        head, _, params = decl.partition('(')
        name = '<init>' if kind == 'ctor' else head.split()[-1]
        result = 'V' if kind == 'ctor' else descriptor(head.split()[-2])
        args = ''.join(descriptor(t) for t in params.rstrip(')').split(', ') if t)
        d = result if kind == 'field' else '(' + args + ')' + result
        rows.append(f'{owner} {access} {name} {d}')
    return '\n'.join(rows)
