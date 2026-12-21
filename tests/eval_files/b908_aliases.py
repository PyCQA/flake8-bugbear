import pytest as pt
from pytest import raises
from pytest import raises as expect_error
from pytest import warns as expect_warning

with pt.raises(TypeError):  # B908: 0
    prepare()
    a < b

with expect_warning(UserWarning):  # B908: 0
    prepare()
    a == b

with expect_error(TypeError):
    a < b

with pt.warns(UserWarning):
    a == b


def shadowed(raises):
    with raises(TypeError):
        prepare()
        a < b  # B015: 8
