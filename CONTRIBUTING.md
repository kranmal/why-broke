# Contributing to why-broke

Thanks for helping! Bug reports, new package-manager backends and better
symptom keyword lists are all welcome.

## Setup

No dependencies; Python 3.10+ standard library only.

    git clone https://github.com/kranmal/why-broke && cd why-broke
    export WHY_BROKE_DB=/tmp/wb.sqlite     # keep dev data out of your real database
    python3 -m why_broke snapshot
    python3 -m unittest discover -s tests -v

## Where things live

| File | Purpose |
|---|---|
| `why_broke/collectors.py` | Read system state (packages, `/etc`, modules, units). Add new backends here. |
| `why_broke/snapshot.py` | Diff current state against the last and log changes. |
| `why_broke/timeline.py` | Render the merged timeline and `/etc` diffs. |
| `why_broke/suspect.py` | Symptom topics (`TOPICS`) and culprit scoring. |
| `why_broke/rollback.py` | Revert plans for changes. |
| `why_broke/cli.py` | Argument parsing and commands. |
| `why_broke/web.py`, `why_broke/ui/index.html` | Local web UI (stdlib server + one HTML file). Keep it read-only apart from snapshots, and keep the Host/token checks. |
| `why_broke/demo.py` | Made-up laptop used by `ui --demo` and the screenshots. |

## Good first contributions

- **Package backends:** `collectors.packages()` supports dpkg, pacman and rpm, but only dpkg is tested. Others (apk, zypper, nix, flatpak/snap) are welcome. Add a rollback plan in `rollback.py` if the manager supports pinning versions.
- **Symptom topics:** add or tune keywords in `suspect.TOPICS`.
- **Tests:** collectors are mocked in `tests/test_basic.py`; follow that pattern so tests never touch the real system.

## Guidelines

- Keep it dependency-free.
- Collectors must be best-effort: a missing tool or permission error returns `{}`, never raises.
- **Never store secrets.** Files that may contain credentials are hashed only (see `SECRET_HINTS`). Extend that list if you add a collector that could capture sensitive data.
- Rollback must stay a dry run unless `--apply` is passed, and the web UI must never apply one.
- Regenerate screenshots with `python3 contrib/make_screenshots.py` (needs Firefox) after UI or output changes.
- Add or update a test for behaviour changes. CI runs on Python 3.10–3.13.

## Pull requests

1. Branch from `master`, keep changes focused.
2. Make sure `python3 -m unittest discover -s tests` passes.
3. Describe what changed and which distro you tested on.

Please follow our [Code of Conduct](CODE_OF_CONDUCT.md).

By contributing you agree your work is released under the [MIT License](LICENSE).
