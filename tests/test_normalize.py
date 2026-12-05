from voiceaudit.normalize import digit_runs, light, text_norm


def test_spaced_dashed_letters_are_joined():
    assert "guaranteed" in text_norm("g-u-a-r-a-n-t-e-e-d")
    assert "guaranteed" in text_norm("G U A R A N T E E D returns")
    assert "guaranteed" in text_norm("g.u.a.r.a.n.t.e.e.d")


def test_leet_zero_width_and_homoglyphs():
    assert "guaranteed" in text_norm("Gu@r@nteed")
    assert "guaranteed" in text_norm("guar\u200banteed")
    assert "guaranteed" in text_norm("gu\u0430ranteed")      # Cyrillic a
    assert "police" in text_norm("p0lice")


def test_normal_sentences_untouched():
    assert text_norm("I am a big fan of this plan") == "i am a big fan of this plan"


def test_digit_runs_words_and_digits():
    assert digit_runs(light("four two 4 2"))[0] == ("4242",)
    assert digit_runs(light("4242-4242 ok 12"))[0] == ("42424242", "12")


def test_digit_runs_lead_trail():
    runs, lead, trail = digit_runs(light("and it ends with 1234 please"))
    assert runs == ("1234",) and lead == 4 and trail == 1
