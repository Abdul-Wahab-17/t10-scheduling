import json
import os
import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path

CPU_DIR = Path("/sys/devices/system/cpu")


def _read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _cpu_model():
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return None


def _sibling_pairs():
    pairs = set()
    for cpu in sorted(CPU_DIR.glob("cpu[0-9]*")):
        s = _read(cpu / "topology/thread_siblings_list")
        if s:
            pairs.add(s)
    return sorted(pairs, key=lambda p: int(p.split(",")[0]))


def _ac_online():
    values = [_read(p) for p in Path("/sys/class/power_supply").glob("A*/online")]
    values = [v for v in values if v is not None]
    return any(v == "1" for v in values) if values else None


def _versions():
    out = {}
    for name in ("pytest", "matplotlib", "docker"):
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


def collect():
    no_turbo = _read(CPU_DIR / "intel_pstate/no_turbo")
    return {
        "cpu_model": _cpu_model(),
        "logical_cpus": os.cpu_count(),
        "sibling_pairs": _sibling_pairs(),
        "governor": _read(CPU_DIR / "cpu0/cpufreq/scaling_governor"),
        "turbo_disabled": None if no_turbo is None else no_turbo == "1",
        "ac_online": _ac_online(),
        "kernel": platform.release(),
        "python": sys.version.split()[0],
        "python_implementation": platform.python_implementation(),
        "packages": _versions(),
        "docker": _run(["docker", "version", "--format", "{{.Server.Version}}"]),
        "git_commit": _run(["git", "rev-parse", "--short", "HEAD"]),
    }


def controlled(info=None):
    info = info or collect()
    problems = []
    if info["ac_online"] is not True:
        problems.append("AC power is not online")
    if info["governor"] != "performance":
        problems.append(f"governor is {info['governor']}, need performance")
    if info["turbo_disabled"] is not True:
        problems.append("turbo is not disabled")
    return problems


def write(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(collect(), indent=2) + "\n")


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2))
