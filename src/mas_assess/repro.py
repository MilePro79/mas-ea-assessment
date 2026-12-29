"""Reproducibility helpers: code state (git), checksums and package versions.

Stage E4: a run must be repeatable and traceable. Everything that can change
the result is logged in the run folder.
"""

import hashlib
import subprocess
from importlib.metadata import PackageNotFoundError, version

from mas_assess.loader import PROJECT_ROOT, input_path
from mas_assess.prompt_builder import PROMPTS_DIR

# Folders whose content changes the prompt or the processing of the answer.
# Uncommitted changes here stop a run (unless --allow-dirty is given).
WATCHED_DIRS = ["src", "prompts", "schemas", "config"]

PACKAGES = ["agent-framework-core", "agent-framework-gemini", "google-genai"]


class DirtyWorkingTreeError(Exception):
    """Raised when watched folders contain uncommitted changes."""

    def __init__(self, changed_files):
        self.changed_files = changed_files
        super().__init__(f"Uncommitted changes in {', '.join(WATCHED_DIRS)}: {changed_files}")


def run_git(*arguments):
    """Run a git command in the project folder and return its output unchanged."""
    result = subprocess.run(
        ["git", *arguments], cwd=PROJECT_ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout


def changed_files():
    """Files in the watched folders that differ from the last commit (incl. new files)."""
    output = run_git("status", "--porcelain", "--untracked-files=all", "--", *WATCHED_DIRS)
    # Each line is "XY path": two status letters, one space, then the path
    return [line[3:] for line in output.splitlines() if line.strip()]


def check_code_state(allow_dirty):
    """Return commit, branch and dirty flag. Raise DirtyWorkingTreeError if not allowed."""
    changed = changed_files()
    if changed and not allow_dirty:
        raise DirtyWorkingTreeError(changed)
    return {
        "commit": run_git("rev-parse", "HEAD").strip(),
        "branch": run_git("rev-parse", "--abbrev-ref", "HEAD").strip(),
        "dirty": bool(changed),
        "changed_files": changed,
    }


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def input_checksums(relative_paths):
    """SHA-256 of each input file (original bytes, before cleaning), keyed by path."""
    return {path: sha256_file(input_path(path)) for path in relative_paths}


def prompt_checksums(relative_paths):
    """SHA-256 of each prompt file in prompts/, keyed by path."""
    return {path: sha256_file(PROMPTS_DIR / path) for path in relative_paths}


def package_versions():
    versions = {}
    for name in PACKAGES:
        try:
            versions[name] = version(name)
        except PackageNotFoundError:
            versions[name] = "not installed"
    return versions
