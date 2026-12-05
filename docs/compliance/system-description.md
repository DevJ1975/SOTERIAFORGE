# System description (draft)

## Service

Soteria Forge is a multi-tenant safety-training learning platform. Customer
organizations (tenants) assign courses, quizzes, games and practical evaluations to
their workers, and track completions and credentials. Trainovations (the Company)
operates it.

## Components

| Component        | Technology                                      | Hosting                         |
| ---------------- | ----------------------------------------------- | ------------------------------- |
| API              | Django 6, Django REST Framework, Python 3.13    | Railway (`api`)                 |
| Content origin   | Same code, serves SCORM/cmi5 packages           | Railway (`content`)             |
| Workers / crons  | `process_scorm`, `purge_expired`                | Railway cron services           |
| Database         | PostgreSQL 17 with pgvector, row-level security | Railway (`db`), private network |
| Object storage   | S3-compatible bucket, private, signed URLs      | Railway (`media`)               |
| Web apps         | Angular 22 (learner, admin, superadmin), nginx  | Railway                         |
| Storefront       | Angular SSR                                     | Railway (`storefront`)          |
| Source and CI    | GitHub, GitHub Actions                          | GitHub                          |
| Error monitoring | Sentry (server and browser)                     | Sentry                          |
| AI tutor         | Ollama (qwen3), self-hosted                     | Company-run inference host      |

Infrastructure is described as code in `.railway/railway.ts`.

## Data

- **Customer data**: member names, emails or usernames, roles, course progress,
  quiz answers, xAPI statements, practical evaluation records, uploaded course
  content, coach (AI tutor) questions. Classified **Confidential** (see the data
  classification policy).
- **Authentication data**: password and PIN hashes, refresh token hashes, encrypted
  authenticator seeds, recovery code hashes. Classified **Restricted**.
- Each tenant's rows carry `tenant_id` and are isolated by Postgres row-level
  security as well as by the API.

## People

- **Platform operators (superadmins)**: Company staff. Two-step sign-in required.
- **Tenant admins**: customer staff who manage their own tenant. Two-step sign-in
  required.
- **Instructors, learners, B2C customers**: customer users; two-step sign-in optional.

## Boundaries

In scope: the components above, the GitHub repository and its CI, and the Railway
project. Out of scope: customer networks and devices, customers' own LMSs that embed
dispatched courses, and the subprocessors' internal controls (covered by their own
reports; see [subprocessors](./subprocessors.md)).

## Complementary user entity controls (what customers must do)

- Keep their admin list current and review it (the access review page helps).
- Deactivate members who leave.
- Protect their staff's authenticator devices and recovery codes.
- Report suspected misuse to security@trainovations.com.
