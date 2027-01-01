from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
from dataclasses import dataclass

MARKER = "<!-- pr-review-agent -->"

_SECRET_RE = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    r"|(?:API_KEY|SECRET_KEY|ACCESS_TOKEN)\s*=\s*['\"][A-Za-z0-9_\-]{12,}['\"]"
)
_SQL_FSTRING_RE = re.compile(r"f['\"](?:SELECT|INSERT|UPDATE|DELETE)\b", re.IGNORECASE)
_RAW_PII_RE = re.compile(
    r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"
    r"|\b[A-Za-z0-9]{2}\.[A-Za-z0-9]{3}\.[A-Za-z0-9]{3}/[A-Za-z0-9]{4}-\d{2}\b"
)


@dataclass(frozen=True)
class Finding:
    severity: str  # "block" | "warn"
    file_path: str
    message: str


def analyze_diff(diff_text: str) -> tuple[list[Finding], int, list[str]]:
    findings: list[Finding] = []
    changed_files: list[str] = []
    current_file = ""
    added_lines = 0

    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            current_file = line.removeprefix("+++ b/").strip()
            if current_file not in changed_files:
                changed_files.append(current_file)
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue

        added_lines += 1
        content = line[1:]
        is_test_or_script = (
            "/tests/" in current_file
            or current_file.startswith("tests/")
            or current_file.startswith(".github/scripts/")
        )

        if not is_test_or_script and _SECRET_RE.search(content):
            findings.append(
                Finding("block", current_file, "Possible hardcoded secret or private key.")
            )
        if (
            not is_test_or_script
            and current_file.endswith(".py")
            and _SQL_FSTRING_RE.search(content)
        ):
            findings.append(
                Finding("block", current_file, "SQL f-string interpolation detected; use params.")
            )
        is_app_src = current_file.startswith("services/api/app/") or current_file.startswith(
            "apps/web/src/"
        )
        if not is_test_or_script and is_app_src and _RAW_PII_RE.search(content):
            findings.append(
                Finding("warn", current_file, "Formatted CPF/CNPJ literal in application source.")
            )

    app_changed = any(
        f.startswith("services/api/app/") or f.startswith("apps/web/src/") for f in changed_files
    )
    tests_changed = any("/tests/" in f or f.startswith("tests/") for f in changed_files)
    if app_changed and not tests_changed:
        findings.append(
            Finding("warn", "tests/", "Application source changed without test updates.")
        )

    if added_lines > 500:
        findings.append(
            Finding("warn", "PR", f"Large diff ({added_lines} added lines); consider splitting.")
        )

    return findings, added_lines, changed_files


def format_comment(findings: list[Finding], added_lines: int, changed_files: list[str]) -> str:
    blocks = [f for f in findings if f.severity == "block"]
    warns = [f for f in findings if f.severity == "warn"]
    status = "BLOCKED" if blocks else ("PASS WITH NOTES" if warns else "PASS")

    lines = [
        MARKER,
        f"### Automated PR Review: `{status}`",
        f"- Files changed: `{len(changed_files)}` | Added lines: `{added_lines}`",
        "",
    ]
    if not findings:
        lines.append("No security, SQL-injection, PII, or test-coverage issues detected.")
    else:
        for item in blocks:
            lines.append(f"- **[BLOCK]** `{item.file_path}`: {item.message}")
        for item in warns:
            lines.append(f"- **[WARN]** `{item.file_path}`: {item.message}")
    return "\n".join(lines)


def _upsert_pr_comment(repo: str, pr_number: str, token: str, body: str) -> None:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "credit-policy-pr-reviewer",
    }
    list_url = f"https://api.github.com/repos/{repo}/issues/{pr_number}/comments"
    req = urllib.request.Request(list_url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=15) as resp:
        comments = json.loads(resp.read().decode("utf-8"))

    existing_id = next(
        (c["id"] for c in comments if MARKER in str(c.get("body", ""))),
        None,
    )
    payload = json.dumps({"body": body}).encode("utf-8")
    if existing_id is not None:
        url = f"https://api.github.com/repos/{repo}/issues/comments/{existing_id}"
        method = "PATCH"
    else:
        url = list_url
        method = "POST"

    post_req = urllib.request.Request(url, data=payload, headers=headers, method=method)
    with urllib.request.urlopen(post_req, timeout=15):
        pass


def main() -> int:
    base_ref = os.environ.get("GITHUB_BASE_REF", "main")
    diff = subprocess.check_output(
        ["git", "diff", "--unified=0", f"origin/{base_ref}...HEAD"],
        text=True,
    )
    findings, added_lines, changed_files = analyze_diff(diff)
    comment = format_comment(findings, added_lines, changed_files)
    print(comment)

    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    pr_number = os.environ.get("PR_NUMBER")
    if token and repo and pr_number:
        _upsert_pr_comment(repo, pr_number, token, comment)

    has_blocks = any(f.severity == "block" for f in findings)
    return 1 if has_blocks else 0


if __name__ == "__main__":
    sys.exit(main())
