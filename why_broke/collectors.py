"""Collectors return {key: value} dicts for one `kind` of system state.
Each is best-effort: a missing tool or permission problem yields {} rather
than an error, so the tool works on any distro (more backends welcome)."""
import hashlib
import os
import platform
import shutil
import subprocess

# Files whose *contents* are never stored (hash only): likely to hold secrets.
SECRET_HINTS = ("shadow", "gshadow", "secret", "private", "passwd-", "key",
                "system-connections", "credentials", ".pem", "wireguard")
VOLATILE = ("/etc/mtab", "/etc/ld.so.cache", "/etc/machine-id",
            "/etc/adjtime", "/etc/resolv.conf")
MAX_CONTENT = 256 * 1024


def _run(cmd, timeout=30):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return out.stdout if out.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def packages():
    if shutil.which("dpkg-query"):
        res = {}
        for line in _run(["dpkg-query", "-W", "-f", "${binary:Package}\t${Version}\n"]).splitlines():
            k, _, v = line.partition("\t")
            if k:
                res[k] = v
        return res
    if shutil.which("pacman"):
        return dict(l.split(" ", 1) for l in _run(["pacman", "-Q"]).splitlines() if " " in l)
    if shutil.which("rpm"):
        res = {}
        for line in _run(["rpm", "-qa", "--qf", "%{NAME}.%{ARCH}\t%{VERSION}-%{RELEASE}\n"]).splitlines():
            k, _, v = line.partition("\t")
            if k:
                res[k] = v
        return res
    return {}


def kernel():
    return {"release": platform.release()}


def modules():
    try:
        with open("/proc/modules") as f:
            return {l.split()[0]: "loaded" for l in f if l.strip()}
    except OSError:
        return {}


def units():
    res = {}
    for line in _run(["systemctl", "list-unit-files", "--no-legend", "--no-pager",
                      "--type=service,timer,socket"]).splitlines():
        parts = line.split()
        if len(parts) >= 2:
            res[parts[0]] = parts[1]
    return res


def failed():
    res = {}
    for line in _run(["systemctl", "list-units", "--failed", "--no-legend",
                      "--no-pager", "--plain"]).splitlines():
        parts = line.split()
        if parts:
            res[parts[0]] = "failed"
    return res


def etc(root="/etc", with_content=True):
    """Returns {path: sha256} and {sha256: bytes} for text files we may store."""
    hashes, contents = {}, {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        for name in sorted(filenames):
            p = os.path.join(dirpath, name)
            if p in VOLATILE or os.path.islink(p):
                continue
            try:
                with open(p, "rb") as f:
                    data = f.read(MAX_CONTENT + 1)
            except OSError:
                continue  # unreadable (not root) – skip silently
            if len(data) > MAX_CONTENT:
                h = hashlib.sha256(data + str(os.path.getsize(p)).encode()).hexdigest()
                hashes[p] = h
                continue
            h = hashlib.sha256(data).hexdigest()
            hashes[p] = h
            low = p.lower()
            if with_content and b"\0" not in data and not any(s in low for s in SECRET_HINTS):
                contents[h] = data
    return hashes, contents
