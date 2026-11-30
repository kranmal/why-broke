# Security Policy

## Supported versions

why-broke is pre-1.0. Only the latest release / `master` receives security fixes.

## Reporting a vulnerability

**Please don't open a public issue.** Report privately using GitHub's
[private vulnerability reporting](https://github.com/kranmal/why-broke/security/advisories/new).

Include what you found, how to reproduce it, and the impact you expect. This is
a volunteer project, but I aim to acknowledge reports within a week and to
agree on a fix and disclosure timeline with you.

## What's in scope

why-broke often runs as root and handles sensitive system data, so these matter most:

- **Data exposure:** the database stores copies of text files from `/etc`.
  Files that look secret (keys, shadow, NetworkManager connections, etc.) are
  hashed only, but the list is heuristic. The database is created with `0600`
  permissions inside a `0700` directory. Anything that leaks stored contents,
  or a secret that slips past `SECRET_HINTS`, is in scope.
- **Privilege escalation:** `rollback --apply` runs `apt-get`/`systemctl` or
  rewrites files as root, using values read from the database. Any way to make
  it run or write something unintended is in scope.
- **Unsafe file handling:** symlink or path tricks while walking or restoring `/etc`.
- **Command injection** through package names, unit names or journal text.

Out of scope: problems that need an attacker who is already root, or who can
already write to the database file.

## Tips for users

- Run the system-wide timer as root only if you want full `/etc` coverage;
  the user-level timer skips files it can't read.
- Treat the database like a backup of your configuration: don't share it
  or attach it to issues. The issue templates ask you to redact output for this reason.
