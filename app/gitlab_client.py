"""Shared GitLab API client for authentication, pagination, and common operations."""

import os
import sys
import time
from typing import Any, Dict, List, Optional
from datetime import datetime

import requests
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

GITLAB_BASE_URL = os.getenv("GITLAB_BASE_URL", "https://gitlab.com").rstrip("/")
GITLAB_API_URL = f"{GITLAB_BASE_URL}/api/v4"
GITLAB_TOKEN = os.getenv("GITLAB_TOKEN")


def get_headers() -> Dict[str, str]:
    """Return authentication headers for GitLab API."""
    if not GITLAB_TOKEN:
        print(
            "ERROR: GITLAB_TOKEN must be set in .env or as an environment variable.",
            file=sys.stderr,
        )
        sys.exit(2)
    return {"PRIVATE-TOKEN": GITLAB_TOKEN}


def get_next_page(resp: requests.Response) -> Optional[str]:
    """Extract the next page number from GitLab pagination headers."""
    nxt = resp.headers.get("X-Next-Page")
    return nxt if nxt else None


def paginated_get(
    session: requests.Session,
    url: str,
    params: Optional[Dict[str, Any]] = None,
    per_page: int = 100,
) -> List[Dict[str, Any]]:
    """Fetch all pages of a paginated GitLab API endpoint."""
    results: List[Dict[str, Any]] = []
    page = "1"
    headers = get_headers()
    params = dict(params or {})
    params["per_page"] = per_page

    while page:
        params["page"] = page
        resp = session.get(url, headers=headers, params=params, timeout=30)

        if resp.status_code == 429:
            retry_after = int(resp.headers.get("Retry-After", "2"))
            time.sleep(retry_after)
            continue

        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list):
            results.extend(data)
        else:
            results.append(data)

        page = get_next_page(resp)

    return results


def resolve_group_id(session: requests.Session, group_path: str) -> int:
    """Resolve a group path to its numeric ID."""
    url = f"{GITLAB_API_URL}/groups/{requests.utils.quote(group_path, safe='')}"
    resp = session.get(url, headers=get_headers(), timeout=30)
    resp.raise_for_status()
    return int(resp.json()["id"])


def parse_gitlab_datetime(s: Optional[str]) -> Optional[datetime]:
    """Parse a GitLab ISO 8601 datetime string."""
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def format_size(size: Optional[int]) -> str:
    """Format a byte size into a human-readable string."""
    if size is None:
        return "N/A"
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    elif size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    else:
        return f"{size / (1024 * 1024 * 1024):.1f} GB"
