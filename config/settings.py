"""
Central configuration for gitlab-artifacts-cleaner.

Sensitive values (token, URL) should go in .env (see .env.example).
"""

# ---------------------------------------------------------------------------
# Minimum age (in days) for an artifact to be considered old.
# Artifacts newer than this threshold will be ignored.
# ---------------------------------------------------------------------------
DAYS_THRESHOLD = 14
