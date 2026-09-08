"""Check recorded derived-file hashes without accessing the upstream repository."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    manifest = json.loads((ROOT / "docs/upstream-manifest.json").read_text(encoding="utf-8"))
    for record in manifest["targets"]:
        path = ROOT / record["path"]
        data = path.read_bytes()
        if record.get("text", True):
            data = data.replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise SystemExit(f"FAIL provenance target hash: {record['path']}")
    print(f"PASS provenance targets={len(manifest['targets'])}")


if __name__ == "__main__":
    main()
