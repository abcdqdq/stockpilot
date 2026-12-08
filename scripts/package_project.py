"""Build identical portable source/results and GitHub archives from an explicit allowlist."""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = ["app", "scripts", "tests", "docs", "reports", "frontend/src", ".github"]
FILES = ["README.md", "VALIDATION.md", "NOTICE.md", "requirements.txt", "requirements-lock.txt",
         "Dockerfile", "compose.yaml", ".gitignore", ".gitattributes", ".dockerignore",
         "Start StockPilot.cmd", "frontend/package.json", "frontend/package-lock.json",
         "frontend/tsconfig.json", "frontend/vite.config.ts", "frontend/index.html"]


def selected_files(root=ROOT):
    selected = [root / name for name in FILES]
    for directory in DIRECTORIES:
        selected.extend(p for p in (root / directory).rglob("*")
                        if p.is_file() and not any(part in {"__pycache__", ".pytest_cache", "node_modules"}
                                                  for part in p.relative_to(root).parts)
                        and p.suffix not in {".pyc", ".log", ".zip", ".tsbuildinfo"})
    return sorted(set(selected))


def package(root=ROOT):
    from check_repository import check
    check(root)
    selected = selected_files(root)
    manifest = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in selected}
    destination = root / "StockPilot-source-and-results.zip"
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in selected:
            archive.write(path, "stockpilot/" + path.relative_to(root).as_posix())
        archive.writestr("stockpilot/RELEASE-MANIFEST.json", json.dumps(manifest, indent=2))
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        for name, expected in manifest.items():
            assert hashlib.sha256(archive.read("stockpilot/" + name)).hexdigest() == expected, name
    github = root / "StockPilot-GitHub.zip"
    shutil.copy2(destination, github)
    result = {"archives": [destination.name, github.name], "files": len(selected),
              "bytes": destination.stat().st_size,
              "sha256": hashlib.sha256(destination.read_bytes()).hexdigest()}
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    package()
