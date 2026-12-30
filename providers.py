"""Package local development payloads, without services, permissions or UI.

Use the host SDK (ANDROID_HOME, build tools on PATH) and the public development
identity. Pass the trusted full APK digest separately. No installation or upload.
"""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from verify_probe import BUILDER, HOST, RUNTIME, identity

NOTICES = {"assets/COMPONENTS.txt", "assets/NOTICE-AAPT2.txt",
           "assets/CODEX-NOTICES.txt", "assets/GIT-COPYING.txt"}
PUBLIC_SIGNER = "b3e4551bee3a815fee6ccde8167b6058df6d8c27d78d7604ea32de6cede1ee9c"


def digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()


def build(source, name, files, key, folder):
    package = f"app.vivy.components.{name}.v1"
    manifest = folder / "AndroidManifest.xml"
    manifest.write_text(f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{package}" android:versionCode="1" android:versionName="1.0.0">
    <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
    <application android:hasCode="false" android:extractNativeLibs="true"
        android:allowBackup="false"/>
</manifest>''', encoding="utf-8")
    sdk = Path(os.environ["ANDROID_HOME"]) / "platforms/android-36/android.jar"
    raw, aligned, signed = (folder / f"{name}{suffix}.apk" for suffix in ("-raw", "-aligned", ""))
    subprocess.run(["aapt2", "link", "-I", sdk, "--manifest", manifest, "-o", raw], check=True)
    with ZipFile(raw, "a") as apk:
        for path in sorted(files):
            info = ZipInfo(path)
            info.compress_type = source.getinfo(path).compress_type
            with source.open(path) as src, apk.open(info, "w") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
    subprocess.run(["zipalign", "-P", "16", "4", raw, aligned], check=True)
    subprocess.run(["apksigner", "sign", "--ks", key, "--ks-key-alias", "vivy",
                    "--ks-pass", "stdin", "--v1-signing-enabled", "false", "--v4-signing-enabled", "false",
                    "--out", signed, aligned], input=b"public-dev\n", check=True)
    subprocess.run(["zipalign", "-c", "-P", "16", "4", signed], check=True)
    if identity(signed, package) != ("1", [PUBLIC_SIGNER]):
        raise ValueError("Unexpected component identity")
    with ZipFile(signed) as apk:
        entries = set(apk.namelist())
        if len(entries) != len(apk.namelist()) or entries != files | {"AndroidManifest.xml", "resources.arsc"}:
            raise ValueError(f"Unexpected archive entries: {entries - files}")
        for path in files:
            with source.open(path) as src, apk.open(path) as dst:
                if not apk.getinfo(path).file_size or digest(src) != digest(dst):
                    raise ValueError("Payload mismatch: " + path)
    return signed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--identity", required=True, type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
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
        artifacts = [build(source, name, files | NOTICES, args.identity, Path(tmp))
                     for name, files in (("builder", BUILDER), ("runtime", RUNTIME))]
        for apk in artifacts:
            out = apk.replace(args.output / apk.name)
            with out.open("rb") as data:
                print(digest(data), out, out.stat().st_size)


if __name__ == "__main__":
    main()
