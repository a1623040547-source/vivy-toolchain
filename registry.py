"""Replay the Android registry supplement against a trusted offline port checkout."""
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tomllib

HERE = Path(__file__).resolve().parent
OPENSSL = "openssl-src-300.6.1+3.6.3"
COOKIE = "cookie-factory-0.3.3"
NESTED = {"tree-sitter-0.25.10": ["src/unicode/LICENSE"],
          "crc-catalog-2.4.0": ["LICENSES/MIT.txt", "LICENSES/Apache-2.0.txt"],
          OPENSSL: ["LICENSE-MIT", "LICENSE-APACHE", "openssl/LICENSE.txt"]}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def graph(root, edges):
    lines = subprocess.check_output(
        ["cargo", "+stable", "tree", "--offline", "--locked", "--target",
         "aarch64-linux-android", "-p", "codex-app-server", "--prefix", "none", "-e", edges],
        cwd=root / "local/codex-rs", text=True)
    return {n + "-" + v for n, v in re.findall(r"^(\S+) v(\S+)", lines, re.M)}


def evidence(root):
    lock = (root / "upstream/codex-rs/Cargo.lock").read_bytes()
    require(hashlib.sha256(lock).hexdigest() == "3ea6b7641f76437f0784816cf9de028e7aa232558b0ff41af36521382eaeadb1", "Unexpected lock")
    pins = {p["name"] + "-" + p["version"]: p["checksum"]
            for p in tomllib.loads(lock.decode())["package"] if "checksum" in p}
    all_edges = graph(root, "normal,build")
    normal = graph(root, "normal,no-proc-macro")
    cached = (root / "codex-app-server.tree").read_text()
    original = {n + "-" + v for n, v in re.findall(r"^(\S+) v(\S+)", cached, re.M)}
    require(all_edges == original | {OPENSSL} and normal <= all_edges, "Recheck dependency graph")
    with (HERE / "registry-review.tsv").open() as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    require(len({r["package"] for r in rows}) == len(rows) == 75, "Review set changed")
    rows.append(dict(package=OPENSSL, declared="MIT/Apache-2.0", crate_sha256=pins[OPENSSL],
                     upstream_revision="64c38cc48205400720199476aff8a780f98d167d"))
    lines = ["Android runtime registry sources (including build tools)",
             "Source: https://static.crates.io/crates/{name}/{name}-{version}.crate",
             "Scope follows Cargo edges, not proof of binary linkage.",
             "Apache-2.0 terms are in CODEX-NOTICES.txt.", ""]
    notices = []
    for row in rows:
        key = row["package"]
        path = root / "archives" / (key + ".crate")
        require(key in all_edges and hashlib.sha256(path.read_bytes()).hexdigest()
                == pins[key] == row["crate_sha256"], key)
        with tarfile.open(path, "r:gz") as archive:
            def read(rel):
                return archive.extractfile(key + "/" + rel).read().decode()
            meta = tomllib.loads(read("Cargo.toml"))["package"]
            require(meta["name"] + "-" + meta["version"] == key and
                    meta["license"] == row["declared"], key)
            if row["upstream_revision"] != "-":
                require(json.loads(read(".cargo_vcs_info.json"))["git"]["sha1"]
                        == row["upstream_revision"], key)
            for member in archive:
                if member.isfile() and re.match(r"(?i)^notice(?:[._-]|$)", Path(member.name).name):
                    raise ValueError("Review new attribution: " + member.name)
            for rel in NESTED.get(key, []):
                notices.extend([key + "/" + rel, read(rel).strip(), ""])
        scope = "normal" if key in normal else "build-or-macro"
        selected = "Apache-2.0" if "Apache" in meta["license"] else meta["license"]
        lines.append(f"{key} {selected} {scope} sha256={pins[key]}")
        if key == COOKIE:
            url = meta["repository"] + "/blob/" + row["upstream_revision"] + "/LICENSES/MIT.txt"
            notices.extend([key, url, (HERE / "cookie-factory-MIT.txt").read_text().strip(), ""])
    return "\n".join(lines + [""] + notices).encode()


if __name__ == "__main__":
    sys.stdout.buffer.write(evidence(Path(sys.argv[1]).resolve()))
