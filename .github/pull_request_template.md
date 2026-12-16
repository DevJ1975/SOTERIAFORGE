## What and why

<!-- What changes, and the reason. Link the issue or plan. -->

## How it was tested

<!-- Commands run, tests added, manual checks. -->

## Changelog

- [ ] Added a line under **Unreleased** in `CHANGELOG.md` (see the top of that file for how)
- [ ] Changed course content? Bumped its version and changelog with `python scripts/content/version.py bump` (see `docs/course-versioning.md`)

## Security & privacy checklist

- [ ] No secrets, tokens or real customer data in code, tests, fixtures or logs
- [ ] New endpoints have explicit permissions and are tenant-scoped (RLS + view checks)
- [ ] Privileged or data-changing actions write an audit entry (`apps.audit.record`)
- [ ] New personal data is listed in the data inventory and covered by export, erasure and retention
- [ ] New dependencies are needed, maintained and licence-compatible
- [ ] Docs updated where behaviour changed (`docs/compliance.md`, runbooks)
- [ ] Not applicable: this change touches none of the above
