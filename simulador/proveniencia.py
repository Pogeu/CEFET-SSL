"""Identifica o código dos experimentos sem exigir Git para executar um ZIP."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def revision(root=ROOT):
    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", *args], cwd=root, text=True,
            stderr=subprocess.DEVNULL, timeout=5,
        ).strip()

    if (root / ".git").exists():
        try:
            commit = git("rev-parse", "--verify", "HEAD")
            dirty = bool(git("status", "--porcelain"))
            return {"commit": commit, "dirty": dirty}
        except (OSError, subprocess.SubprocessError):
            pass
    return {"commit": None, "dirty": None}
