# Runbook — repository and deploy settings

Settings that live in GitHub and Railway rather than in this repo. They back SOC 2
CC8.1 (change management) and ISO 27001 A.8.4, A.8.25 and A.8.32. Review them
quarterly with the access review and keep a dated screenshot of each page as evidence
(`docs/compliance/evidence/`, outside version control if it shows personal data).

| Setting                                                      | Where                                                  | State (2026-11-28)                        |
| ------------------------------------------------------------ | ------------------------------------------------------ | ----------------------------------------- |
| Secret scanning                                              | GitHub → Settings → Code security                      | On                                        |
| Secret scanning push protection                              | same                                                   | On                                        |
| Dependabot security updates                                  | same                                                   | **Off — turn on**                         |
| Code scanning (CodeQL)                                       | runs from `.github/workflows/security.yml`             | In repo                                   |
| Branch protection / ruleset on `main` and the release branch | GitHub → Settings → Rules                              | **Not set — see below**                   |
| Signed commits required                                      | same ruleset                                           | **Not set**                               |
| "Wait for CI" before deploy                                  | Railway → each service → Settings (IaC: `checkSuites`) | In IaC; recorded off on live staging (G9) |
| Repository visibility                                        | GitHub → Settings → General                            | **Public** — confirm this is intended     |

## Ruleset for `main` and `feat/angular-22-upgrade`

1. Require a pull request before merging, with 1 approval and code-owner review
   (`.github/CODEOWNERS`). Dismiss stale approvals on new commits.
2. Require status checks to pass: the `CI` jobs and the `Security` jobs
   (`codeql`, `secrets`, `python-deps`, `node-deps`, `rust-deps`).
3. Require signed commits.
4. Block force pushes and deletions.
5. Bypass: none (or the owner only, for emergencies — every bypass is reviewed).

## Accepting a dependency risk

A high/critical advisory that cannot be fixed yet blocks `node-deps`. Only the risk
owner may accept it, by adding an entry with `reason`, `acceptedBy` and `expires` to
`.github/audit-allowlist.json` in a reviewed pull request. Expired entries fail the gate.
Reviewed secret-scan false positives go in `.gitleaksignore` the same way.
