"""Public GitHub REST API verifier for roadmap milestone projects."""

from __future__ import annotations

import os
import re
from typing import Tuple
from urllib.parse import urlparse

import httpx

GITHUB_REPO_PATH_RE = re.compile(r"^/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(?:/.*)?$")


def parse_github_repo_url(repo_url: str) -> Tuple[str, str, str]:
    """
    Validate and normalize a GitHub repository URL into `(owner, repo, canonical_url)`.
    Raises ValueError for invalid or non-GitHub URLs.
    """
    raw = (repo_url or "").strip()
    if not raw:
        raise ValueError("Please enter a GitHub repository URL.")
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"

    parsed = urlparse(raw)
    host = (parsed.netloc or "").lower()
    if host not in ("github.com", "www.github.com"):
        raise ValueError("Only public github.com repository URLs are supported (e.g., https://github.com/user/repo).")

    match = GITHUB_REPO_PATH_RE.match(parsed.path or "")
    if not match:
        raise ValueError("Invalid GitHub repository URL. Expected format: https://github.com/<owner>/<repo>.")

    owner = match.group(1)
    repo = match.group(2)
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not owner or not repo:
        raise ValueError("Invalid GitHub repository URL. Owner and repository name are required.")

    canonical_url = f"https://github.com/{owner}/{repo}"
    return owner, repo, canonical_url


def verify_github_repository(repo_url: str) -> dict:
    """
    Query the public GitHub REST API to verify repository existence,
    programming languages, and README documentation.
    """
    owner, repo, canonical_url = parse_github_repo_url(repo_url)
    full_name = f"{owner}/{repo}"

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "SkillPath-AI-Project-Verifier/1.0",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    api_base = f"https://api.github.com/repos/{owner}/{repo}"
    try:
        with httpx.Client(timeout=8.0, follow_redirects=True, headers=headers) as client:
            repo_resp = client.get(api_base)
            if repo_resp.status_code == 404:
                return {
                    "repo_url": canonical_url,
                    "repo_full_name": full_name,
                    "repo_exists": False,
                    "detected_languages": [],
                    "has_readme": False,
                    "is_verified": False,
                    "status_label": "not_found",
                    "message": f"Repository '{full_name}' was not found or is private on GitHub.",
                }
            if repo_resp.status_code in (403, 429):
                raise RuntimeError("GitHub API rate limit reached. Please retry shortly or configure GITHUB_TOKEN.")
            if repo_resp.status_code >= 400:
                raise RuntimeError(f"GitHub API error (HTTP {repo_resp.status_code}) while checking repository.")

            repo_data = repo_resp.json()

            lang_resp = client.get(f"{api_base}/languages")
            detected_languages = []
            if lang_resp.status_code == 200:
                lang_map = lang_resp.json() or {}
                detected_languages = [
                    lang for lang, _bytes in sorted(lang_map.items(), key=lambda kv: -kv[1])
                ]
            if not detected_languages and repo_data.get("language"):
                detected_languages = [repo_data["language"]]

            readme_resp = client.get(f"{api_base}/readme")
            has_readme = readme_resp.status_code == 200
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Could not reach GitHub REST API: {exc}") from exc

    is_verified = bool(has_readme)
    message = (
        f"Verified {full_name} via GitHub API ({', '.join(detected_languages) or 'Language detected'}; README present)."
        if is_verified
        else f"Repository {full_name} exists ({', '.join(detected_languages) or 'no language detected'}), but no README file was found."
    )
    return {
        "repo_url": repo_data.get("html_url") or canonical_url,
        "repo_full_name": repo_data.get("full_name") or full_name,
        "repo_exists": True,
        "detected_languages": detected_languages,
        "has_readme": has_readme,
        "is_verified": is_verified,
        "status_label": "verified" if is_verified else "missing_readme",
        "message": message,
    }
