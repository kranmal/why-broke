# Changelog

All notable changes are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
aims to follow [Semantic Versioning](https://semver.org/) once it reaches 1.0.

## [Unreleased]

### Added
- Project documentation: `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`.
- GitHub issue templates, pull request template, and a test workflow
  (Python 3.10–3.13).
- README badges.

### Changed
- Minimum Python version is now 3.10 (3.9 is end-of-life).

### Security
- The database is now created with `0600` permissions in a `0700` directory,
  since it can hold copies of root-only `/etc` files. Previously it used
  default permissions.

## [0.1.0] - 2026-11-30

Initial MVP.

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
- Contents of likely-secret files are hashed, never stored.

[Unreleased]: https://github.com/kranmal/why-broke/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/kranmal/why-broke/releases/tag/v0.1.0
