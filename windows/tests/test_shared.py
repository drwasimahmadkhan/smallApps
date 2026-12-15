import pytest

from smallapps_win.spec import InputError, Input, human_size, number


def test_number_parsing():
    assert number("1,234.5", "x") == 1234.5
    assert number("3", "x", integer=True) == 3
    with pytest.raises(InputError):
        number("abc", "x")
    with pytest.raises(InputError):
        number("-1", "x", minimum=0)
    with pytest.raises(InputError):
        number("1.5", "x", integer=True)


def test_human_size():
    assert human_size(0) == "0 B"
    assert human_size(1536) == "1.5 KB"
    assert human_size(5 * 1024 ** 3) == "5.0 GB"


def test_input_validation():
    with pytest.raises(ValueError):
        Input("a", "A", type="nope")
    with pytest.raises(ValueError):
        Input("a", "A", type="select")
