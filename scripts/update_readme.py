#!/usr/bin/env python3
"""Fetch all public repositories for a GitHub user and update README.md."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
README_PATH = ROOT_DIR / "README.md"
START_MARKER = "<!-- REPOS:START -->"
END_MARKER = "<!-- REPOS:END -->"


def fetch_public_repos(username: str, token: str | None = None) -> list[dict[str, Any]]:
    url = f"https://api.github.com/users/{username}/repos?type=owner&sort=updated&per_page=100"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{username}-profile-readme-updater",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        repos = json.loads(resp.read().decode("utf-8"))

    filtered = [
        r
        for r in repos
        if not r.get("fork")
        and not r.get("archived")
        and r.get("name", "").lower() != username.lower()
    ]
    filtered.sort(key=lambda r: r.get("pushed_at") or r.get("updated_at") or "", reverse=True)
    return filtered


def build_table(repos: list[dict[str, Any]]) -> str:
    if not repos:
        return "_No public repositories found._"

    lines = [
        "| Repository | Description | Language | Last Updated |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for r in repos:
        name = r["name"]
        html_url = r["html_url"]
        desc = (r.get("description") or "—").replace("|", "\\|").strip()
        lang = r.get("language") or "—"
        updated = (r.get("pushed_at") or r.get("updated_at") or "")[:10]
        lines.append(f"| [**{name}**]({html_url}) | {desc} | `{lang}` | {updated} |")

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines.append("")
    lines.append(f"<sub>Total public projects: **{len(repos)}** · Last synced: {ts}</sub>")
    return "\n".join(lines)


def inject_table(readme_text: str, table_md: str) -> str:
    pattern = re.compile(
        rf"({re.escape(START_MARKER)})(.*?)({re.escape(END_MARKER)})",
        flags=re.DOTALL,
    )
    if not pattern.search(readme_text):
        raise RuntimeError(f"Markers {START_MARKER} / {END_MARKER} not found in README.md")
    return pattern.sub(rf"\1\n{table_md}\n\3", readme_text, count=1)


def main() -> int:
    username = os.environ.get("GITHUB_USER", "omryild55").strip()
    token = os.environ.get("GITHUB_TOKEN") or None
    repos = fetch_public_repos(username, token)
    table_md = build_table(repos)

    original = README_PATH.read_text(encoding="utf-8")
    updated = inject_table(original, table_md)
    if updated != original:
        README_PATH.write_text(updated, encoding="utf-8")
        print(f"Updated README.md with {len(repos)} public repositories.")
    else:
        print("README.md is already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
