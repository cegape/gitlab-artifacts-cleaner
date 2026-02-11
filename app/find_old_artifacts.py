#!/usr/bin/env python3
"""Scan all projects in a GitLab group and export old CI/CD artifacts to JSON."""

import sys
import json
import argparse
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.gitlab_client import (
    GITLAB_BASE_URL, GITLAB_API_URL,
    get_headers, paginated_get, resolve_group_id,
    parse_gitlab_datetime, format_size,
)
from config.settings import DAYS_THRESHOLD


def fetch_group_projects(
    session: requests.Session, group_id: int, include_subgroups: bool
) -> List[Dict[str, Any]]:
    """Fetch all projects in a group."""
    url = f"{GITLAB_API_URL}/groups/{group_id}/projects"
    params = {
        "include_subgroups": "true" if include_subgroups else "false",
        "archived": "false",
        "simple": "true",
        "order_by": "path",
        "sort": "asc",
    }
    return paginated_get(session, url, params=params)


def fetch_project_jobs(session: requests.Session, project_id: int) -> List[Dict[str, Any]]:
    """Fetch all jobs for a project."""
    url = f"{GITLAB_API_URL}/projects/{project_id}/jobs"
    params = {
        "scope": [
            "success", "failed", "canceled", "skipped",
            "manual", "running", "pending", "created",
        ]
    }
    return paginated_get(session, url, params=params)


def job_has_artifacts(job: Dict[str, Any]) -> bool:
    """Check if a job has any artifacts."""
    af = job.get("artifacts_file") or {}
    return bool(af.get("filename")) or bool(job.get("artifacts"))


def get_job_timestamp(job: Dict[str, Any]) -> Optional[datetime]:
    """Get the relevant timestamp for a job (finished_at or created_at)."""
    return parse_gitlab_datetime(job.get("finished_at")) or parse_gitlab_datetime(job.get("created_at"))


def build_artifact_record(group_path: str, project: Dict[str, Any], job: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Build detailed artifact records from a job."""
    records: List[Dict[str, Any]] = []
    project_id = project["id"]
    job_id = job["id"]
    download_url = f"{GITLAB_BASE_URL}/api/v4/projects/{project_id}/jobs/{job_id}/artifacts"

    base_record = {
        "group": group_path,
        "project_id": project_id,
        "project_path": project.get("path_with_namespace"),
        "job_id": job_id,
        "job_name": job.get("name"),
        "job_status": job.get("status"),
        "pipeline_id": (job.get("pipeline") or {}).get("id"),
        "ref": job.get("ref"),
        "created_at": job.get("created_at"),
        "finished_at": job.get("finished_at"),
        "artifact_download_url": download_url,
        "job_web_url": job.get("web_url"),
    }

    artifacts_list = job.get("artifacts") or []
    if artifacts_list:
        for a in artifacts_list:
            rec = {**base_record}
            rec["artifact_filename"] = a.get("filename")
            rec["artifact_size"] = a.get("size")
            rec["artifact_format"] = a.get("file_format")
            rec["artifact_type"] = a.get("file_type")
            records.append(rec)
        return records

    af = job.get("artifacts_file") or {}
    rec = {**base_record}
    rec["artifact_filename"] = af.get("filename")
    rec["artifact_size"] = af.get("size")
    records.append(rec)
    return records


def print_artifact(record: Dict[str, Any], num: int) -> None:
    """Print a single artifact entry."""
    job_name = record.get("job_name", "unknown")
    job_id = record.get("job_id", "?")
    filename = record.get("artifact_filename", "N/A")
    size = format_size(record.get("artifact_size"))
    created = record.get("created_at", "N/A")
    if created and len(created) > 10:
        created = created[:10]
    print(f"  [{num:4d}] {filename} ({size}) - job: {job_name} (#{job_id}) - {created}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scan a GitLab group and export old CI/CD artifacts to JSON."
    )
    parser.add_argument("--group", required=True, help="Group path (e.g. my-org or parent/my-org)")
    parser.add_argument("--include-subgroups", action="store_true", help="Include subgroup projects")
    parser.add_argument("--days", type=int, default=DAYS_THRESHOLD, help=f"Min artifact age in days (default: {DAYS_THRESHOLD})")
    parser.add_argument("--quiet", "-q", action="store_true", help="Suppress real-time output")
    args = parser.parse_args()

    threshold = datetime.now(timezone.utc) - timedelta(days=args.days)
    verbose = not args.quiet

    output_dir = Path(__file__).parent.parent / "output"
    output_dir.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output_file = output_dir / f"find_old_artifacts_{timestamp}.json"

    all_records: List[Dict[str, Any]] = []
    artifact_count = 0
    total_size = 0

    if verbose:
        print(f"Scanning artifacts older than {args.days} days in group '{args.group}'...")
        print(f"   Threshold date: {threshold.strftime('%Y-%m-%d %H:%M:%S')} UTC")
        print("-" * 80)

    with requests.Session() as session:
        group_id = resolve_group_id(session, args.group)
        if verbose:
            print(f"Group '{args.group}' resolved (id={group_id})")

        projects = fetch_group_projects(session, group_id, args.include_subgroups)
        if verbose:
            print(f"Found {len(projects)} projects to scan")
            print("-" * 80)

        for idx, p in enumerate(projects, 1):
            pid = p["id"]
            proj_path = p.get("path_with_namespace")

            if verbose:
                print(f"\n[{idx}/{len(projects)}] Scanning: {proj_path}")

            try:
                jobs = fetch_project_jobs(session, pid)
            except requests.HTTPError as e:
                print(f"  Cannot read jobs for {proj_path} (id={pid}): {e}", file=sys.stderr)
                continue

            project_artifacts = 0
            project_size = 0

            for j in jobs:
                if not job_has_artifacts(j):
                    continue
                jt = get_job_timestamp(j)
                if not jt or jt >= threshold:
                    continue

                records = build_artifact_record(args.group, p, j)
                for rec in records:
                    artifact_count += 1
                    project_artifacts += 1
                    size = rec.get("artifact_size") or 0
                    total_size += size
                    project_size += size
                    if verbose:
                        print_artifact(rec, artifact_count)
                all_records.extend(records)

            if verbose and project_artifacts > 0:
                print(f"  -> {project_artifacts} old artifact(s) ({format_size(project_size)})")

    # Export to JSON
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(all_records, f, ensure_ascii=False, indent=2)

    if verbose:
        print("\n" + "=" * 80)
        print("SUMMARY")
        print(f"   Total old artifacts found: {artifact_count}")
        print(f"   Total size: {format_size(total_size)}")
        print(f"   Exported to: {output_file}")
        print("=" * 80)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
