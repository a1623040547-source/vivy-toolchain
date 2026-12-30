"""Compare signed packaging trials to the corresponding full release."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

HOST = "app.vivy.android.dev"
ABI = "lib/arm64-v8a/"
BUILDER = {"assets/kit.xz", "assets/kit.id", "assets/compiler.bin",
           ABI + "libaapt2.so", ABI + "libjrun.so"}
RUNTIME = {ABI + "libvivycore.so"}
KEEP = {"assets/source.json", "assets/public-dev.p12", "assets/apksig.jar",
        "assets/xz.jar", ABI + "libgit.so", "assets/CODEX-NOTICES.txt",
        "assets/NOTICE-AAPT2.txt", "assets/GIT-COPYING.txt"}


def identity(path, package):
    header = subprocess.check_output(["aapt", "dump", "badging", path], text=True).splitlines()[0]
    name, code = re.match(r"package: name='([^']+)' versionCode='(\d+)'", header).groups()
    if name != package:
        raise ValueError("Unexpected package")
    report = subprocess.check_output(["apksigner", "verify", "--print-certs", path], text=True)
    return code, re.findall(r"certificate SHA-256 digest: ([a-f0-9]{64})", report)


def compare(full, probe):
    code, signers = identity(full, HOST)
    if not signers or identity(probe, HOST + ".sizeprobe") != (code, signers):
        raise ValueError("Build number or signer mismatch")
    with ZipFile(full) as before, ZipFile(probe) as after:
        for apk in (before, after):
            if len(apk.namelist()) != len(set(apk.namelist())) or apk.testzip():
                raise ValueError("Invalid archive")
        removed = set(before.namelist()) - set(after.namelist())
        if removed != BUILDER | RUNTIME or set(after.namelist()) - set(before.namelist()):
            raise ValueError("Unexpected change to packaged files")
        for name in KEEP:
            if not after.read(name) or before.read(name) != after.read(name):
                raise ValueError("Changed retained input: " + name)
        def size(names):
            return sum(before.getinfo(n).compress_size for n in names)
        data = dict(build=code, full_bytes=full.stat().st_size, probe_bytes=probe.stat().st_size,
                    full_sha256=hashlib.sha256(full.read_bytes()).hexdigest(),
                    probe_sha256=hashlib.sha256(probe.read_bytes()).hexdigest(),
                    builder_payload_bytes=size(BUILDER), runtime_payload_bytes=size(RUNTIME))
        if data["probe_bytes"] > 30_000_000:
            raise ValueError("Probe exceeds 30 MB")
        return data


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
