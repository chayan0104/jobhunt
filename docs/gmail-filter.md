# Gmail filter — move job-application mails into a folder (label)

Goal: all "application submitted / received" mails from companies and ATS
systems (Workday, Greenhouse, Lever, etc.) leave the Primary inbox and land
in one label, while everything else — bank alerts, marketing, OTP codes,
interview invites — stays in the inbox.

In Gmail a "folder" is a **label**. Suggested name: `Jobs/Applications`.

> I can't create the filter inside your Gmail account from here — paste the
> queries below into Gmail's filter form (2 minutes). The exact strings are
> saved in this file so you don't have to retype them.

## Filter 1 — by subject wording (catches most apply mails)

Leave From / To / Subject empty. Paste this into **Has the words**:

```text
subject:("your application" OR "your applications" OR "application received" OR "thank you for applying" OR "thanks for applying" OR "application confirmation" OR "application submitted" OR "successfully applied" OR "thank you for your interest in joining" OR "creating your application") -from:shine.com -"security code" -"verification code"
```

Why the exclusions:

- `-from:shine.com` — Shine digests ("Your applications on Shine for …")
  stay in the inbox; they are summaries, not company confirmations.
- `-"security code"` / `-"verification code"` — Greenhouse/ATS one-time
  codes (e.g. "Security code for your application to Coinbase") must stay
  visible in the inbox while you are mid-application. Filter 2 below has
  the same exclusions in its **Has the words** field.

## Filter 2 — by sender (ATS systems whose subject wording varies)

Paste into the **From** field:

```text
greenhouse.io, lever.co, ashbyhq.com, smartrecruiters.com, myworkdayjobs.com, workday.com, icims.com, taleo.net, brassring.com
```

Paste into **Has the words**:

```text
-"security code" -"verification code"
```

This catches mails from Workday (`WorkdaySystemDoNotReply@…`), Greenhouse,
Lever, Ashby, SmartRecruiters, iCIMS, Taleo, BrassRing even when the subject
doesn't use the phrases in Filter 1 (e.g. a company's own `…@globalrecruiting`
domain still needs Filter 1 — that one is caught by "Thank you for applying").

## Actions to tick (same for both filters)

- [x] Skip Inbox (Archive it) — moves it out of Primary
- [x] Apply the label: `Jobs/Applications` (create new label if asked)
- [x] Mark as read — only for Filter 1; for Filter 2 leave unticked if you
      want ATS scheduling mails to stay unread (see OTP note above)
- [x] Never send it to Spam
- [x] Also apply filter to matching conversations — tick this the first
      time so existing mails like the ones in the screenshot are filed too

Do **not** tick Delete, and do not make a filter on `From: no-reply` alone —
that is what pulls in unrelated mail (bank KYC alerts, marketing).

## How to create it

1. Gmail → click the sliders/tune icon in the search box (right end).
2. Paste the Filter 1 query into **Has the words** → click
   **Create filter** (bottom right).
3. Tick the actions above → **Create filter** again.
4. Repeat steps 1–3 with the Filter 2 sender list in the **From** field.

Tip: paste a query into the search box first and press Enter to preview
exactly which mails it matches before creating the filter.

## Expected result for the screenshot mails

| Mail | Goes to Jobs/Applications? |
| --- | --- |
|---|---|
| Workday — "Your Application - LSEG…" | Yes (Filter 1 + 2) |
| Wipro — "Thank You for Creating Your Application Form!" | Yes (Filter 1) |
| no-reply — "Thank you for your interest in joining Reddit" | Yes (Filter 1) |
| no-reply — "Thank you for applying to Coinbase" | Yes (Filter 1) |
| globalrecruiting — "Thank you for applying to Nasdaq" | Yes (Filter 1) |
| Dr.Emily Grace — "New Application received for Electrical Engineer…" | Yes (Filter 1) |
| Greenhouse — "Security code for your application to Coinbase" | No — stays in inbox (OTP exclusion) |
| Shine.com — "Your applications on Shine for 15 December…" | No — digest exclusion |
| IDFC FIRST Bank — "Complete Your Re-KYC…" | No — no application wording |
| Wellfound — "A job you love is waiting. Complete your profile…" | No — marketing, no application wording |
| me — "1 job worth your time — 15 Dec 2026" (job-agent digest) | No — no application wording |

## Caveats / maintenance

- Interview invites usually have subjects like "Invitation to interview" /
  "Next steps", so they stay in the inbox. If one ever gets filed by
  Filter 1, add `-subject:interview` to the Filter 1 query.
- Rejection mails ("Update on your application…") **will** be filed under
  the label too — that is intended; they are application mail. Make a
  separate `Jobs/Rejected` filter later if you want them split out.
- Missed a company? Open one of its mails → ⋮ menu → **Filter messages
  like these**, and add its domain to Filter 2.
