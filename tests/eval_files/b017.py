"""B017 checks for broad exception assertions without a filter or target."""

import asyncio
import unittest

import pytest
from pytest import raises

CONSTANT = True


def something_else() -> None:
    for i in (1, 2, 3):
        print(i)


class Foo:
    pass


class Foobar(unittest.TestCase):
    def evil_raises(self) -> None:
        with self.assertRaises(Exception):  # B017: 8
            raise Exception("Evil I say!")
        with self.assertRaises(Exception, msg="Generic exception"):  # B017: 8
            raise Exception("Evil I say!")
        with pytest.raises(Exception):  # B017: 8
            raise Exception("Evil I say!")
        with raises(Exception):  # B017: 8
            raise Exception("Evil I say!")
        # The call form is just as broad
        self.assertRaises(Exception, lambda x, y: x / y, 1, y=0)  # B017: 8
        pytest.raises(Exception, lambda x, y: x / y, 1, y=0)  # B017: 8
        raises(Exception, lambda x, y: x / y, 1, y=0)  # B017: 8

    def context_manager_raises(self) -> None:
        with self.assertRaises(Exception) as ex:
            raise Exception("Context manager is good")
        with pytest.raises(Exception) as pyt_ex:
            raise Exception("Context manager is good")
        with raises(Exception) as r_ex:
            raise Exception("Context manager is good")

        self.assertEqual("Context manager is good", str(ex.exception))
        self.assertEqual("Context manager is good", str(pyt_ex.value))
        self.assertEqual("Context manager is good", str(r_ex.value))

    def regex_raises(self) -> None:
        with self.assertRaisesRegex(Exception, "Regex is good"):
            raise Exception("Regex is good")
        with pytest.raises(Exception, match="Regex is good"):
            raise Exception("Regex is good")
        with raises(Exception, match="Regex is good"):
            raise Exception("Regex is good")

    def predicate_raises(self) -> None:
        with pytest.raises(Exception, check=lambda exc: isinstance(exc, ValueError)):
            raise ValueError("Filtered by predicate")
        with raises(BaseException, check=lambda exc: isinstance(exc, ValueError)):
            raise ValueError("Filtered by predicate")
        with pytest.raises(Exception, check=None):  # B017: 8
            raise Exception("No predicate")
        with raises(BaseException, check=None):  # B017: 8
            raise Exception("No predicate")

    def explicit_none_filters(self) -> None:
        with pytest.raises(Exception, match=None):  # B017: 8
            raise TypeError("Unrelated error")
        with raises(BaseException, match=None, check=None):  # B017: 8
            raise TypeError("Unrelated error")
        with pytest.raises(Exception, match=None, check=lambda exc: bool(exc.args)):
            raise ValueError("Filtered by predicate")
        with raises(Exception, match="expected", check=None):
            raise ValueError("expected")
        with pytest.raises(Exception, match=""):  # B017: 8
            raise TypeError("Unrelated error")
        with raises(BaseException, match="", check=None):  # B017: 8
            raise TypeError("Unrelated error")
        with pytest.raises(Exception, match="", check=lambda exc: bool(exc.args)):
            raise ValueError("Filtered by predicate")

    def exception_tuples(self, other_errors) -> None:
        with self.assertRaises((ValueError, Exception)):  # B017: 8
            something_else()
        with pytest.raises((BaseException,)):  # B017: 8
            something_else()
        with raises((Exception, TypeError), match=None):  # B017: 8
            something_else()
        with pytest.raises((ValueError, *(Exception,))):  # B017: 8
            something_else()
        with pytest.raises((ValueError, TypeError)):
            something_else()
        with pytest.raises((ValueError, *other_errors)):
            something_else()
        with self.assertRaises((Exception,)) as ex:
            something_else()
        with pytest.raises((Exception,), match="expected"):
            something_else()
        with raises((Exception,), check=lambda exc: bool(exc.args)):
            something_else()

    def keyword_exception(self) -> None:
        with self.assertRaises(expected_exception=Exception):  # B017: 8
            something_else()
        with pytest.raises(expected_exception=Exception):  # B017: 8
            something_else()
        with raises(expected_exception=(ValueError, BaseException)):  # B017: 8
            something_else()
        with pytest.raises(expected_exception=ValueError):
            something_else()
        with pytest.raises(expected_exception=Exception, match="expected"):
            something_else()
        with pytest.raises(expected_exception=Exception) as ex:
            something_else()

    def non_context_manager_raises(self) -> None:
        self.assertRaises(ZeroDivisionError, lambda x, y: x / y, 1, y=0)
        pytest.raises(ZeroDivisionError, lambda x, y: x / y, 1, y=0)
        raises(ZeroDivisionError, lambda x, y: x / y, 1, y=0)

    def raises_with_absolute_reference(self):
        with self.assertRaises(asyncio.CancelledError):
            Foo()
        with pytest.raises(asyncio.CancelledError):
            Foo()
        with raises(asyncio.CancelledError):
            Foo()

    def raises_base_exception(self):
        with self.assertRaises(BaseException):  # B017: 8
            Foo()
        with pytest.raises(BaseException):  # B017: 8
            Foo()
        with raises(BaseException):  # B017: 8
            Foo()

    def raises_not_first_with_item(self):
        with open("f"), self.assertRaises(Exception):  # B017: 8
            Foo()
        with open("f"), pytest.raises(Exception):  # B017: 8
            Foo()
        with open("f") as f, pytest.raises(Exception) as ex:
            Foo()
        # two offending items still give a single error
        with pytest.raises(Exception), self.assertRaises(Exception):  # B017: 8
            Foo()

    def call_form(self, args):
        self.assertRaises(BaseException, Foo)  # B017: 8
        self.assertRaises((ValueError, Exception), Foo, 1)  # B017: 8
        pytest.raises((BaseException,), Foo, 1)  # B017: 8
        # pytest.raises returns the exception info, which can still be checked
        info = pytest.raises(Exception, Foo)
        assert raises(Exception, Foo).type is ValueError
        # the second argument may not be a callable here
        self.assertRaises(Exception, *args)
        pytest.raises(*args, Foo)
        # only one argument, so this builds the context manager
        self.assertRaises(Exception)
        return pytest.raises(Exception, Foo)

    def with_form_with_parameter(self, Exception=ValueError):
        with self.assertRaises(Exception):
            Foo()
        with raises(expected_exception=(Exception, KeyError)):
            Foo()
        with pytest.raises((Exception, BaseException)):  # B017: 8
            Foo()

    def call_form_with_parameters(self, pytest, Exception=ValueError):
        # this `Exception` and this `pytest` are whatever the caller passes
        self.assertRaises(Exception, Foo)
        self.assertRaises((Exception, KeyError), Foo, 1)
        pytest.raises(BaseException, Foo)
        self.assertRaises(BaseException, Foo)  # B017: 8
        raises((Exception, BaseException), Foo)  # B017: 8

    def call_form_with_local_names(self):
        BaseException = ValueError
        pytest = Foo()
        self.assertRaises(BaseException, Foo)
        pytest.raises(Exception, Foo)
        self.assertRaises((BaseException, Exception), Foo)  # B017: 8

    def call_form_with_local_import(self):
        import pytest

        pytest.raises(Exception, Foo)  # B017: 8

    def call_form_with_other_bindings(self, errors, error):
        for BaseException in errors:
            self.assertRaises(BaseException, Foo)
        if Exception := error:
            self.assertRaises(Exception, Foo)
        with Foo() as pytest:
            pytest.raises(KeyboardInterrupt, Foo)
        raises((Exception, BaseException), Foo)


class RaisesInClassBody:
    pytest = Foo()
    pytest.raises(Exception, Foo)

    def method(self):
        # the class attribute is not visible here
        pytest.raises(Exception, Foo)  # B017: 8
