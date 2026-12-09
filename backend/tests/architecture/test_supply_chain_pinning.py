"""Supply-chain policy tests enforcing immutable SHA pinning in GitHub Actions workflows."""

import pathlib
import re

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
SHA_PIN_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-/]+@[0-9a-f]{40}(?:\s+#.*)?$")


def test_all_github_workflow_actions_are_pinned_to_40_char_commit_shas():
    workflows_dir = REPO_ROOT / ".github" / "workflows"
    workflow_files = list(workflows_dir.glob("*.yml")) + list(workflows_dir.glob("*.yaml"))
    assert workflow_files, "Expected GitHub Actions workflow files"

    unpinned: list[str] = []
    for wf in workflow_files:
        for idx, line in enumerate(wf.read_text(encoding="utf-8").splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("uses:") or stripped.startswith("- uses:"):
                # Local repo relative workflow/action refs start with ./
                if "./" in stripped:
                    continue
                if not SHA_PIN_RE.match(line):
                    unpinned.append(f"{wf.name}:{idx}: {stripped}")

    assert not unpinned, "GitHub Actions must pin immutable 40-char commit SHAs:\n" + "\n".join(unpinned)
