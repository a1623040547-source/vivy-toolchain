"""Print host pins for independently signed local Android test components only."""
import argparse
from pathlib import Path
from zipfile import ZipFile
from providers import COMPONENTS, PUBLIC_SIGNER, digest, identity, package_id, properties


def pin(apk, role, revision, cert):
    if cert == PUBLIC_SIGNER or identity(apk, package_id(role, revision)) != (str(revision), [cert]):
        raise ValueError("Unexpected provider certificate, package or version")
    with ZipFile(apk) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or any(n.endswith(".dex") for n in names):
            raise ValueError("Ambiguous provider or executable bytecode")
        if any(not z.getinfo(n).file_size for n in COMPONENTS[role]):
            raise ValueError("Empty payload")
    with apk.open("rb") as stream:
        return f"{apk.stat().st_size}:{cert}:{digest(stream)}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--previous", type=Path)
    for role in COMPONENTS:
        p.add_argument("--" + role, type=int, choices=(1, 2), default=1)
        p.add_argument("--" + role + "-cert", required=True)
    a = p.parse_args()
    versions = {role: getattr(a, role) for role in COMPONENTS}
    current, old = {}, {}
    for role, revision in versions.items():
        file = role + ".apk"
        cert = getattr(a, role + "_cert")
        current[role] = pin(a.directory / file, role, revision, cert)
        if revision == 2 and a.previous:
            old[role] = pin(a.previous / file, role, 1, cert)
    print("localTrial=true")
    print(properties(versions, current, old), end="")


if __name__ == "__main__":
    main()
