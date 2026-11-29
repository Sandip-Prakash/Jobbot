import pytest
from jobbot import answers, grounding, outreach, config, scoring
from conftest import mkjob


def test_sponsorship_always_yes():
    for q in ("Will you now or in the future require sponsorship?", "Do you require visa sponsorship?"):
        assert answers.answer(q, ["Yes", "No"], mkjob()).value == "Yes"


def test_work_authorization_yes():
    assert answers.answer("Are you legally authorized to work in the United States?", ["Yes", "No"], mkjob()).value == "Yes"


def test_fixed_answers_from_spec():
    j = mkjob()
    assert answers.answer("How many years of experience do you have?", None, j).value == "5 years in marketing/GTM; 7+ years total including engineering"
    assert answers.answer("Earliest start date?", None, j).value == "Within 2–3 weeks of offer"
    assert answers.answer("Where are you currently located?", None, j).value == "New York City metro (NJ); open to relocation"
    assert "ecline" in answers.answer("Gender", ["Male", "Female", "Decline to self-identify"], j).value


def test_salary_band_upper_middle_and_fallback():
    assert answers.salary_pick(140_000, 180_000) == 168_000
    j = mkjob(); j.comp_min, j.comp_max = 100_000, 150_000
    assert answers.answer("Desired salary", None, j).value == "135000"
    assert answers.answer("Salary expectations?", None, mkjob()).value == "$140,000–$160,000, flexible depending on scope."


@pytest.mark.parametrize("q", ["Why do you want to work at Acme?", "Tell us about yourself", "Why us?", "Tell us about a time you led a launch"])
def test_story_questions_held(q):
    assert answers.answer(q, None, mkjob()).value is None


@pytest.mark.parametrize("q", ["Link to your portfolio", "Please complete this take-home exercise", "Upload a work sample", "Record a video introduction",
                               "Share a Perplexity thread showing how you research"])
def test_work_samples_and_portfolio_stop_the_application(q):
    assert answers.answer(q, None, mkjob()).value is None


def test_unknown_question_held():
    assert answers.answer("What is your favorite color?", None, mkjob()).value is None


# ---------------- grounding
@pytest.mark.parametrize("bad", ["I managed 30+ GTMs", "across 6.5M vehicles", "I have 10+ years", "I have 8+ years", "I need visa sponsorship", "open to relocation",
                                 "Skilled in Adobe Creative Suite", "I use Canva daily", "HubSpot certification holder", "hands-on Google Ads",
                                 "strong channel management", "20+ brands", "I'm passionate about growth"])
def test_banned_and_unconfirmed_claims_rejected(bad):
    assert grounding.check(bad)


@pytest.mark.parametrize("ok", ["I optimize campaigns and weigh each option", "I advise founders", "He has an advisory role"])
def test_banned_words_do_not_overmatch(ok):
    assert not grounding.banned_hits(ok)


def test_invented_number_rejected():
    assert grounding.check("I grew revenue 340% in a year")


def test_real_numbers_accepted():
    assert not grounding.check("I mapped 120+ customers' workflows into ROI models worth an estimated $5M+ in annual value")


def test_every_pitch_has_at_most_two_numbers_and_is_grounded():
    for b in config.bank()["bullets"]:
        if b.get("pitch"):
            assert len(grounding.numbers(b["pitch"])) <= 2, b["id"]
            assert not grounding.check(b["pitch"]), (b["id"], grounding.check(b["pitch"]))


def test_every_bullet_has_a_number_and_known_org():
    orgs = config.bank()["orgs"]
    for b in config.bank()["bullets"]:
        assert b["org"] in orgs
        for v in b["variants"]:
            assert grounding.numbers(v) or any(c.isdigit() for c in v), (b["id"], v)


def test_new_drafts_are_unapproved_and_pm_json_ones_are_approved():
    by = {b["id"]: b for b in config.bank()["bullets"]}
    assert by["arya-agents-pm"]["approved"] and by["mil-levelup"]["approved"]
    assert not by["arya-kit"]["approved"] and not by["mil-sumangali"]["approved"]


# ---------------- outreach validation (Handoff v2 s9)
GOOD = ("Hi Priya, your launch post framing onboarding as a first-five-minutes problem stuck with me. "
        "I was Arya Health's first product marketer, and the positioning, sales kit and AI agents I built cut GTM production time 80%. "
        "You're building product marketing from scratch, which is the part I enjoy most. "
        "I've applied; would you be open to 15 minutes to learn more?")


def test_good_email_passes():
    assert outreach.validate(GOOD, "Your first PMM hire") == []


@pytest.mark.parametrize("mutate,expect", [
    (lambda b: b + " Extra sentence here.", "4 sentences"),
    (lambda b: b.replace("stuck with me", "stuck with me — really"), "em-dash"),
    (lambda b: b.replace("80%", "340%"), "numbers"),
    (lambda b: b.replace("I've applied; would you be open to 15 minutes to learn more?", "Would you be open to 15 minutes to learn more?"), "applied"),
    (lambda b: b.replace("15 minutes", "a call"), "15 minutes"),
    (lambda b: b.replace("stuck with me", "needs sponsorship, so passionate about"), "banned"),
    (lambda b: b.replace("Hi Priya, ", ""), "greeting"),
    (lambda b: b.replace("the part I enjoy most", "the part where I can leverage my skills"), "fluff"),
])
def test_bad_emails_rejected(mutate, expect):
    probs = outreach.validate(mutate(GOOD), "x")
    assert probs and any(expect in p for p in probs), probs


def test_email_must_be_under_90_words():
    long = GOOD.replace("stuck with me.", "stuck with me because it showed how much careful thought your whole team has put into the very first moments of the customer journey this year, from the first email through to the first week of real daily use inside the product.")
    assert any("words" in p for p in outreach.validate(long))


def test_two_emails_cannot_share_more_than_one_sentence():
    prev = outreach.sentences(outreach.split_greeting(GOOD)[1])
    assert any("shares" in p for p in outreach.validate(GOOD, "x", prev))
    assert not outreach.validate(GOOD, "x", prev[:1])


def test_no_llm_means_no_draft():
    with pytest.raises(ValueError):
        outreach.draft(mkjob(), {"first_name": "Dana"}, {}, [], True)


def test_lead_number_matches_job_emphasis():
    k, leads = outreach.pick_lead(mkjob(title="Founding Product Marketer", desc="You will be our first marketer, build from scratch."), {}, True)
    assert k == "founding" and leads
    k, leads = outreach.pick_lead(mkjob(title="Growth Marketing Manager", desc="own conversion, lifecycle and paid performance"), {}, True)
    assert k == "growth"
    k, leads = outreach.pick_lead(mkjob(title="Creative Strategist", desc="creative video content for ads"), {}, False)
    assert all(b["approved"] for b in leads)               # phase 2+ never leads with an unapproved bullet


def test_gmail_requires_cornell_address(monkeypatch):
    monkeypatch.setattr(outreach, "_gmail_token", lambda: "t")
    class R: status_code = 200; text = ""; 
    R.json = lambda self: {"emailAddress": "someone.else@gmail.com"}
    monkeypatch.setattr(outreach.http, "get", lambda *a, **k: R())
    with pytest.raises(outreach.GmailBlocked):
        outreach.verify_sender()
    R.json = lambda self: {"emailAddress": "SB2774@cornell.edu"}
    assert outreach.verify_sender() == "sb2774@cornell.edu"


# ---------------- scoring (s5)
def test_years_and_domain_and_bonus_adjustments():
    f = lambda **k: scoring.apply_adjustments(8, required_years=None, years_basis="marketing", domain_gap=None, mgmt_years=None, bonus=[], title="x", **k)
    assert f()[0] == 8
    assert scoring.apply_adjustments(8, required_years=7, years_basis="marketing", domain_gap=None, mgmt_years=None, bonus=[], title="x")[0] == 8      # 2 short: fine
    assert scoring.apply_adjustments(8, required_years=8, years_basis="marketing", domain_gap=None, mgmt_years=None, bonus=[], title="x")[0] == 6      # >2 short: -2
    assert scoring.apply_adjustments(8, required_years=9, years_basis="total", domain_gap=None, mgmt_years=None, bonus=[], title="x")[0] == 8
    assert scoring.apply_adjustments(8, required_years=10, years_basis="total", domain_gap=None, mgmt_years=None, bonus=[], title="x")[3]            # 10+ -> drop
    s, adj, flags, drop = scoring.apply_adjustments(8, required_years=None, years_basis="marketing", domain_gap="automotive", mgmt_years=None, bonus=[], title="x")
    assert s == 6.5 and any("domain gap" in x for x in flags)
    assert scoring.apply_adjustments(6, required_years=None, years_basis="marketing", domain_gap=None, mgmt_years=None, bonus=["ai_product", "b2b_saas_gtm"], title="x")[0] == 7
    assert scoring.apply_adjustments(7, required_years=None, years_basis="marketing", domain_gap=None, mgmt_years=2, bonus=[], title="x")[2]


def test_family_detection():
    assert scoring.family_of(mkjob(title="Senior Product Manager, AI")) == "pm"
    assert scoring.family_of(mkjob(title="Creative Technologist")) == "creative"
    assert scoring.family_of(mkjob(title="Product Marketing Manager")) == "pmm"
