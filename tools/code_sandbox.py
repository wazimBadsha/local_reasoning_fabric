from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

BLOCKED_PATTERNS = [
    r"\bos\.system\s*\(",
    r"\bsubprocess\.",
    r"\bsocket\.",
    r"\brequests\.",
    r"\bhttpx\.",
    r"urllib\.",
    r"curl\s+https?://",
    r"wget\s+https?://",
]


def validate_code(code: str) -> None:
    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, code, flags=re.IGNORECASE):
            raise ValueError(f"Code contains blocked sandbox pattern: {pattern}")


def build_docker_command(code: str, image: str = "python:3.12-slim") -> list[str]:
    validate_code(code)
    return [
        "docker", "run", "--rm",
        "--network", "none",
        "--cpus", "1.0",
        "--memory", "512m",
        "--pids-limit", "128",
        "--read-only",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=128m",
        image,
        "python", "-I", "-c", code,
    ]


def run_code(code: str, timeout_seconds: int = 20) -> dict:
    cmd = build_docker_command(code)
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        return {
            "returncode": completed.returncode,
            "stdout": completed.stdout[-12000:],
            "stderr": completed.stderr[-12000:],
        }
    except subprocess.TimeoutExpired:
        return {"returncode": -1, "stdout": "", "stderr": "sandbox timeout"}
