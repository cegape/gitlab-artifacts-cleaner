#!/usr/bin/env python3
"""Export all subgroup URLs of a GitLab group to a text file."""

import sys
import argparse
from typing import Any, Dict, List
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.gitlab_client import (
    GITLAB_BASE_URL, GITLAB_API_URL,
    paginated_get, resolve_group_id,
)


def fetch_descendant_subgroups(session: requests.Session, group_id: int) -> List[Dict[str, Any]]:
    """Fetch all descendant subgroups of a group."""
    url = f"{GITLAB_API_URL}/groups/{group_id}/descendant_groups"
    params = {"order_by": "path", "sort": "asc"}
    return paginated_get(session, url, params=params)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export all subgroup URLs of a GitLab group to a text file."
    )
    parser.add_argument("--group", required=True, help="Parent group path (e.g. my-org)")
    parser.add_argument("--out", default="output/subgroup_urls.txt", help="Output file (default: output/subgroup_urls.txt)")
    parser.add_argument("--include-parent", action="store_true", help="Include the parent group in the output")
    args = parser.parse_args()

    # Ensure output directory exists
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    urls: List[str] = []

    print(f"Fetching subgroups of '{args.group}'...")

    with requests.Session() as session:
        try:
            group_id = resolve_group_id(session, args.group)
            print(f"Group '{args.group}' found (id={group_id})")
        except requests.HTTPError as e:
            print(f"Cannot find group '{args.group}': {e}", file=sys.stderr)
            return 1

        if args.include_parent:
            parent_url = f"{GITLAB_BASE_URL}/{args.group}"
            urls.append(parent_url)
            print(f"  {parent_url} (parent)")

        try:
            subgroups = fetch_descendant_subgroups(session, group_id)
        except requests.HTTPError as e:
            print(f"Error fetching subgroups: {e}", file=sys.stderr)
            return 1

        print(f"Found {len(subgroups)} subgroup(s)")
        print("-" * 60)

        for sg in subgroups:
            full_path = sg.get("full_path", "")
            web_url = sg.get("web_url") or f"{GITLAB_BASE_URL}/{full_path}"
            urls.append(web_url)
            print(f"  {web_url}")

    with open(out_path, "w", encoding="utf-8") as f:
        for url in urls:
            f.write(url + "\n")

    print("-" * 60)
    print(f"{len(urls)} URL(s) written to '{args.out}'")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
