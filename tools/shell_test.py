from __future__ import annotations

import shlex
import subprocess
from pathlib import Path

ALLOWED_PREFIXES = (
    "pytest", "python", "python3", "ruff", "mypy",
    "npm test", "npm run test", "npm run build", "npm run lint",
    "pnpm test", "pnpm build", "pnpm lint", "yarn test", "yarn build",
    "go test", "go vet", "cargo test",
    "git diff --check",
)


def validate_command(command: str) -> None:
    normalized = " ".join(command.strip().split())
    if any(token in normalized for token in ["sudo", "rm -rf /", "> /etc/", "> /var/"]):
        raise ValueError("blocked destructive/privileged command")
    if not normalized.startswith(ALLOWED_PREFIXES):
        raise ValueError("command is not in the test/build allowlist")


def build_command(command: str, workspace: str, image: str | None = None) -> list[str]:
    validate_command(command)
    root = Path(workspace).resolve()
    if image is None:
        if command.startswith(("npm", "pnpm", "yarn")):
            image = "node:22-bookworm"
        elif command.startswith(("go",)):
            image = "golang:1.24-bookworm"
        elif command.startswith(("cargo",)):
            image = "rust:1-bookworm"
        else:
            image = "python:3.12-slim"
    return [
        "docker", "run", "--rm",
        "--network", "none",
        "--cpus", "2.0",
        "--memory", "2g",
        "--pids-limit", "256",
        "-v", f"{root}:/workspace:rw",
        "-w", "/workspace",
        image,
        "sh", "-lc", command,
    ]


def run_test_command(command: str, workspace: str, timeout_seconds: int = 120) -> dict:
    cmd = build_command(command, workspace)
    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds, check=False)
        return {"returncode": completed.returncode, "stdout": completed.stdout[-20000:], "stderr": completed.stderr[-20000:]}
    except subprocess.TimeoutExpired:
        return {"returncode": -1, "stdout": "", "stderr": "test runner timeout"}
