# Site profile: make a generic course fit your plant

Some courses, such as **Forge Manufacturing**, are written for any plant. Where a
lesson needs a fact that only your plant knows (who to call, where to meet), it holds
a placeholder. The **Site profile** page is where you fill those facts in. Learners
then see your wording inside the lessons.

If you leave a field blank, learners see a safe generic line instead, such as
"the spot marked on your posted evacuation map". Nothing breaks while it's empty.

## Who can do this

| Role         | Can see the page    | Can save                 |
| ------------ | ------------------- | ------------------------ |
| Tenant admin | Yes                 | Yes                      |
| Instructor   | Yes                 | No (Save shows an error) |
| Superadmin   | Yes, for any tenant | Yes                      |
| Learner      | No                  | No                       |

## Fill in your site profile

1. Sign in to the **admin app** as a tenant admin.
2. In the left menu, click **Site profile** (just under **Branding**).
3. For each field, type your plant's fact. The grey text in the box and the line
   under it show what learners see if you leave it blank.
4. Click **Save**. You see "Saved. Learners see it on their next lesson."
5. To go back to the generic wording for a field, clear it and click **Save** again.

Each field holds up to 200 characters. Extra spaces and line breaks are tidied up.

## The fields

| Field                                    | Used in                                      | Example                                               |
| ---------------------------------------- | -------------------------------------------- | ----------------------------------------------------- |
| How to report a hazard or near miss      | L1 OSHA, L14 Safety programs                 | Use the Forge app's report button, or tell your lead. |
| Safety contact                           | L14 Safety programs                          | Maria Lopez, EHS manager, ext. 214                    |
| Emergency number                         | L3 Exits and fire, L4 Electrical, L12 HazMat | Dial 911, then call the guard shack at ext. 5000      |
| Evacuation assembly point                | L3 Exits and fire                            | North parking lot, by the flagpole                    |
| Where to find safety data sheets         | L6 HazCom, HazCom: Your Right to Know        | The SDS binder in the maintenance office              |
| Where the written HazCom program is kept | HazCom: Your Right to Know                   | Blue binder in the EHS office                         |
| Spill kit locations                      | L12 HazMat and dust                          | Yellow cabinets by docks 2 and 6                      |
| Confined space rescue call               | L13 Confined spaces                          | Radio channel 1, then ext. 5911                       |
| State the site is in (two letters)       | Which state-only courses are listed (below)  | CA                                                    |
| Where to get a copy of the WVPP          | Workplace Violence Prevention: California    | Front office binder, or the Safety intranet page      |
| Who knows the workplace violence plan    | Workplace Violence Prevention: California    | Maria Lopez, EHS manager, ext. 214                    |
| How to report violence or threats        | Workplace Violence Prevention: California    | Tell your lead or call security at ext. 5000          |
| How the site raises the alarm            | Workplace Violence Prevention: California    | Red button under the counter, or page "Code Silver"   |
| How to ask for the incident log/records  | Workplace Violence Prevention: California    | Email HR, or hand a written request to the front desk |

## Courses for one state (California)

Some courses teach one state's law: **Hazard Communication: California** and
**Workplace Violence Prevention: California**. If you set **State the site is in**
to `CA`, your learners see them. If you set another state, such as `NV`, learners
don't see them in their course list or folders. If you leave it blank, everyone sees
them, marked "California sites".

Admins and instructors always see every course. If your company has a few people who
work in California but your site profile says another state, assign the course to them
(Training matrix or Assign): anyone enrolled keeps seeing it.

## Check it worked

1. Open the learner app as a learner enrolled in Forge Manufacturing.
2. Open **L3 Exits and fire**.
3. On the evacuation slide, the assembly point line shows your wording.

Changes show the next time a learner opens a lesson. Lessons a learner saved for
offline use may keep the old wording until they are opened online again.

## For course authors

Write a placeholder as `{{site.<field>}}` in any slide text, for example
`At your site: meet at {{site.assembly_point}}.` The field names are:
`report_method`, `safety_contact`, `emergency_number`, `assembly_point`,
`sds_location`, `hazcom_program_location`, `spill_kit`, `rescue_number`, `wvpp_location`,
`wvpp_contact`, `wvpp_report`, `wvpp_alert`, `wvpp_records` (`site_state` only drives the
listing). An unknown name shows as blank, and a
test (`backend/tests/test_site_profile.py`) fails if a Forge Manufacturing lesson
uses one.

## For developers

- Values live on `Tenant.site_profile` (JSON). Field list and fill logic:
  `backend/apps/tenants/site_profile.py`.
- API: `GET` / `PUT /api/tenants/<tenant_id>/site-profile` with `{"values": {...}}`.
  Every save is written to the audit log as `tenant.site_profile.set`.
- Placeholders are filled when the learner's published deck is served
  (`PublishedDeckView`), so the stored course stays generic.
