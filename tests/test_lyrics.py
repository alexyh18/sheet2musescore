from sheet2mxl.lyrics import _split_syllables


def test_single_english_word():
    out = _split_syllables("love")
    assert out == [("love", "single")]


def test_hyphenated_word_splits_into_syllabic():
    out = _split_syllables("be-au-ti-ful")
    assert out[0] == ("be", "begin")
    assert out[1] == ("au", "middle")
    assert out[2] == ("ti", "middle")
    assert out[3] == ("ful", "end")


def test_hangul_word_kept_whole():
    out = _split_syllables("사랑")
    assert out == [("사랑", "single")]


def test_multiple_words():
    out = _split_syllables("I love you")
    assert [t for t, _ in out] == ["I", "love", "you"]
    assert all(s == "single" for _, s in out)


def test_empty():
    assert _split_syllables("") == []
