"""Package local development payloads, without services, permissions or UI.

Use the host SDK (ANDROID_HOME, build tools on PATH) and the public development
identity. Pass the trusted full APK digest separately. No installation or upload.
--previous accepts a trusted v1 pair and its pins. An unchanged v1 is reused
byte-for-byte. Keep that directory for fallback. Use a fresh output directory.
"""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from verify_probe import ABI, BUILDER, HOST, RUNTIME, identity

NOTICES = {"assets/COMPONENTS.txt", "assets/NOTICE-AAPT2.txt",
           "assets/CODEX-NOTICES.txt", "assets/GIT-COPYING.txt"}
PUBLIC_SIGNER = "b3e4551bee3a815fee6ccde8167b6058df6d8c27d78d7604ea32de6cede1ee9c"


def digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()


COMPONENTS = {"builder": BUILDER, "runtime": RUNTIME}


def package_id(name, version):
    return f"app.vivy.components.{name}.v{version}"


def verified_digest(apk, name, version):
    if identity(apk, package_id(name, version)) != (str(version), [PUBLIC_SIGNER]):
        raise ValueError(f"Unexpected component identity: {name}")
    with apk.open("rb") as stream:
        return digest(stream)


def properties(versions, current, previous):
    lines = []
    for name, version in versions.items():
        pins = {version: current[name]}
        if previous and version == 2:
            pins[1] = previous[name]
        lines.append(name + "=" + ",".join(map(str, pins)))
        lines.extend(f"{package_id(name, v)}={sha}" for v, sha in pins.items())
    return "\n".join(lines) + "\n"


def previous_pair(folder):
    pins = {}
    for name in COMPONENTS:
        apk = folder / (name + ".apk")
        pins[name] = verified_digest(apk, name, 1)
    expected = properties(dict.fromkeys(COMPONENTS, 1), pins, {})
    actual = (folder / "components.properties").read_text(encoding="ascii")
    if sorted(actual.splitlines()) != sorted(expected.splitlines()):
        raise ValueError("Previous v1 manifest or APK digest mismatch")
    return pins


def runtime_assets(source, archive):
    """Keep the reviewed notices and corresponding source bound to one runtime."""
    with source.open(ABI + "libvivycore.so") as binary:
        if digest(binary) != "820922ad84724700f32d1b4ae78722aab73de987ba5e80f7187c8e02029f5f6f":
            raise ValueError("Review notices for the new Android runtime")
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != "d1676ac33a82c5903ffede68ce73c9d924666aa8a102bb649a8fb926a7a61ce1":
        raise ValueError("Unexpected nucleo source archive")
    notices = Path(__file__).with_name("RUNTIME-NOTICES.txt").read_bytes()
    if hashlib.sha256(notices).hexdigest() != "de863c99c0791e7330f4a2aedf0ad53f1f2440085eafea98eb7d19cd9852738c":
        raise ValueError("Review the changed runtime notices")
    registry = Path(__file__).with_name("REGISTRY-NOTICES.txt").read_bytes()
    if hashlib.sha256(registry).hexdigest() != "68621c9ca9e67f583e04b371090fcdc5bdfa54ea59986bfa29fe9e3db3bd65fa":
        raise ValueError("Review the changed registry notices")
    bindings = Path(__file__).with_name("BINDING-NOTICES.txt").read_bytes()
    if hashlib.sha256(bindings).hexdigest() != "f27deab7993b94ea1881337a216f6653b90994b99d748fdf564c3c2bd277d9e6":
        raise ValueError("Review the changed binding notices")
    return {"assets/BINDING-NOTICES.txt": bindings,
            "assets/REGISTRY-NOTICES.txt": registry,
            "assets/nucleo-source.tar.gz": data, "assets/RUNTIME-NOTICES.txt": notices}


def assemble(source, name, files, folder, version, extra):
    package = package_id(name, version)
    manifest = folder / "AndroidManifest.xml"
    manifest.write_text(f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{package}" android:versionCode="{version}" android:versionName="1.0.0">
    <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
    <application android:hasCode="false" android:extractNativeLibs="true"
        android:allowBackup="false"/>
</manifest>''', encoding="utf-8")
    sdk = Path(os.environ["ANDROID_HOME"]) / "platforms/android-36/android.jar"
    raw, aligned = (folder / f"{name}{suffix}.apk" for suffix in ("-raw", "-aligned"))
    subprocess.run(["aapt2", "link", "-I", sdk, "--manifest", manifest, "-o", raw], check=True)
    with ZipFile(raw, "a") as apk:
        for path, data in extra.items():
            apk.writestr(ZipInfo(path), data)
        for path in sorted(files):
            info = ZipInfo(path)
            info.compress_type = source.getinfo(path).compress_type
            with source.open(path) as src, apk.open(info, "w") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
    subprocess.run(["zipalign", "-P", "16", "4", raw, aligned], check=True)
    return aligned


def build(source, name, files, key, folder, version, extra):
    aligned = assemble(source, name, files, folder, version, extra)
    signed = folder / f"{name}.apk"
    subprocess.run(["apksigner", "sign", "--ks", key, "--ks-key-alias", "vivy",
                    "--ks-pass", "stdin", "--v1-signing-enabled", "false", "--v4-signing-enabled", "false",
                    "--out", signed, aligned], input=b"public-dev\n", check=True)
    subprocess.run(["zipalign", "-c", "-P", "16", "4", signed], check=True)
    return signed


def check_contents(source, signed, files, extra):
    with ZipFile(signed) as apk:
        entries = set(apk.namelist())
        if len(entries) != len(apk.namelist()) or entries != files | set(extra) | {"AndroidManifest.xml", "resources.arsc"}:
            raise ValueError(f"Unexpected archive entries: {entries - files}")
        for path, data in extra.items():
            if apk.read(path) != data:
                raise ValueError("Supplement mismatch: " + path)
        for path in files:
            with source.open(path) as src, apk.open(path) as dst:
                if not apk.getinfo(path).file_size or digest(src) != digest(dst):
                    raise ValueError("Payload mismatch: " + path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--identity", required=True, type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--nucleo-source", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    for name in COMPONENTS:
        parser.add_argument(f"--{name}-version", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    versions = {name: getattr(args, name + "_version") for name in COMPONENTS}
    outputs = [name + ".apk" for name in COMPONENTS] + ["components.properties"]
    if any(os.path.lexists(args.output / f) for f in outputs):
        raise FileExistsError("Use a fresh component directory")
    old = previous_pair(args.previous) if args.previous else {}
    with args.host.open("rb") as src:
        if digest(src) != args.sha256:
            raise ValueError("Host digest mismatch")
    code, signers = identity(args.host, HOST)
    if signers != [PUBLIC_SIGNER]:
        raise ValueError("Expected a public development build")
    print("Host", code, args.sha256)
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output) as tmp, ZipFile(args.host) as source:
        if len(source.namelist()) != len(set(source.namelist())):
            raise ValueError("Duplicate host entries")
        supplement = runtime_assets(source, args.nucleo_source)
        if old:
            check_contents(source, args.previous / "runtime.apk", NOTICES | RUNTIME, supplement)
        folder = Path(tmp)
        current = {}
        for name, version in versions.items():
            extra = supplement if name == "runtime" else {}
            files = COMPONENTS[name] | NOTICES
            apk = folder / (name + ".apk")
            if old and version == 1:
                shutil.copyfile(args.previous / apk.name, apk)
            else:
                build(source, name, files, args.identity, folder, version, extra)
            current[name] = verified_digest(apk, name, version)
            if old and version == 1 and current[name] != old[name]:
                raise ValueError("Previous component changed during copy")
            check_contents(source, apk, files, extra)
        manifest = folder / "components.properties"
        manifest.write_text(properties(versions, current, old), encoding="ascii")
        # Publish the manifest last and never replace an existing APK or pin.
        for filename in outputs:
            os.link(folder / filename, args.output / filename)
        print(manifest.read_text(encoding="ascii"), end="")


if __name__ == "__main__":
    main()
