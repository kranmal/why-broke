"""Rank recorded changes by how likely they explain a symptom."""
import re

from . import journal, timeline

TOPICS = {
    "audio": ["pipewire", "pulse", "alsa", "wireplumber", "snd", "sof", "bluez", "jack"],
    "wifi": ["iwlwifi", "networkmanager", "network-manager", "wpa", "wpasupplicant", "firmware",
             "cfg80211", "mac80211", "iw", "ath", "rtw", "brcm", "mt76", "netplan"],
    "network": ["networkmanager", "network-manager", "systemd-networkd", "resolved", "netplan",
                "dhcp", "iptables", "nftables", "ufw", "firewalld", "dns"],
    "display": ["nvidia", "mesa", "drm", "xorg", "x11", "wayland", "gnome-shell", "mutter",
                "i915", "amdgpu", "nouveau", "gdm", "sddm", "lightdm", "kwin", "libgl"],
    "bluetooth": ["bluez", "bluetooth", "btusb", "btintel", "hci"],
    "boot": ["grub", "initramfs", "initrd", "systemd", "kernel", "linux-image", "fstab", "plymouth"],
    "power": ["tlp", "upower", "acpi", "thermald", "power-profiles", "cpufreq", "logind", "suspend"],
    "usb": ["usb", "udev", "xhci", "udisks", "uvcvideo"],
    "gpu": ["nvidia", "mesa", "amdgpu", "i915", "drm", "cuda", "vulkan"],
}
KIND_WEIGHT = {"kernel": 3.0, "pkg": 2.0, "module": 2.0, "failed": 2.5, "etc": 2.5, "unit": 1.5}


def keywords_for(symptom):
    s = symptom.lower()
    if s in TOPICS:
        return TOPICS[s], True
    return [w for w in re.split(r"[,\s]+", s) if w], False


def rank(con, symptom, since, now=None):
    kws, topical = keywords_for(symptom)
    changes = timeline.fetch_changes(con, since)
    errs = journal.first_seen(journal.errors(since))
    sym_errs = [e for e in errs if any(k in (e["unit"] + " " + e["msg"]).lower() for k in kws)]
    onset = sym_errs[0]["ts"] if sym_errs else None
    span = max(1.0, (now or max([c["ts"] for c in changes] + [since])) - since)

    scored = []
    for c in changes:
        hay = c["key"].lower()
        score, why = 0.0, []
        hits = [k for k in kws if k in hay]
        if hits:
            score += 3.0 + 0.5 * len(hits)
            why.append("name matches %s" % ", ".join(hits))
        if c["kind"] == "etc" and c["op"] == "changed":
            d = (timeline.etc_diff(con, c) or "").lower()
            dh = [k for k in kws if k in d]
            if dh and not hits:
                score += 1.5
                why.append("diff mentions %s" % ", ".join(dh))
        if c["kind"] == "kernel" or (c["kind"] == "pkg" and c["key"].startswith(("linux-image", "linux-modules", "linux-firmware"))):
            if topical and symptom in ("wifi", "audio", "display", "gpu", "bluetooth", "boot", "usb", "power"):
                score += 1.0
                why.append("kernel/firmware-level change")
        for e in sym_errs:
            if c["key"].lower().replace(".service", "") in e["unit"].lower() and c["key"]:
                score += 2.0
                why.append("same unit as journal error")
                break
        if score == 0:
            continue
        score *= KIND_WEIGHT.get(c["kind"], 1.0)
        if onset is not None:
            dt = onset - c["ts"]
            if 0 <= dt <= 86400:
                score *= 1.0 + 1.5 * (1 - dt / 86400)
                why.append("%s before first error" % _human(dt))
            elif dt < 0:
                score *= 0.3
                why.append("happened after first error")
        else:
            score *= 1.0 + 0.5 * ((c["ts"] - since) / span)
        scored.append((score, c, why))
    scored.sort(key=lambda s: -s[0])
    return scored, onset, sym_errs


def _human(sec):
    sec = int(sec)
    if sec < 90:
        return "%ds" % sec
    if sec < 5400:
        return "%dm" % (sec // 60)
    return "%.1fh" % (sec / 3600)
