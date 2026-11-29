# Handoff: Build Sandip's Job Application Agent (v1), Final Spec

You're picking up a project that has already been planned in detail. Nothing is coded yet.

Build v1 from this spec, starting in **dry-run mode**. Ask Sandip only for the inputs in section 12; everything else is decided.

Two files come with this spec:
- `build_cornell.py`: the resume generator.
- `pm.json`: an example resume spec.

Use them as the resume engine.

---

## 1. Who I am

- **Name:** Sandip Prakash (full name Sandip Prakash Badrappan). Cornell MBA '26 (Distinction, Top 10%, GPA 3.9).
- **Experience:** **5 years in marketing/GTM** and **7+ years in total** including GM engineering. Never write "8+" or "10+".
- **Target roles:**
  - Product Marketing (PMM)
  - GTM / product strategy
  - Product Manager
  - Creative AI roles: creative strategist, creative technologist, creator marketing, forward-deployed creative
- **Work authorization:** on **F-1 STEM OPT** and **will need H-1B sponsorship**. Open to relocating anywhere in the US.
- **Contact on every application, and the sending address for all outreach:** **sb2774@cornell.edu**.
- **LinkedIn:** linkedin.com/in/sandipprakash/
- **Phone:** (646) 419-9590

## 2. Goal

Being one of the first ~10 applicants gets much better results. The agent should:
1. Find new matching postings within minutes of publication.
2. Filter them with the hard guardrails in section 4.
3. Score fit honestly.
4. Build a tailored one-page resume.
5. Prepare and (once approved) submit simple ATS forms.
6. Send one warm, personal email to the hiring manager.
7. Log everything to a Notion review queue.

## 3. Pipeline (runs every 15–30 min)

1. **Discover** new postings from:
   - Ashby, Greenhouse and Lever public job-board APIs.
   - Built In: NYC, SF, Boston, Seattle, Chicago, Austin and LA.
   - Wellfound, YC Work at a Startup, and Welcome to the Jungle (formerly Otta).
   - The monthly Hacker News "Who's Hiring" thread.
   - Career pages of target companies.
   - Workday: **discovery only**, never submit.
   - **Never sign in to LinkedIn, and never scrape it.**
2. **De-duplicate** against a "seen" store (SQLite in the repo, or the Notion database). Never process the same company + role twice.
3. **Filter** with the hard guardrails in section 4.
4. **Score** fit from 0 to 10 (section 5).
5. **Route** (section 6).
6. **Tailor** a one-page resume (section 8).
7. **Prepare form answers** (section 7).
8. **Prepare the outreach email** (section 9).
9. **Log** every action (applied, held, dropped, flagged, emailed) to Notion (section 10).

## 4. Hard guardrails

**Work authorization**
- **Skip** any role that explicitly says no sponsorship. Phrases that mean skip:
  - "unable to sponsor"
  - "sponsorship is not available"
  - "must be authorized to work without sponsorship now or in the future"
  - "not able to support visas"
- If a posting says "must be currently authorized to work in the US", send it to the review queue; don't skip it.
- If sponsorship isn't mentioned, it's fine to proceed.
- **Always answer "Yes"** to "Will you now or in the future require sponsorship?"
- **Never** misstate work authorization. "Are you legally authorized to work in the US?" → Yes (STEM OPT).
- **Skip** roles that require U.S. Person status, ITAR, a security clearance, citizenship or similar.
- **Skip** contract, 1099, agency-contractor and part-time roles. STEM OPT needs a W-2 employer enrolled in E-Verify, at 20+ paid hours a week.
- **Skip** roles located outside the US.
- **Remote** roles → review queue (Sandip will check the OPT rules).

**Pay**
- **Skip** if the listed base pay tops out below $120K.
- If pay isn't listed, proceed.

**Companies**
- **Blocklist: never auto-apply or email.** Sandip contacts these himself:
  > Microsoft, Google, Apple, Amazon, Meta, OpenAI, Perplexity, Anthropic, Nvidia, Salesforce, Snowflake, Stripe, Netflix, TikTok/ByteDance, McKinsey, BCG, Bain, Goldman Sachs, JPMorgan, Morgan Stanley, and similar large companies.
- **Active-thread companies: don't apply.** Send a flag instead: *"New <Company> role posted. Held because your <referral/application/conversation> is in progress."*
  - Keep this list in an editable config file:
  > Chime, Brex, Hilton, Hinge Health, Gladly, Productboard, Cvent, Gusto, Letter AI, Zoom, Alcatraz, Hexmodal, Wispr Flow, Retell AI, Base44, Gen, Walmart, Pangram Labs, Samsung, Axon, Observe.AI, MedComm, Spaceti, Founder Collective, Basware, Veel, SAIL, Atomic Asher
- **Same company:** never apply twice to the same company + role. Never apply to the same company twice within 30 days without Sandip's approval.
- **Daily caps:** 15–20 applications and ~25 emails.

**Things the agent stops on (→ review queue)**
- CAPTCHA, login wall, or account creation. **Never try to bypass a CAPTCHA.**
- Any question it can't answer from the facts in this spec.
- Work samples, take-home exercises, portfolio links, video responses, or "share a Perplexity thread"-style tasks.
- "Why us?" or "Tell us about yourself" questions that need a personal story.

## 5. Scoring (0–10)

For every posting, build a table of **requirement → Sandip's evidence → gap**, using only the facts in section 11.
- **Years:** compare required years against 5 (marketing/GTM) and 7+ (total).
  - More than 2 years short → −2.
  - Roles needing 10+ years → drop.
- **Domain requirements:** a hard domain requirement (automotive PMM, digital banking, infra/security PMM to CIO/CISO buyers, life sciences) is **not** an automatic drop. Sandip got interviews from domain-specific roles such as Happen Bank.
  - Lower the score by 1–2, label it "domain gap", and **send it to the review queue rather than auto-applying**.
- **People management:** if the role needs 2+ years of managing people, flag it. He has ~1 year (28-person team at Millennial).
- **Location:** never penalize a US location. Just flag places outside major metros.
- **Bonus:** +1 for AI products, consumer or creative tools, B2B SaaS GTM, founding-marketer roles, or roles that name sponsorship as available.

## 6. Routing and rollout

| Phase | Behavior |
|---|---|
| **1. Dry run (first 3–5 days)** | Run everything; submit and send nothing. Log the full package (resume PDF, form answers, email draft) to Notion. |
| **2. One-click approval (next ~2 weeks)** | Scores 7+ are fully prepared, and Sandip approves each with one click in Notion. 5–6 → review queue. Under 5 → drop, with the reason logged. |
| **3. Auto mode (only after Sandip says so)** | 7+ with no flags → submit automatically on Ashby, Greenhouse and Lever. Anything flagged → review queue. |

**Workday** is never submitted, in any phase.

## 7. Form answers

**Fixed answers**
- Name: Sandip Prakash Badrappan. Email: sb2774@cornell.edu. Phone: (646) 419-9590. LinkedIn: linkedin.com/in/sandipprakash/
- Location: New York City metro (NJ); open to relocation.
- Sponsorship: **Yes**, will require it. Authorized to work now: **Yes** (STEM OPT).
- Salary:
  - With a posted band: the upper-middle of the band.
  - With no band: "$140,000–$160,000, flexible depending on scope."
- Years of experience: "5 years in marketing/GTM; 7+ years total including engineering".
- Demographic (EEO) questions: **"Decline to self-identify"** for all, unless Sandip gives other answers.
- Start date: "Within 2–3 weeks of offer".

**Writing rules**
- Short answers come only from the facts in section 11.
- **Never invent** a claim, number, tool or certification. These are NOT confirmed; never claim them:
  - Adobe Creative Suite, Canva
  - Hands-on Google Ads or LinkedIn Ads
  - HubSpot certification
  - Channel management
  - "30+ GTMs", "6.5M vehicles", "20+ brands", "10+ years"

## 8. Resume rules

Generate every resume with **`build_cornell.py`** and a JSON file per role (see `pm.json`). Don't edit DOCX files.

**Format (Cornell format)**
- Exactly one page.
- Centered section headings with no lines under them.
- Gray company descriptions; bold titles and dates; small round bullets; Calibri-style font, body about 10pt.
- After each build, check the page count is 1. If the resume spills onto a second page, **trim text; never shrink fonts or margins.**

**Order**
1. Summary (opens with the target job title)
2. Professional Experience: Arya Health → Millennial Labs → SPI Edge → Kutung Design Labs → General Motors
3. Entrepreneurship & Consulting Projects: Steward, Samsung TV Plus
4. Education
5. Leadership & Initiatives
6. Additional (Skills, Languages, Interests)

**Bullets**
- A number in every bullet.
- At most 2 lines, and **the second line must fill more than half the width** (the generator warns "SHORT"). Otherwise cut it to one line or add a true detail.

**Titles:** role-relevant title first, official title in brackets.

| Company | Title format | Dates |
|---|---|---|
| Arya Health | Product Marketing & Growth (<function>) | Aug 2026 – Nov 2026 |
| Millennial Labs | <relevant title> (Head of Business & Marketing Strategy) | Jun 2024 – May 2025 |
| SPI Edge | <relevant title> (Project Manager, AI Product) | Jan 2023 – Jun 2024 |
| Kutung Design Labs | Co-Founder (Unhide) & Growth Strategist | Jan 2021 – Dec 2022 |
| General Motors (via KPIT) | Software Engineering (Embedded Systems) | Jun 2018 – Dec 2020 |
| Steward | Co-Founder | 2025 – 2026 |
| Samsung TV Plus | Product Management Consultant, Cornell BigCo Studio | Jan 2026 – May 2026 |

- Only use a bracketed function Sandip actually did.
- Millennial description: "Marketing agency; clients from startups to the $180B+ Tata Group".

**Base resumes by role family**

| Role family | Base | Lead with |
|---|---|---|
| PMM / GTM | PMM base | Arya positioning & sales kit, AI agents, Millennial GTM & ROAS |
| Product Manager | `pm.json` | AI agents shipped, the ad-intelligence workflow, Level Up conversion, the SPI tool, Samsung discovery |
| Creative strategist / creative technologist | Creative base | Ad-intelligence workflow, ROAS via creative testing, 28-person creative team, Sumangali reel |
| Consulting | Never auto-applied | — |

- **Tailoring:** rewrite the summary, swap in the bullets that best fit the job, and rewrite the Skills line using the job description's keywords. Use only section 11 facts.
- **File name:** `Sandip_Prakash_Resume_<Company>_<Role>.pdf`. Never use another company's name.

## 9. Outreach emails

**Sending**
- Send from **sb2774@cornell.edu**. Use Gmail API OAuth on the Cornell Google account.
- **Verify early that Cornell's Google Workspace allows OAuth for this app.** If it's blocked, stop and tell Sandip. Don't silently switch to another account.

**Recipient**
- **One person per role:** the hiring manager. If Apollo can't find them, the recruiter instead.
- Apollo free plan to start.
- Never email blocklisted companies, active-thread companies, or Sandip's top 10–15 targets.

**Tone: warm, human, specific.** It should read like a note from a curious person, not a mass mailing.

**Structure** (4 short sentences, under 90 words):
1. **Warm, specific opener** that shows Sandip actually looked: one detail from the role, their product, or something the person wrote or launched.
2. **A line only Sandip could say,** plus his **strongest matching number**. Use 1–2 numbers, told as a story (e.g. "used to debug embedded code at GM; now I build AI agents and market them").
3. **Why it matters to them.** Connect his number to the job's main need.
4. **"I've applied,"** then: "Would you be open to 15 minutes to learn more?" (or "15 min to learn more?").

**Rules**
- Vary wording every time; no two emails share more than one sentence.
- Never mention sponsorship, relocation or visas.
- Never use "I'm passionate about…", "I'd love to leverage…", "synergy" or similar fluff.
- No em-dashes.
- Subject line: short and specific, e.g. "Your first PMM hire", "Re: Growth Marketing role at <Company>".

**Pick the number that matches the job (see section 11):**

| Job emphasis | Lead number |
|---|---|
| Founding or first marketer | "As Arya Health's first product marketer, I built its positioning, sales kit & AI agents that cut GTM production 80%" |
| Sales / pipeline | "won 12 of Millennial Labs' 15 clients, owning pitch to close" |
| Growth / performance | "lifted client ROAS from ~2x to 7x" / "~3x revenue for Level Up through tested enrollment funnels" |
| Customer insight / research | "led 2,500+ customer interviews across 6+ industries" |
| AI / technical product | "ex-GM engineer (12,000+ test cases at 99.99% accuracy) who now builds AI agents" |
| Creative / content | "one campaign reel hit 15M views in 15 days" / "built an AI ad workflow that took research-to-ad from a week to ~2 hours" |
| Team / leadership | "led a 28-person team with full P&L ownership" |

**Examples (vary the structure; never copy them word for word)**

> Hi Priya, I loved how your launch post framed onboarding as a "first five minutes" problem. I was Arya Health's first product marketer, and the positioning, sales kit and AI agents I built cut our GTM production time 80%. You're building product marketing from scratch, which is exactly the part I enjoy most. I've applied; would you be open to 15 minutes to learn more?

> Hi Marcus, a growth role that owns both the funnel and the story is rare, and it's exactly how I like to work. At Millennial Labs I won 12 of our 15 clients and lifted their ROAS from ~2x to 7x through creative testing. I'd love to bring that test-and-learn habit to <Company>. I've applied; 15 min to learn more?

## 10. Notion review queue

**One row per posting:**
- Company, role, URL, source, posted time, location, pay range, sponsorship text found
- Score (0–10), requirement → evidence → gap table, flags
- Route (auto / approve / review / dropped / held-active-thread), with the reason
- Resume PDF (attached or linked), form answers, email draft, recipient name, title and email
- Status: prepared → approved → submitted → emailed → replied
- Timestamps

**Daily summary row:**
- Postings found, filtered, prepared, submitted and emailed.
- The top 3 to review first.

## 11. Verified facts (the only claims allowed)

- **Arya Health** ($25M-funded Series A healthcare AI), Aug–Nov 2026:
  - First product marketer.
  - Positioning & sales kit for 8 AI workflows (one-pagers, battlecards, case studies, decks, ROI calculator).
  - AI agents (Claude, GitHub, Vercel, HubSpot) cut GTM production time 80% (7–10 days to ~2) and account research 83%.
  - ROI models across 120+ customers: est. $5M+ annual customer value, 60% less scheduling effort, 15% recovered care hours.
  - AI ad-intelligence workflow: analyzes 6–9 competitors' ads, extracts the winning creative formula, writes scripts with compliance & legal checks, produces on-brand ads. Cut research-to-ad time from ~1 week to ~2 hours. It shipped; there is no performance data.
  - HubSpot pipelines; email campaigns with ~27% open rate.
- **Millennial Labs**, Jun 2024 – May 2025:
  - Won 12 of 15 clients (pitch, proposal, pricing, close).
  - 28-person team with company-wide P&L ownership; loss to profit; 85% client retention.
  - GTM for 10+ clients; ROAS ~2x to 7x on Meta & Google.
  - Level Up conversion for 1 year (VWO-tested funnels, CAC/LTV): ~3x revenue.
  - Pricing experiments: ad spend 10x as revenue tripled.
  - Mailchimp & HubSpot nurture workflows "supporting" $2M+ in client revenue (never "drove").
  - Sumangali store launch across 3 teams: 15M views in 15 days, the store's highest-ever revenue.
  - Tata Group marathon film: screenplay & direction.
- **SPI Edge**, Jan 2023 – Jun 2024:
  - 2,500+ customer interviews across 10 cities, 6+ industries & 5 languages; advised founders of 6 ventures.
  - Found that 80% of a toddler brand's repeat buyers chose it over rivals → repositioned it from sustainability to loyalty before its ₹2.1 crore Shark Tank India raise.
  - Employee #1; sold SPI's services.
  - OpenAI interview-analysis tool: ~200 → 1,000+ interviews per study, 92% less analysis time, adopted in 5 of 6 studies.
  - Testing framework with 25+ founders.
  - Putchi lifecycle campaigns drove 10%+ of purchases.
- **Kutung / Unhide**, Jan 2021 – Dec 2022:
  - Launched a D2C footwear brand 0→1 in 100 days across 5 cities; 60% YoY revenue growth.
  - LinkedIn reach 7.5x in 3 months with zero budget.
  - Newsletter with a 32% open rate.
  - Amazon & Flipkart launch.
- **General Motors (via KPIT)**, Jun 2018 – Dec 2020: top 1% of 1,000+ hires; 12,000+ test cases at 99.99% accuracy (Python, CANoe, UDS, HIL); UIs used by 20,000+ Cummins engineers.
- **Steward**, co-founder: 30+ landlord interviews; ICP, PRD, MVP scope, pilot pricing; v1 shipped across 2 pilot properties.
- **Samsung TV Plus** (250M TVs), Cornell BigCo Studio: 5 personas, 4 competitive teardowns, 50+ opportunities → 4; business case selected for implementation.
- **Education:**
  - Cornell SC Johnson MBA 2026: GPA 3.9; Distinction (Top 10%); Dean's List; Merit Scholar; VP Marketing & Events; TA for 7+ courses (~400 students).
  - Shiv Nadar University, B.S. Electrical & Electronics Engineering 2018: GPA 3.67; 75% merit scholarship; Best Young Researcher (Springer-published).
- **Leadership:**
  - Founded the Cornell Tech Yoga Club (60–70 students); certified yoga instructor with 300+ students trained.
  - Government COVID war room: 5,000+ oxygen units across 9 cities.
  - Growth Lab: 350 students across 7 districts.
  - Curated TEDx Gateway.
  - Unslop: open-source LLM skill, adopted by Millennial Labs.
- **Languages:** English & Hindi (full professional); Tamil (native); Kannada (fluent).

## 12. What you need from Sandip

1. Apollo API key
2. Gmail API OAuth on **sb2774@cornell.edu** (check the Workspace allows it)
3. Notion integration token, and the review-queue database (or permission for you to create it)
4. Confirmation of the active-thread list (section 4)
5. The PMM and creative resume JSON bases (built from section 11; you can draft them for his approval)

## 13. Parked for v2 (don't build now)

- Emailing recruiters at blocklisted big companies.
- Emailing several people per role (recruiter + hiring manager + skip-level).
- LinkedIn of any kind.

## 14. First step

1. Propose the file structure and stack (e.g. Python, cron on GitHub Actions or Vercel, SQLite for "seen").
2. Build the **dry run:** discover → de-dup → filter → score → tailored resume PDF → form answers → email draft → Notion log.
3. Show Sandip 10 sample dry-run entries before any approval or submission is enabled.
