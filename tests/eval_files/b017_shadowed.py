"""B017 respects names rebound in the module in both call and with forms."""

import unittest
from types import SimpleNamespace

import pytest

# Neither one is the builtin `Exception` or the pytest module any more.
Exception = ValueError
pytest = SimpleNamespace(raises=lambda *args: None)


class Tests(unittest.TestCase):
    def test_call_form(self):
        self.assertRaises(Exception, int, "x")
        self.assertRaises((Exception, KeyError), int, "x")
        pytest.raises(BaseException, int, "x")
        self.assertRaises(BaseException, int, "x")  # B017: 8
        self.assertRaises((Exception, BaseException), int, "x")  # B017: 8

    def test_with_form(self):
        with self.assertRaises(Exception):
            int("x")
        with pytest.raises(BaseException):
            int("x")
        with self.assertRaises((Exception, BaseException)):  # B017: 8
            int("x")

    def test_builtin_import(self):
        from builtins import Exception

        with self.assertRaises(Exception):  # B017: 8
            int("x")
        self.assertRaises(Exception, int, "x")  # B017: 8
