import pytest as pt
from pytest import raises
from pytest import raises as expect_error

with pt.raises(Exception):  # B017: 0
    pass
with expect_error(BaseException):  # B017: 0
    pass
with expect_error(Exception, match="expected"):
    pass
pt.raises(Exception, int, "x")  # B017: 0
expect_error(BaseException, int, "x")  # B017: 0


def local_import():
    from pytest import raises as local_raises

    with local_raises(Exception):  # B017: 4
        pass


def shadowed(raises):
    with raises(Exception):
        pass
    raises(Exception, int, "x")


def shadowed_module(pt):
    pt.raises(Exception, int, "x")
    with pt.raises(Exception):
        pass
    with expect_error(Exception):  # B017: 4
        pass
