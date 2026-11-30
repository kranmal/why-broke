## What does this change?

<!-- A short summary, and the issue it fixes (e.g. "Fixes #12"). -->

## Tested on

<!-- Distro and version, package manager, and whether you ran as root. -->

## Checklist

- [ ] `python3 -m unittest discover -s tests` passes
- [ ] Added or updated tests for behaviour changes (collectors mocked, no real system access)
- [ ] No new dependencies (standard library only)
- [ ] Collectors stay best-effort: missing tools or permissions return `{}`, never raise
- [ ] No secrets stored: sensitive files are hashed only
- [ ] Rollback remains a dry run unless `--apply` is passed
- [ ] Updated `README.md` / docs if user-facing behaviour changed
