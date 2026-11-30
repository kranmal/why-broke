# why-broke

[![tests](https://github.com/kranmal/why-broke/actions/workflows/test.yml/badge.svg)](https://github.com/kranmal/why-broke/actions/workflows/test.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**New here? Read the [step-by-step guide with screenshots](docs/GUIDE.md), written for non-technical users** ([web page version](https://claude.ai/artifact/Xwv5mFoogpat51UJWor1B7)).

A "what changed?" time machine for Linux. Snapshots packages, `/etc`, kernel,
modules and systemd units into SQLite, then answers *what changed since it last worked?*

    why-broke snapshot                 # baseline; later runs record diffs
    why-broke timeline --since 2d      # packages, /etc diffs, failed units + journal errors
    why-broke suspect wifi             # ranked culprits (audio, wifi, display, bluetooth, boot, …or any keywords)
    why-broke rollback 42              # preview undoing change #42; prints the exact command to apply it
    why-broke ui                       # point-and-click app in your browser (add --demo to try it)

Run with `sudo` for full /etc coverage. Install the timer for continuous tracking:

    sudo pip install . && sudo cp contrib/why-broke.* /etc/systemd/system/
    sudo systemctl enable --now why-broke.timer

Privacy: contents of likely-secret files (keys, shadow, NetworkManager connections) are hashed, never stored.
Backends: dpkg, pacman, rpm. Zero dependencies (Python stdlib).
