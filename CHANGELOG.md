# Changelog

All notable changes are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
aims to follow [Semantic Versioning](https://semver.org/) once it reaches 1.0.

## [Unreleased]

## [0.2.0] - 2026-11-30

### Added
- `why-broke ui`: a local, point-and-click web interface (timeline with filters and diffs,
  "find the culprit", snapshot button). Read-only apart from taking snapshots: undoing a change
  shows the command to run instead of running it. `--demo` shows a made-up example laptop.

### Fixed
- `rollback` now prints the exact command to apply, including `--db`. Previously, applying with
  `sudo` used root's database, where change numbers differ from the user's, so `--apply` could
  fail or undo the wrong change.

## [0.1.0] - 2026-11-30

Initial release (MVP).

### Added
- `snapshot`: record packages (dpkg, pacman, rpm), `/etc` files, kernel
  release, loaded modules, systemd units and failed units, storing only the
  differences between snapshots in SQLite.
- `timeline`: merged, time-ordered view of recorded changes and journal
  errors, with inline `/etc` diffs.
- `suspect`: rank likely culprits for a symptom (`audio`, `wifi`, `network`,
  `display`, `bluetooth`, `boot`, `power`, `usb`, `gpu`, or custom keywords).
- `rollback`: revert a package version, `/etc` file or unit state; dry run
  unless `--apply` is passed.
- `status`: show database statistics.
- systemd timer and service units in `contrib/`.
- Beginner's guide with screenshots (`docs/GUIDE.md`).
- `contrib/install-user-timer.sh` to set up (or `--remove`) the per-user timer in one step.
- `contrib/make_screenshots.py` regenerates the guide's screenshots from a demo scenario.
- `timeline --color` forces coloured output when piped.
- Project documentation, GitHub issue and pull request templates, and a test
  workflow (Python 3.10–3.13).

### Security
- Contents of likely-secret files are hashed, never stored.
- The database is created with `0600` permissions in a `0700` directory,
  since it can hold copies of root-only `/etc` files.

[Unreleased]: https://github.com/kranmal/why-broke/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/kranmal/why-broke/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/kranmal/why-broke/releases/tag/v0.1.0
