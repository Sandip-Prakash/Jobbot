# Jobbot (v2: Handoff v2 spec)

Finds new postings within minutes, filters with hard guardrails, scores fit, builds a one-page Cornell-format resume with **your own engine**
(`resume_engine/build_cornell.py`, JSON spec per role), prepares form answers and a warm outreach email, and logs everything to Notion.
Spec: `docs/SPEC_v2.md`. **It starts in Phase 1 (dry run): nothing is submitted or sent.**

| Phase | Behavior | Set with |
|---|---|---|
| 1 Dry run (3-5 days) | Everything runs. Resume, form answers, email draft, Apollo contact logged to Notion. Nothing submits or sends. | `JOBBOT_PHASE=1` (default) |
| 2 One-click approval | Score 7+ rows are fully prepared. You set **Status = approved** in Notion; the next cycle submits, then emails. | `JOBBOT_PHASE=2` |
| 3 Auto | 7+ with no flags submits itself on Ashby/Greenhouse/Lever. Flagged -> review. | `JOBBOT_PHASE=3` **and** `phase3_approved_by_sandip: true` in `config/guardrails.yaml` |

Workday is never submitted in any phase. Consulting roles are never auto-applied.

## What YOU need to do (Handoff section 12)
1. **Keep this repo private** (resume facts, phone, email). Add GitHub **Actions secrets** (see `.env.example`): `ANTHROPIC_API_KEY`, `APOLLO_API_KEY`, `NOTION_TOKEN`, `NOTION_DATABASE_ID`, `GMAIL_*`, `NOTIFY_EMAIL`.
2. **Notion**: create an integration, share a page with it, then `python -m jobbot.cli init-notion --parent <page id>` creates the review-queue database; put the id in `NOTION_DATABASE_ID`.
3. **Gmail on sb2774@cornell.edu**: create a Google Cloud OAuth client (Desktop), enable the Gmail API, run `python scripts/gmail_auth.py` signed in as your Cornell account. If Cornell Workspace blocks the app, `preflight` stops with "GMAIL BLOCKED" and the agent will **not** use another mailbox.
4. **Confirm `active_threads`** in `config/guardrails.yaml` (28 companies copied from the spec) and **fill `excluded_targets`** (your top 10-15). Add more names to `blocklist` for the "and similar large companies" part; the agent can't guess those.
5. **Approve the drafted bullets** in `config/facts_bank.yaml` (see below), and the PMM / Creative resume bases (`samples/`).
6. **Add job boards**: Ashby / Greenhouse / Lever slugs in `config/companies.yaml`.
7. Run workflow **jobbot** (Actions tab) with phase 1. Review 10 dry-run entries in Notion before touching phase 2. (I could not run live discovery here: this sandbox cannot reach the job-board hosts.)

## Resume bases (drafted from section 11, for your approval)
`samples/pmm`, `samples/pm`, `samples/creative` are real builds. **`pm.json` bullets are marked approved.** Everything I wrote myself is `approved: false`:
`arya-agents-pmm`, `arya-kit`, `arya-email`, `mil-won`, `mil-nurture`, `mil-sumangali`, `mil-tata`, `spi-putchi`, `spi-testing`, `kut-launch`,
plus the PMM/Creative **titles** and **summaries**, and the Skills vocabulary. Phase 1 uses them (and labels it); **phases 2-3 refuse to use unapproved bullets**. Flip `approved: true` once you've read each.

## Where each rule lives (all covered by tests; `python -m pytest`, 175 tests)
| Spec | Code |
|---|---|
| No-sponsorship skip / "currently authorized" -> review / US-person, ITAR, clearance / contract, 1099, part-time / pay < $120K / remote -> review | `filters.py` |
| Blocklist, active-thread flag text, top-target exclusion, 30-day same-company, 15-20/day, ~25 emails/day, never twice | `filters.py`, `state.py`, `pipeline.py` |
| Scoring: years vs 5 / 7+, 10+ drop, domain gap -2/review, people-mgmt flag, +1 bonus | `scoring.py` (LLM extracts facts; adjustments are code) |
| Fixed answers, upper-middle salary, EEO decline, relocation yes | `answers.py` + `profile.yaml` |
| Stops: CAPTCHA, login wall, work samples / portfolio / video / "share a thread", story questions | `answers.py`, `apply/forms.py` |
| Never invent: Adobe, Canva, hands-on Google/LinkedIn Ads, HubSpot cert, channel management, 30+ GTMs, 6.5M vehicles, 20+ brands, 8+/10+ years | `grounding.py`, `profile.yaml` |
| Email: 4 sentences, <90 words, no em-dashes/fluff/sponsorship/relocation, 1-2 grounded numbers, "I've applied", 15 min, no repeated sentences, lead number by job emphasis | `outreach.py` (a failing draft is never sent; no LLM key = no draft) |
| Sends only from sb2774@cornell.edu; stops if mailbox differs/blocked | `outreach.verify_sender` |
| Notion row per posting, statuses prepared -> approved -> submitted -> emailed -> replied, daily summary row | `notion.py` |

## Not verified / known limits
- **Form filling is tested on mock forms only**, never on live Ashby/Greenhouse/Lever. It holds on captchas, emailed security codes, custom dropdowns it can't drive, and any required field it can't answer. Judge it by the dry-run screenshots (run artifact).
- **Discovery parsers** follow the documented APIs but were not run live. Built In / career pages (JSON-LD) are best effort, off by default. **Wellfound, YC Work at a Startup and Welcome to the Jungle are not implemented** (login / bot protection).
- **Apollo free plan** may not allow API people-search or email reveal. The agent never guesses emails: no verified email = `no_contact`.
- Notion PDF attachment uses the File Upload API (untested); the row also links the Actions run artifacts.
- Email "warmth" depends on the LLM; the validator checks structure/facts, not tone. The opener's detail comes only from the job description (it can't know what the contact wrote).
- Seen store is JSON on the `jobbot-state` branch (not SQLite). E-Verify can't be checked automatically.
- GitHub Actions cron can lag several minutes.
