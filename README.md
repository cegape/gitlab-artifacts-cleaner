# GitLab Artifacts Cleaner

A Python CLI tool to **find and delete old CI/CD job artifacts** across all projects in a GitLab group. Helps free up storage by cleaning up artifacts that are no longer needed.

## Features

- **Scan entire groups** — Find all old artifacts across every project in a GitLab group
- **Subgroup support** — Optionally include all subgroup projects
- **Configurable age threshold** — Only target artifacts older than N days (default: 14)
- **Two-step workflow** — First scan (read-only), then delete (with confirmation)
- **JSON export** — Scan results exported to timestamped JSON for audit trails
- **Subgroup URL export** — Utility script to export all subgroup URLs
- **Rate limiting** — Automatic retry on GitLab API rate limits (429)
- **Pagination** — Handles large groups with many projects and jobs

## Project Structure

```
gitlab-artifacts-cleaner/
├── app/
│   ├── gitlab_client.py           # Shared GitLab API client
│   ├── find_old_artifacts.py      # Scan & export old artifacts to JSON
│   ├── clean_old_artifacts.py     # Delete artifacts from JSON report
│   └── export_subgroup_urls.py    # Export subgroup URLs to text file
├── config/
│   └── settings.py                # Configurable settings
├── output/                        # Generated files (gitignored)
├── .env.example                   # Environment variables template
├── requirements.txt
├── LICENSE
└── README.md
```

## Prerequisites

- Python 3.8+
- A GitLab instance (gitlab.com or self-hosted)
- A GitLab Personal Access Token with `read_api` + `api` scopes

## Installation

```bash
git clone https://github.com/cegape/gitlab-artifacts-cleaner.git
cd gitlab-artifacts-cleaner
pip install -r requirements.txt
```

## Configuration

### 1. Environment variables

```bash
cp .env.example .env
```

Edit `.env`:

```ini
GITLAB_BASE_URL=https://gitlab.com
GITLAB_TOKEN=your-personal-access-token
```

### 2. Settings

Edit `config/settings.py` to change the default age threshold:

```python
DAYS_THRESHOLD = 14  # artifacts older than 14 days
```

## Usage

### Step 1 — Find old artifacts

Scan all projects in a group and export old artifacts to JSON (read-only):

```bash
python app/find_old_artifacts.py --group my-org
```

With subgroups:

```bash
python app/find_old_artifacts.py --group my-org --include-subgroups
```

Custom age threshold:

```bash
python app/find_old_artifacts.py --group my-org --days 30
```

Generates: `output/find_old_artifacts_YYYY-MM-DD_HH-MM-SS.json`

### Step 2 — Delete old artifacts

Pass the JSON file from Step 1 to delete the artifacts. You will be prompted to type `YES` before any deletion:

```bash
python app/clean_old_artifacts.py output/find_old_artifacts_2026-02-11_14-30-00.json
```

### Export subgroup URLs

Utility to export all subgroup URLs of a group:

```bash
python app/export_subgroup_urls.py --group my-org
python app/export_subgroup_urls.py --group my-org --include-parent
```

## CLI Reference

### `find_old_artifacts.py`

| Flag | Description |
|------|-------------|
| `--group` | **(required)** GitLab group path |
| `--include-subgroups` | Include projects from subgroups |
| `--days N` | Minimum artifact age in days (default: 14) |
| `--quiet` / `-q` | Suppress real-time output |

### `clean_old_artifacts.py`

| Argument | Description |
|----------|-------------|
| `json_file` | **(required)** Path to JSON file from `find_old_artifacts.py` |

### `export_subgroup_urls.py`

| Flag | Description |
|------|-------------|
| `--group` | **(required)** Parent group path |
| `--include-parent` | Include the parent group in the output |
| `--out FILE` | Output file (default: `output/subgroup_urls.txt`) |

## Safety

| Guard | Description |
|-------|-------------|
| Two-step workflow | `find_old_artifacts.py` is read-only; `clean_old_artifacts.py` requires explicit `YES` confirmation |
| Age threshold | Only artifacts older than the configured threshold are targeted |
| Audit trail | Scan results are saved as timestamped JSON files in `output/` |
| Rate limit handling | Automatic retry with backoff on API 429 responses |

## License

This project is licensed under the [MIT License](LICENSE).
