"""Scan local files without printing matched values."""
import ipaddress
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
RULES = {
    "url": r"(?:https?|ftp|ssh|wss?)://|www\.",
    "email": r"[\w.+-]+@[\w.-]+\.[a-z]{2,}",
    "key": r"-----BEGIN [\w ]*PRIVATE KEY-----",
    "token": r"(?:ntn_|secret_|gh[pousr]_|github_pat_|sk-|xox[baprs]-|AKIA)[\w-]{12,}",
    "opaque": r"[a-z0-9_+/=-]{40,}",
    "id": r"\b[a-f0-9]{8}-?(?:[a-f0-9]{4}-?){3}[a-f0-9]{12}\b",
    "assignment": r"""(?:password|token|api_key|secret)['"]?\s*[:=]\s*['"]?[a-z0-9_-]{12,}""",
    "bearer": r"Bearer\s+[a-z0-9._-]{10,}",
}


def findings(line):
    line = unicodedata.normalize("NFKC", line)
    for kind, rule in RULES.items():
        if re.search(rule, line, re.I):
            yield kind
    for part in re.findall(r"(?:\d{1,3}\.){3}\d{1,3}|[a-fA-F0-9:]*:[a-fA-F0-9:]+", line):
        try:
            ipaddress.ip_address(part)
        except ValueError:
            continue
        yield "ip"


def scan():
    count = 0
    for path in ROOT.rglob("*"):
        name = path.relative_to(ROOT)
        if name.parts[0] == ".git":
            continue
        for kind in findings(str(name)):
            yield f"path #{count} {kind}"
        if path.is_symlink():
            yield f"link #{count}"
        elif path.is_file():
            count += 1
            try:
                lines = path.read_text(encoding="utf8").splitlines()
            except UnicodeError:
                yield f"binary #{count}"
                continue
            for n, line in enumerate(lines, 1):
                for kind in findings(line):
                    yield f"file #{count} line {n} {kind}"
    print(f"files checked = {count}")


if __name__ == "__main__":
    issues = list(scan())
    for issue in issues:
        print(issue)
    print(f"findings = {len(issues)}")
    sys.exit(bool(issues))
