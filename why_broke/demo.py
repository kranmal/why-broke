"""A made-up laptop whose sound broke after an update, used for the screenshots
and for `why-broke ui --demo`. Nothing is read from the real system."""
import hashlib
import time
from unittest import mock

from . import collectors, db, snapshot

H = 3600
ALSA_BEFORE = """monitor.alsa.rules = [
  {
    matches = [ { node.name = "~alsa_output.*" } ]
    actions = { update-props = { session.suspend-timeout-seconds = 5 } }
  }
]
"""
ALSA_AFTER = ALSA_BEFORE.replace("session.suspend-timeout-seconds = 5", "api.alsa.use-acp = false")
ALSA_PATH = "/etc/wireplumber/wireplumber.conf.d/50-alsa.conf"

FILES = {"/etc/hosts": "127.0.0.1 localhost\n", ALSA_PATH: ALSA_BEFORE}
PKGS = {"pipewire": "1.0.5-1", "wireplumber": "0.4.17-1", "firefox": "130.0", "vim": "9.1.0016",
        "bluez": "5.72-0ubuntu3", "linux-image-6.8.0-45-generic": "6.8.0-45.45"}
MODS = {"snd_hda_intel": "loaded", "snd_hda_codec_realtek": "loaded", "btusb": "loaded"}
KERNEL = {"release": "6.8.0-45-generic"}
FAILED = {}
ERRORS = []


def _etc(*_a, **_k):
    hashes, contents = {}, {}
    for p, t in FILES.items():
        b = t.encode()
        h = hashlib.sha256(b).hexdigest()
        hashes[p], contents[h] = h, b
    return hashes, contents


def patches():
    return [
        mock.patch.object(collectors, "packages", lambda: dict(PKGS)),
        mock.patch.object(collectors, "modules", lambda: dict(MODS)),
        mock.patch.object(collectors, "kernel", lambda: dict(KERNEL)),
        mock.patch.object(collectors, "units", lambda: {"wireplumber.service": "enabled"}),
        mock.patch.object(collectors, "failed", lambda: dict(FAILED)),
        mock.patch.object(collectors, "etc", _etc),
        mock.patch("why_broke.journal.errors",
                   lambda since, *a, **k: [e for e in ERRORS if e["ts"] >= since]),
    ]


def build(dbpath):
    """Fill a fresh database with three days of history. Patches must be active."""
    now = time.time()
    con = db.connect(dbpath)
    snap = lambda ago: snapshot.take(con, "/etc", now=now - ago)

    snap(72 * H)                                    # baseline
    PKGS["firefox"] = "131.0"
    snap(30 * H)                                    # a harmless update

    PKGS.update({"pipewire": "1.2.0-1", "wireplumber": "0.5.2-1", "vim": "9.1.0100",
                 "linux-image-6.8.0-48-generic": "6.8.0-48.48"})
    FILES[ALSA_PATH] = ALSA_AFTER
    snap(20 * H)                                    # the big evening update

    KERNEL["release"] = "6.8.0-48-generic"          # reboot into the new kernel
    del MODS["snd_hda_codec_realtek"]
    MODS["snd_sof_pci_intel_tgl"] = "loaded"
    FAILED["wireplumber.service"] = "failed"
    snap(19 * H)

    t = now - 19 * H + 90
    ERRORS.extend([
        {"ts": t, "unit": "wireplumber", "msg": "Failed to open ALSA device 'hw:0,0'"},
        {"ts": t + 2, "unit": "wireplumber", "msg": "Failed to open ALSA device 'hw:0,0'"},
        {"ts": t + 9, "unit": "pipewire", "msg": "alsa_output: node entered error state"},
        {"ts": t + 60, "unit": "wireplumber", "msg": "Failed to open ALSA device 'hw:0,0'"},
    ])
    snap(0)                                         # "now": nothing new
    return con


def reset():
    PKGS.clear(); PKGS.update({"pipewire": "1.0.5-1", "wireplumber": "0.4.17-1", "firefox": "130.0",
                               "vim": "9.1.0016", "bluez": "5.72-0ubuntu3",
                               "linux-image-6.8.0-45-generic": "6.8.0-45.45"})
    MODS.clear(); MODS.update({"snd_hda_intel": "loaded", "snd_hda_codec_realtek": "loaded", "btusb": "loaded"})
    KERNEL["release"] = "6.8.0-45-generic"
    FAILED.clear(); ERRORS.clear()
    FILES[ALSA_PATH] = ALSA_BEFORE


def start(dbpath):
    """Activate the fake system for the life of the process and seed `dbpath`."""
    reset()
    for p in patches():
        p.start()
    return build(dbpath)
