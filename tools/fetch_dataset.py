from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlretrieve


def load_manifest(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"Manifest missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def verify(manifest: dict, manifest_path: Path) -> int:
    documents = manifest.get("documents", [])
    base = manifest_path.parent
    for document in documents:
        relative = base / document["path"]
        if not relative.exists():
            print(f"MISSING {document['path']}")
            return 1
        content = relative.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        if digest != document["sha256"]:
            print(f"HASH_MISMATCH {document['path']}")
            return 1
        if "size" in document and len(content) != document["size"]:
            print(f"SIZE_MISMATCH {document['path']}")
            return 1
    print("manifest: PASS")
    print(f"{len(documents)} PDF(s) verified")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="data/manifest.json")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)

    if args.verify_only:
        return verify(manifest, manifest_path)

    documents = manifest.get("documents", [])
    if not documents:
        print("fetch: BLOCKED")
        print("No instructor-approved snapshot is declared in data/manifest.json")
        return 2

    for document in documents:
        target = manifest_path.parent / document["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            urlretrieve(document["url"], target)
    print("fetch: PASS")
    return verify(manifest, manifest_path)


if __name__ == "__main__":
    raise SystemExit(main())
