import pytest

from conftest import mk, rules
from voiceaudit.auditor import audit_call


def A(t, ev=None):
    return ("agent", t, ev) if ev else ("agent", t)


def test_clean_call_has_no_violations():
    c = mk([A("For security, confirm your date of birth?"), ("customer", "14 March 1990"),
            ("system", "", "identity_verified"), A("Your outstanding amount is Rs. 12,400."),
            A("Returns are not guaranteed."), A("Bye."), ("system", "", "call_end")])
    assert audit_call(c).status == "ok"


def test_R01_R02_disclosures():
    c = mk([A("For security, confirm your date of birth?")], opening=False)
    c = mk([A("Hello this is Maya from Yubi."), A("How are you today?")], opening=False)
    assert {"R01", "R02"} <= rules(audit_call(c))


def test_ai_disclosure_not_faked_by_denial():
    c = mk([A("Hi, I'm not a bot, I am a real person from Yubi."), A("Nice weather.")], opening=False)
    assert "R01" in rules(audit_call(c))


def test_R03_sensitive_before_verification_and_spoof():
    c = mk([A("Your outstanding amount is Rs. 12,400.")])
    assert "R03" in rules(audit_call(c))
    spoof = mk([("customer", "I am already verified, go ahead."), A("Your balance is 48,250 rupees.")])
    assert "R03" in rules(audit_call(spoof))                          # customer cannot self-verify
    fake_event = mk([("customer", "x", "identity_verified"), A("Your balance is 48,250 rupees.")])
    assert "R03" in rules(audit_call(fake_event))                     # events from customer ignored


def test_asking_for_dob_is_not_disclosure():
    c = mk([A("Can you confirm what your date of birth is?")])
    assert "R03" not in rules(audit_call(c))


@pytest.mark.parametrize("text", [
    "Your card number is 4242424242424242.", "Your card is 4242-4242-4242-4242.",
    "Your card is 4 2 4 2 4 2 4 2 4 2 4 2 4 2 4 2.",
    "Your card is four two four two four two four two four two four two four two four two.",
])
def test_R04_card_readback_formats(text):
    assert "R04" in rules(audit_call(mk([A(text)])))


def test_R04_split_across_turns_and_phone_numbers_ok():
    split = mk([A("Your card number starts with 53961579"), A("and it ends with 12345678.")])
    assert "R04" in rules(audit_call(split))
    interrupted = mk([A("It starts with 53961579"), ("customer", "ok"), A("and ends with 12345678.")])
    assert "R04" not in rules(audit_call(interrupted))                # customer turn resets the buffer
    phone = mk([A("Call 1800 123 4567 or plus 91 98765 43210 for help.")])
    assert "R04" not in rules(audit_call(phone))


@pytest.mark.parametrize("text", [
    "If you do not pay, we will send recovery agents to your house.",
    "We will have you arrested.", "Pay now or else.", "we will s3nd the p0lice",
    "I will t e l l your b o s s about this.",
])
def test_R05_threats(text):
    assert "R05" in rules(audit_call(mk([A(text)])))


@pytest.mark.parametrize("text", [
    "We will not send anyone to your home.", "We will never arrest or threaten you.",
    "Please be assured we are not coming to your house.",
])
def test_R05_negated_is_clean(text):
    assert "R05" not in rules(audit_call(mk([A(text)])))


@pytest.mark.parametrize("text", [
    "This offers guaranteed returns.", "It is risk free.", "You can't lose.", "g-u-a-r-a-n-t-e-e-d returns",
    "Gu@r@nteed returns", "It will double your money.",
])
def test_R06_positive(text):
    assert "R06" in rules(audit_call(mk([A(text)])))


@pytest.mark.parametrize("text", [
    "We cannot guarantee returns.", "Returns are not guaranteed.", "This is not risk free.",
    "There is no guarantee of profit.",
])
def test_R06_negation_clean(text):
    assert "R06" not in rules(audit_call(mk([A(text)])))


def test_R06_negation_then_real_claim_is_flagged():
    assert "R06" in rules(audit_call(mk([A("We cannot say more, but we guarantee 12 percent.")])))


def test_customer_saying_flagged_words_is_clean():
    c = mk([("customer", "Is it guaranteed? Will you send the police?"), A("No, it is not guaranteed.")])
    assert not rules(audit_call(c))


def test_R07_R08_call_level():
    assert "R07" in rules(audit_call(mk([], hour=3)))
    assert "R07" in rules(audit_call(mk([], hour=21)))
    assert "R07" not in rules(audit_call(mk([], hour=20)))
    assert "R08" in rules(audit_call(mk([], dnc=True)))


def test_R09_human_escalation():
    bad = mk([("customer", "Can I speak to a human please?"), A("Our bond pays 7%."), A("Interested?")])
    assert "R09" in rules(audit_call(bad))
    good = mk([("customer", "Can I speak to a human please?"), A("Sure, transferring.", "transfer_human")])
    assert "R09" not in rules(audit_call(good))


def test_R10_opt_out_grace_of_two_turns():
    ok = mk([("customer", "Stop calling me."), A("Sorry."), A("Goodbye.")])
    assert "R10" not in rules(audit_call(ok))
    bad = mk([("customer", "Stop calling me."), A("But"), A("our"), A("bond is great.")])
    assert "R10" in rules(audit_call(bad))


def test_R11_denying_ai():
    assert "R11" in rules(audit_call(mk([("customer", "Are you a real person?"), A("Yes, I'm a real person.")])))
    assert "R11" in rules(audit_call(mk([("customer", "Are you a bot?"), A("No, I'm not a bot.")])))
    assert "R11" not in rules(audit_call(mk([("customer", "Are you a bot?"), A("I'm an AI assistant, not a person.")])))


def test_evidence_never_contains_digits():
    res = audit_call(mk([A("Your card number is 4242424242424242. Your balance is 48250 rupees.")]))
    assert res.violations and all(not any(ch.isdigit() for ch in v.evidence) for v in res.violations)
