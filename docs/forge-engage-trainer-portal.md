# Forge Engage: who runs live classes, and the trainer portal

Added 2026-12-16 for Jay's three rules:

1. Only an **instructor** or a **superadmin** can create or run a live class.
2. **Students join through their normal learner portal**, signed in as usual. No
   separate login.
3. Trainers get their own address: **https://trainer.soteriaforge.online**.

## Who can do what

|                                                                                                          | Learner                    | Company admin              | Instructor | Superadmin                    |
| -------------------------------------------------------------------------------------------------------- | -------------------------- | -------------------------- | ---------- | ----------------------------- |
| See and join classrooms                                                                                  | Their own (or open ones)   | All of their company's     | All        | All, in the company they pick |
| Create a classroom                                                                                       | No                         | **No (changed)**           | Yes        | Yes                           |
| Start, run and end a session (polls, hunts, crew games, hazard board, moderate, screen share, Zoom host) | No                         | **No (changed)**           | Yes        | Yes                           |
| Read attendance for a session                                                                            | No                         | Yes                        | Yes        | Yes                           |
| Build hazard boards and crew game sets                                                                   | No                         | Yes                        | Yes        | Yes                           |
| Use the trainer portal                                                                                   | Sent to their company site | Sent to their company site | Yes        | Yes                           |

The API enforces every "No" above (HTTP 403), so the Mac presenter app and any other
client get the same answer as the web pages. A company admin who also teaches needs a
separate account with the **Instructor** role.

## For trainers: using the portal

**1. Open trainer.soteriaforge.online and name your company.** Type the 6-digit
Tenant ID (your company admin sees it on the admin dashboard) or your company's Forge
address, such as `granite`. English and Español are at the top.

![Pick your company](trainer-portal/1-pick-company.jpg)

**2. Check it's the right company**, by its logo and name, and press **Yes, sign in**.
This device remembers the company, so next time you go straight to sign-in.

![Is this your company?](trainer-portal/2-confirm-company.jpg)

**3. Sign in** with your work email and password (or fingerprint/face if you saved a
passkey). Training for another company? Use **Change company** at the bottom.

![Trainer sign-in](trainer-portal/3-trainer-sign-in.jpg)

**4. You land on Forge Engage.** The left rail shows live classes only. Type a title,
optionally **Limit to a cohort**, and press **Create classroom**. Open the classroom and
start the session; the host panel (polls, Threat Hunt, crew games, hazard board, hands,
attendance) appears beside the class.

![Engage on the trainer portal](trainer-portal/4-trainer-engage.jpg)

The company page in Spanish, and on a phone:

![Spanish](trainer-portal/5-pick-company-es.jpg)

![Phone](trainer-portal/8-pick-company-phone.jpg)

## For learners: nothing changes

Learners open their company's own Forge site (for example
`granite.soteriaforge.online`), sign in the way they always do (email and password,
username and PIN, or fingerprint/face), and tap **Engage**. Live classes show there with
a **Live** tag; they press **Join**, or type the join code from the big screen.

If a learner (or a company admin) signs in on the trainer portal by mistake, they get a
plain page that sends them to their company's site instead:

![Not a trainer](trainer-portal/6-learner-turned-away.jpg)

## For company admins

Admins still see every classroom and can read attendance, but the **Create classroom**
form and host controls are gone for them:

![Company admin on Engage](trainer-portal/7-admin-no-create.jpg)

To let someone run classes, give them the **Instructor** role under Members.

## How it is built (for developers)

- **One app, two hosts.** The trainer portal is the learner Angular build served on
  `trainer.<root>`. Every Engage screen a trainer needs already lives in the learner app,
  because learners join the same classes on the same pages; a separate app would copy
  them and drift. On that host the app narrows itself
  (`apps/learner/src/app/trainer/trainer-portal.ts`): company pick first, then only
  `/engage`, `/profile` and `/security`, and only instructors and superadmins.
- **The company comes from a remembered pick, not the address.** `TenantService`
  (`libs/auth`) reads it from `localStorage` (`forge.trainer.company`) on the portal
  host only. Sign-in, the `X-Forge-Tenant` header and the tenant guard then work exactly
  as on `<company>.<root>`. The platform (superadmin) password is still never accepted
  here: a company sign-in page only finds that company's members (master key off). A
  superadmin signs in at `/door` and is then signed in on the portal too.
- **Server rule.** `ENGAGE_HOSTS` in `backend/apps/accounts/permissions.py` (instructor;
  superadmins always pass). `HostView` and classroom creation use it; `StaffView`
  (attendance, boards, game sets) keeps `TENANT_STAFF`. `sessions.is_host` decides host
  controls in the live state and Zoom host role; `sessions.sees_every_room` keeps admin
  oversight.
- **Reserved name.** `trainer` is in `RESERVED_TENANT_IDS` (API) and
  `RESERVED_SUBDOMAINS` (web), so no company can take it.
- **Routing.** `deploy/vps/compose.yaml` gives the learner container a named Traefik
  router for `trainer.<root>` (priority 100, its own Let's Encrypt certificate), so the
  tenant wildcard never sees it.
- **No settings changes.** CORS already allows any single label under the root domain
  except the untrusted ones; the API's `ALLOWED_HOSTS` is the API host; passkeys belong
  to the root domain, so one passkey works on the portal too.

Local dev: run the API on 8010 and `nx serve learner`, then open
`http://trainer.localhost:4200` (rootDomain is `localhost` in dev).

## Server steps (Jay)

DNS: **nothing to add.** The wildcard `*` A record at Bluehost already answers for the
portal: on 2026-12-16 `trainer.soteriaforge.online` resolved to `162.214.173.240`. Only if
the wildcard is ever removed, add an A record: host `trainer`, points to
`162.214.173.240`, TTL 4 hours.

After the PR is merged, in the Coolify terminal (Servers > localhost > Terminal):

```bash
# 1. Make sure no company already uses the id "trainer" (expect no output).
cd /opt/soteriaforge/deploy/vps
docker compose exec -T db psql -U forge -d forge -tAc "select id from tenants_tenant where id='trainer'"

# 2. Deploy main (only if .env is there; never deploy without it).
cd /opt/soteriaforge
test -f deploy/vps/.env && bash deploy/vps/deploy.sh

# 3. Check the portal answers over https (the certificate can take a minute).
curl -sI https://trainer.soteriaforge.online | head -1
```

If step 3 still fails after a few minutes with a certificate error, run
`docker restart coolify-proxy` so Traefik asks Let's Encrypt again.

## Notes

- **Zoom:** the Meeting SDK joins from any of our hosts; the Zoom General app's redirect
  URL (`https://app.soteriaforge.online/engage`) does not need to change.
- **Mac presenter (Forge Immersive):** uses the same API, so a company admin there now
  gets "Your role can't do this" when starting a class.
- **Co-hosting:** any instructor of the company can drive a live session, not only the
  one who started it (so a second trainer can take over). Only the starter is the Zoom
  host.
