"""Build the release zip from a clean tree and refuse to ship anything that shouldn't be in it.

    python release.py            -> dist/pricepilot-<VERSION>.zip

Checks: one version everywhere (VERSION, manifest.json, package.json, package-lock.json, agent,
API); no caches/compiled files, node_modules, databases, backups, sessions or dumped pages."""
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXCLUDE = re.compile(r"(^|/)(__pycache__|\.pytest_cache|node_modules|\.venv|venv|dist|pages)(/|$)"
                     r"|\.py[cod]$|\.db$|\.db-(wal|shm)$|\.db\.bak-|(^|/)session\.json$|(^|/)\.env$"
                     r"|validation/report\.(json|md)$"
                     r"|(^|/)(\.pricepilot|amazon-profile)(/|$)|storage_state[^/]*\.json$|(^|/)agent\.log")


def versions() -> dict[str, str]:
    agent = (ROOT / "backend/agent/pricepilot_agent.py").read_text(encoding="utf-8")
    api = (ROOT / "backend/app/__init__.py").read_text(encoding="utf-8")
    lock = json.loads((ROOT / "extension/package-lock.json").read_text(encoding="utf-8"))
    return {
        "VERSION": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
        "manifest.json": json.loads((ROOT / "extension/manifest.json").read_text(encoding="utf-8"))["version"],
        "package.json": json.loads((ROOT / "extension/package.json").read_text(encoding="utf-8"))["version"],
        "package-lock.json": lock["version"],
        "agent": re.search(r'AGENT_VERSION = "([^"]+)"', agent).group(1),
        "api": re.search(r'__version__ = "([^"]+)"', api).group(1),
    }


def files() -> list[Path]:
    out = []
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT).as_posix()
        if p.is_file() and not EXCLUDE.search(rel):
            out.append(p)
    return out


def main() -> int:
    v = versions()
    if len(set(v.values())) != 1:
        print("version mismatch:", v)
        return 1
    version = v["VERSION"]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if version not in readme.split("\n", 30)[0:30].__str__():
        print(f"README.md does not mention {version} near the top: update the status section first")
        return 1
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    zpath = dist / f"pricepilot-{version}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files():
            z.write(f, f"pricepilot/{f.relative_to(ROOT).as_posix()}")
    with zipfile.ZipFile(zpath) as z:
        bad = [n for n in z.namelist() if EXCLUDE.search(n.removeprefix("pricepilot/"))]
        names = z.namelist()
    if bad:
        print("refusing: unwanted files in zip:", bad[:10])
        zpath.unlink()
        return 1
    print(f"{zpath.name}: {len(names)} files, version {version}, no caches/databases/sessions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
