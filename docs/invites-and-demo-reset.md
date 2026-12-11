# Invite people and reset the demo (platform console)

Two new tools in the platform console (the superadmin app):

- **Invite people**: add anyone to any organization with the role they need. They get a
  one-time link to set a password. Forge can email it, or you copy and paste it into a
  text, chat or your own email. Email isn't set up on the server yet, so for now you'll
  copy the link.
- **Reset demo**: puts the demo company (Granite Peak Distribution, `demo`) back to its
  starting story after people have played with it.

There's also a new **Demo tester** role, offered only for the demo company.

---

## 1. Open Invite people

Sign in to the platform console. Choose **Invite people** in the menu, or the **Invite**
button next to an organization on the **Tenants** page. The demo organization also has a
**Reset demo** button there.


## 2. Pick the organization, then fill in the person

1. **Organization**: pick from the list. Demo organizations say "· demo".
2. **Email**: the person's email. **Name** is optional; it's used in the message.
3. **Role**: pick one. Each choice says what the person can do.
   - **Admin**: runs the organization in the admin app.
   - **Instructor / supervisor**: live classes, practical sign-offs, their crews.
   - **Learner**: takes courses in the learner app.
   - **Demo tester** (demo organization only): see step 3.
4. **Also email the invite**: leave it ticked. While email isn't set up on the server,
   the note under it says so and nothing is sent; you'll copy the link instead.
5. Choose **Create invite**.


## 3. Inviting someone to try the demo (Demo tester)

Pick the demo organization, then **Demo tester**. Choose how long their access lasts
(3, 7, 14 or 30 days).

A demo tester:

- sees the admin app (dashboards, matrix, reports, courses) and can use the learner app;
- **can't add, change or remove people**, so your demo logins on the sign-in sheet keep
  working (they get a clear message if they try);
- doesn't have to set up an authenticator app (the demo holds only made-up people);
- can't sign in after their days run out. You can end it sooner with **End access**.


## 4. Copy the link and send it

After **Create invite** you get:

- a note saying whether an email went out;
- the **Invite link** with a **Copy link** button (the link works once);
- a ready-made **Message to paste** with the link and where to sign in afterwards, and a
  **Copy message** button.

Paste it into a text, iMessage, Teams, or your own email. Admins and demo testers sign in
at the organization's admin address (for the demo: `demo.admin.soteriaforge.online`);
learners at the learner address (`demo.soteriaforge.online`). The message says which.


The same works for any organization and role, for example a learner at a customer:


## 5. People who haven't accepted yet

Under **Waiting to accept** (and **demo testers** for the demo) you'll see each person:

- **New link**: makes a fresh link if they lost theirs. The old link stops working.
- **Cancel invite**: takes back an invite they haven't used.
- **End access**: ends a demo tester's access now.

If you invite an email that already has an account there, Forge tells you and points you
to **New link** (or, if they already set a password, to **Forgot password** on the sign-in
page).

## 6. Reset the demo

At the bottom of Invite people for the demo organization (or **Reset demo** on the
Tenants page) is **Reset the demo**.

1. Choose whether to **keep demo testers' access** (ticked: prospects you invited can
   still sign in; their own clicks are still cleared).
2. Type `demo` in the box. This is so a reset is never one stray tap.
3. Choose **Reset demo**. It takes a few seconds.


What a reset does:

- **Clears what people did**: progress, quiz attempts, XP, badges, streaks, practical
  evaluations, live classes, arcade scores, coach questions, training assignments.
- **Puts the 18 demo people back**: names, roles, pictures, active, sign-in locks cleared,
  and **the same passwords and PINs as your sign-in sheet**. If someone changed Alex's
  password during a demo, the reset puts the sheet's one back. No new passwords are made.
- **Removes people added during demos** (or signs them out for good if the audit log
  names them).
- **Hides courses someone built during a demo** (archived, not deleted).
- **Puts back the company name, colours and modules**, and keeps reminder emails off.
- **Writes the story again, dated from today**: Alex part way through forklift, Jordan
  the new hire, the failed-then-passed quiz, this week's leaderboard, and so on.

Kept as they are: support tickets, the error log, the email log and the audit trail (the
reset itself is in the audit log as "tenant.demo.reset").


Only a demo organization (plan "demo") can be reset. The database itself refuses to wipe
history for any other organization, and a customer organization can't be switched to the
"demo" plan.

## On iPhone Duo

The page is one column when folded, and the buttons are full width.



## For developers

- API: `backend/apps/tenants/invite_views.py` (`/api/tenants/<id>/invites`, `.../invites/<member>`,
  `.../invites/<member>/link`, `/api/tenants/<id>/demo-reset`), superadmin only.
- Reset: `backend/apps/tenants/demo.py`; reuses `seed_showcase`'s steps. `DemoBaseline` keeps the
  sign-in sheet's password hashes and when content was last loaded.
- Database carve-out: `backend/apps/tenants/migrations/0008_demo_reset.py`. XP and practical
  evaluations can be deleted only for a tenant with plan "demo", only inside
  `forge_demo_purge(tenant)` (SECURITY DEFINER; `ensure_app_role` grants EXECUTE).
- Demo testers: `Member.demo_tester` + `Member.access_expires_at` (accounts 0013); people admin
  blocked in `accounts/services.py` (`forbid_demo_tester`); exempt from MFA in `mfa.is_required`.
- Page: `apps/superadmin/src/app/pages/invites.component.ts`. Tests: `backend/tests/test_demo_invites.py`.
