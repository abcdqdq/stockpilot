"""Offline checks for portable documentation and the public package's file selection."""
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".py", ".md", ".json", ".xml", ".yaml", ".yml", ".tsx", ".ts", ".css", ".html", ".txt", ".srt", ".cmd"}


def check(root=ROOT):
    from package_project import selected_files
    root = root.resolve()
    paths = selected_files(root)
    names = {p.relative_to(root).as_posix() for p in paths}
    errors, link_count = [], 0
    for path in paths:
        name = path.relative_to(root).as_posix()
        if not path.is_file():
            errors.append(f"Missing required file: {name}")
            continue
        if path.suffix.lower() in {".pem", ".key"} or path.name.startswith(".env"):
            errors.append(f"Private configuration selected: {name}")
        if path.stat().st_size > 20 * 1024 * 1024:
            errors.append(f"Unexpected large public asset: {name}")
        if path.suffix not in TEXT_SUFFIXES:
            continue
        content = path.read_text(encoding="utf-8-sig")
        if re.search(r"[A-Z]:[/\\]+Users[/\\]+[A-Za-z0-9_. -]+|/Users/[A-Za-z0-9_. -]+/", content):
            errors.append(f"Personal absolute path: {name}")
        # Conservative pattern scan, not a substitute for a security audit.
        if re.search(r"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)", content):
            errors.append(f"Possible credential: {name}")
        if re.search(r"[\u3400-\u9fff]", content):
            errors.append(f"Non-English Han text in public file: {name}")
        if path.suffix == ".xml":
            for suite in ET.fromstring(content).iter("testsuite"):
                if suite.get("hostname") not in (None, "local-verification"):
                    errors.append(f"Host identifier in test report: {name}")
        if path.suffix != ".md":
            continue
        # Resolve inline Markdown destinations outside fenced code blocks.
        prose = re.sub(r"```.*?```", "", content, flags=re.S)
        for destination in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", prose):
            destination = destination.strip().split(' "', 1)[0].strip("<>")
            parsed = urlsplit(destination)
            if parsed.scheme or not parsed.path:
                continue
            link_count += 1
            target = (path.parent / unquote(parsed.path)).resolve()
            if not target.is_relative_to(root):
                errors.append(f"Link leaves repository: {name} -> {destination}")
            elif not target.exists():
                errors.append(f"Broken local link: {name} -> {destination}")
            elif target.is_file() and target.relative_to(root).as_posix() not in names:
                errors.append(f"Linked file omitted from archive: {name} -> {destination}")
    if errors:
        raise SystemExit("Repository check failed:\n" + "\n".join(errors))
    result = {"status": "passed", "selected_files": len(paths), "relative_links_checked": link_count}
    print(json.dumps(result))
    return result


if __name__ == "__main__":
    check()
