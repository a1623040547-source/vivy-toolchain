"""Inventory a trusted local Vivy APK. No extraction or execution."""
import hashlib
import io
import json
import lzma
import sys
from pathlib import Path
from zipfile import ZipFile


def measure(apk):
    with ZipFile(apk) as package:
        names = package.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Ambiguous APK entries")
        abis = sorted({p.split("/")[1] for p in names if p.startswith("lib/") and p.endswith(".so")})
        if not abis:
            raise ValueError("Missing native components")

        def sizes(entries):
            return {p: package.getinfo(p).compress_size for p in entries}

        compiler = sizes(["assets/" + p for p in
                          ("kit.xz", "kit.id", "compiler.bin", "apksig.jar", "xz.jar")] +
                         [f"lib/{abi}/{tool}" for abi in abis for tool in ("libaapt2.so", "libjrun.so")])
        runtime = sizes([f"lib/{abi}/libvivycore.so" for abi in abis])
        with ZipFile(io.BytesIO(lzma.decompress(package.read("assets/kit.xz")))) as kit:
            payload = sum(i.file_size for i in kit.infolist())
            files = {Path(p).name.removesuffix(".flat") for p in kit.namelist() + names}
        total = apk.stat().st_size
        with apk.open("rb") as stream:
            checksum = hashlib.sha256()
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                checksum.update(block)
            digest = checksum.hexdigest()
        return dict(apk_bytes=total, sha256=digest, abis=abis, compiler=compiler,
                    compiler_bytes=sum(compiler.values()), kit_entry_bytes=payload,
                    runtime=runtime, runtime_bytes=sum(runtime.values()),
                    residual_estimate_bytes=total-sum(compiler.values())-sum(runtime.values()),
                    filename_probe={p: p in files for p in
                                    ("d8.jar", "android.jar", "cargo", "rustc", "clang",
                                     "cmake", "libgit.so", "jlink", "python3", "llvm-ar")})


if __name__ == "__main__":
    print(json.dumps(measure(Path(sys.argv[1])), indent=2))
