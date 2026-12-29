"""B017 leaves the call form alone when its names are rebound in the module."""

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
