import pytest

from app.sources.licence import LICENCE_LABEL, licence_allowed, normalise_licence


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("cc-by", "cc-by"),
        ("CC-BY", "cc-by"),
        ("CC BY 4.0", "cc-by"),
        ("cc_by_sa", "cc-by-sa"),
        ("by-nc", "cc-by-nc"),
        ("https://creativecommons.org/licenses/by-nc/4.0/", "cc-by-nc"),
        ("http://creativecommons.org/licenses/by-nc-sa/3.0/igo", "cc-by-nc-sa"),
        ("cc-by-nc-sa", "cc-by-nc-sa"),
        ("cc0", "cc0"),
        ("CC0 1.0", "cc0"),
        ("http://creativecommons.org/publicdomain/zero/1.0/", "cc0"),
        ("https://creativecommons.org/publicdomain/mark/1.0/", "pdm"),
        ("public-domain", "pdm"),
        ("cc-by-nd", "cc-by-nd"),
        ("cc-by-nc-nd", "cc-by-nc-nd"),
        ("all rights reserved", None),
        ("", None),
        (None, None),
        ("other-oa", None),
        ("cc-by-xyz", None),
    ],
)
def test_normalise_licence(raw, code):
    assert normalise_licence(raw) == code


def test_allowed_set():
    assert {c for c in LICENCE_LABEL if licence_allowed(c)} == {
        "cc0",
        "pdm",
        "cc-by",
        "cc-by-sa",
        "cc-by-nc",
        "cc-by-nc-sa",
    }
    assert not licence_allowed(None)
    assert not licence_allowed("cc-by-nd")


def test_every_code_has_a_label():
    assert LICENCE_LABEL["cc-by-nc"] == "CC BY-NC"
    assert LICENCE_LABEL["pdm"] == "Public domain"
