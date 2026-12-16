# Error log: how to use it

Forge keeps a log of every error people run into, **filed under their organization**
(tenant). Each organization's admins see their own organization's errors. Soteria Forge
(the platform console) sees every organization's, plus errors that happened before
anyone signed in.

Two kinds of error are logged:

- **Forge server**: the server failed while answering a request. The person saw
  "Something went wrong" or a page that didn't load.
- **App crash** (Learner portal, Admin app, Platform console): the screen itself broke on
  the person's device, for example a button that did nothing.

Email addresses, passwords and other secret-looking values are blanked out before an
entry is saved. Web addresses are stored without anything after the `?`.

## For organization admins (admin app)

### 1. Open the error log

On the admin home page, choose the **Error log** card.

![Error log card on the admin home page](error-log/errors-1-dashboard-card.png)

### 2. Read the list

Newest errors are at the top. The line above the filters counts the errors in the period:
all errors, the last 24 hours, server errors and app crashes. Each card shows when it
happened, the error's name and message, where it happened (orange **Forge server** or the
app's name), the page, and who was signed in.

![Error log for one organization](error-log/errors-2-admin-log.png)

### 3. Not sure what a card means? Open "How to read this page"

The page explains itself in five short steps.

![How to read this page, opened](error-log/errors-3-how-to-read.png)

### 4. Open an error and copy it for support

Click a card to see the request, the request ID, the device and the error ID. Choose
**Copy for support** and paste it into a support ticket. Soteria Forge can then find the
exact error.

![An error opened, with Copy for support](error-log/errors-4-admin-open.png)

### 5. Filter and search

- **Period**: last 24 hours, 7, 30 or 90 days.
- **Where**: everywhere, Forge server only, or app crashes only.
- **Search**: a word from the message, a page such as `/lessons`, or a request ID.

![Only app crashes](error-log/errors-5-admin-filter.png)

It works the same on a phone. This is a folded iPhone Duo:

![Error log on a folded iPhone Duo](error-log/errors-6-duo-folded.png)

## For Soteria Forge (platform console)

### 1. Every organization in one list

Open **Error log** on the console home page (or go to `/errors`). Each card shows the
organization's Tenant ID and name. Use **Organization** to see one organization, or
**No organization (signed out)** for errors from before sign-in.

![Platform console error log](error-log/errors-7-console-log.png)

### 2. Technical detail

Opening a card in the console also shows the traceback (the server's or the app's own
record of where the code failed). Only the platform console shows it, because it names
internal code.

![Traceback in the platform console](error-log/errors-8-console-traceback.png)

On an open iPhone Duo:

![Console error log on an open iPhone Duo](error-log/errors-9-duo-open-console.png)

## Using it with support tickets

1. A learner opens a support ticket: "the lesson won't load".
2. Open the error log, search for the learner's page (for example `/lessons/14`) or look
   for their name around the ticket's time.
3. Open the error and choose **Copy for support**. Paste it into your reply or your own
   ticket to Soteria Forge.

## How long entries are kept

90 days, then the daily clean-up (`purge_expired`) deletes them. To change it, set
`FORGE_ERROR_LOG_RETENTION_DAYS` on the server.

## Technical notes

- Backend: `backend/apps/errorlog`. Table `errorlog_errorevent`, protected by row-level
  security like other tenant tables.
- Server errors are caught with Django's `got_request_exception` signal (any request that
  ends in a 500). The tenant comes from the request's database scope, so a superadmin
  working inside an organization is filed under that organization.
- App crashes: each app's global error handler posts to `POST /api/errors/report`
  (`provideForgeErrorLog` in `libs/ui`), at most 10 different errors per page load,
  throttled to 60 an hour per person and 20 an hour per signed-out address. Failed API
  calls aren't reported from the app, because the server already logged them.
- Reading: `GET /api/errors` (tenant admins: own tenant; superadmins: all, `?tenant=`,
  `?tenant=none`, `?source=server|app`, `?days=`, `?q=`, `?offset=`) and
  `GET /api/errors/<id>` (traceback for superadmins only). Learners and instructors
  can't read the log.
- Sentry (when `SENTRY_DSN` is set) still gets the same errors. The Forge log is the copy
  each organization can see.
