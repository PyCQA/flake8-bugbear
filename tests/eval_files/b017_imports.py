import pytest as pt
from pytest import raises
from pytest import raises as expect_error

with pt.raises(Exception):  # B017: 0
    pass
with expect_error(BaseException):  # B017: 0
    pass
with expect_error(Exception, match="expected"):
    pass


def local_import():
    from pytest import raises as local_raises

    with local_raises(Exception):  # B017: 4
        pass


def shadowed(raises):
    with raises(Exception):
        pass
