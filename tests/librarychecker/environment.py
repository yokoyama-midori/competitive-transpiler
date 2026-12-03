"""Collect the environment of a Library Checker verification run.

The result is JSON so that summarize.py can aggregate the environments of the
matrix jobs. CPU information comes from lscpu and /proc/cpuinfo when available.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from pathlib import Path


def _lscpu() -> dict[str, str]:
    if shutil.which("lscpu") is None:
        return {}
    r = subprocess.run(
        ["lscpu", "-J"], capture_output=True, text=True, check=False,
        env={**os.environ, "LC_ALL": "C"},
    )
    if r.returncode != 0:
        return {}
    try:
        items = json.loads(r.stdout)["lscpu"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return {}
    return {item["field"].rstrip(":"): item["data"] for item in items
            if "field" in item and "data" in item}


def _cpuinfo() -> dict[str, str]:
    try:
        lines = Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    info: dict[str, str] = {}
    for line in lines:
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key = key.strip()
        value = value.strip()
        if key in ("model name", "cpu cores", "siblings") and key not in info:
            info[key] = value
    return info


def _first_line(command: list[str]) -> str:
    if shutil.which(command[0]) is None:
        return ""
    r = subprocess.run(command, capture_output=True, text=True, check=False)
    return r.stdout.splitlines()[0] if r.stdout else ""


def _provider() -> str:
    environment = os.environ.get("RUNNER_ENVIRONMENT", "")
    if environment == "github-hosted":
        return "GitHub-hosted Actions"
    if environment == "self-hosted":
        return "self-hosted GitHub Actions"
    return "GitHub Actions" if os.environ.get("GITHUB_ACTIONS") == "true" else "local"


def _hardware_identity() -> dict[str, str]:
    result = {}
    for name in ("sys_vendor", "product_name"):
        try:
            result[name] = (Path("/sys/class/dmi/id") / name).read_text(encoding="utf-8").strip()
        except OSError:
            result[name] = ""
    return result


def collect() -> dict:
    cpu = _lscpu()
    fallback = _cpuinfo()
    logical = cpu.get("CPU(s)") or str(os.cpu_count() or "")
    return {
        "provider": _provider(),
        "hardware": _hardware_identity(),
        "runner": {
            "os": os.environ.get("RUNNER_OS", platform.system()),
            "arch": os.environ.get("RUNNER_ARCH", platform.machine()),
            "image": os.environ.get("ImageOS", ""),
            "image_version": os.environ.get("ImageVersion", ""),
        },
        "cpu": {
            "model": cpu.get("Model name") or fallback.get("model name") or platform.processor(),
            "logical_cpus": int(logical) if logical.isdigit() else None,
            "threads_per_core": cpu.get("Thread(s) per core", ""),
            "cores_per_socket": cpu.get("Core(s) per socket", ""),
            "sockets": cpu.get("Socket(s)", ""),
            "max_mhz": cpu.get("CPU max MHz", ""),
        },
        "os": platform.platform(),
        "python": platform.python_version(),
        "gcc": _first_line(["g++", "--version"]),
    }
