import abc
import builtins
import configparser
import contextlib
import enum
import functools
import typing
from typing import overload


class MyError_no_args(Exception):
    def __init__(self):  # safe
        ...


class MyError_args_good(Exception):
    def __init__(self, foo, bar=3):
        super().__init__(foo, bar)


class MyError_args_bad(Exception):
    def __init__(self, foo, bar=3):  # B042: 4
        super().__init__(foo)


class MyError_kwonlyargs(Exception):
    def __init__(self, *, foo):  # B042: 4
        super().__init__(foo=foo)


class MyError_kwargs(Exception):
    def __init__(self, **kwargs):  # B042: 4
        super().__init__(**kwargs)


class MyError_vararg_good(Exception):
    def __init__(self, *args):  # safe
        super().__init__(*args)


class MyError_vararg_bad(Exception):
    def __init__(self, *args):  # B042: 4
        super().__init__()


class MyError_args_nothing(Exception):
    def __init__(self, *args): ...  # B042: 4


class MyError_nested_init(Exception):
    def __init__(self, x):  # B042: 4
        if True:
            super().__init__(x)

class MyError_posonlyargs(Exception):
    def __init__(self, x, /, y):
        super().__init__(x, y)

# ignore overloaded __init__
class MyException(Exception):
    @overload
    def __init__(self, x: int): ...
    @overload
    def __init__(self, x: float): ...

    def __init__(self, x):
        super().__init__(x)

class MyException2(Exception):
    @typing.overload
    def __init__(self, x: int): ...
    @typing.overload
    def __init__(self, x: float): ...

    def __init__(self, x):
        super().__init__(x)

# triggers if class name ends with, or
# if it inherits from a class whose name ends with, any of
# 'Error', 'Exception', 'ExceptionGroup', 'Warning', 'ExceptionGroup'
class Anything(ValueError):
    def __init__(self, x): ...  # B042: 4
class Anything2(BaseException):
    def __init__(self, x): ...  # B042: 4
class Anything3(ExceptionGroup):
    def __init__(self, x): ...  # B042: 4
class Anything4(UserWarning):
    def __init__(self, x): ...  # B042: 4

class MyError(Anything):
    def __init__(self, x): ...  # B042: 4
class MyException(Anything):
    def __init__(self, x): ...  # B042: 4
class MyExceptionGroup(Anything):
    def __init__(self, x): ...  # B042: 4
class MyWarning(Anything):
    def __init__(self, x): ...  # B042: 4

# Anything inherits from ValueError, so this is an exception class too,
# even though neither name looks like one
class ExceptionHandler(Anything):
    def __init__(self, x): ...  # B042: 4

class FooException: # safe, doesn't inherit from anything
    def __init__(self, x): ...

# `object` is not an exception base either
class ParsedException(object):  # safe
    def __init__(self, x): ...
class ObjectError(Anything, object):
    def __init__(self, x): ...  # B042: 4

# a parameterized generic base is not an exception class unless its name says so
class FailOnException(typing.ContextManager[int]):  # safe
    def __init__(self, x): ...
class FailOnError(typing.Iterator[int]):  # safe
    def __init__(self, x): ...
class MyGenericError(typing.Iterator[int], Anything):
    def __init__(self, x): ...  # B042: 4
class Anything5(MyError[int]):
    def __init__(self, x): ...  # B042: 4

### Ignore classes that define __str__ + any pickle dunder
class HasReduceStr(Exception):
    def __reduce__(self): ...
    def __str__(self): ...
    def __init__(self, x): ...

class HasReduce(Exception):
    def __reduce__(self): ...
    def __init__(self, x): ...  # B042: 4
class HasStr(Exception):
    def __str__(self): ...
    def __init__(self, x): ...  # B042: 4

class HasStrReduceEx(Exception):
    def __reduce_ex__(self, protocol): ...
    def __str__(self): ...
    def __init__(self, x): ...

### A __reduce__ handles pickle and copy, and a message passed to super().__init__()
### is enough for the default __str__, as in asyncio.IncompleteReadError
class ReduceWithMessageError(EOFError):
    def __init__(self, partial, expected):
        super().__init__(f"{len(partial)} bytes read, {expected} expected")
        self.partial = partial
        self.expected = expected

    def __reduce__(self):
        return type(self), (self.partial, self.expected)

class ReduceExWithMessageError(Exception):
    def __reduce_ex__(self, protocol):
        return type(self), (self.args[0], self.consumed)
    def __init__(self, message, consumed):
        super().__init__(message)
        self.consumed = consumed

class ReduceWithExplicitBaseError(Exception):
    def __init__(self, message, consumed):
        Exception.__init__(self, message)
        self.consumed = consumed
    def __reduce__(self):
        return type(self), (self.args[0], self.consumed)

# __reduce__ can also pass on keyword arguments, e.g. with functools.partial
class ReduceKwonlyError(Exception):
    def __init__(self, message, *, code):
        super().__init__(message)
        self.code = code
    def __reduce__(self):
        return functools.partial(type(self), code=self.code), self.args

class ReduceOnlyKwonlyError(Exception):
    def __init__(self, *, code):
        super().__init__(f"code {code}")
        self.code = code
    def __reduce__(self):
        return functools.partial(type(self), code=self.code), ()

class ReduceExKwargsError(Exception):
    def __reduce_ex__(self, protocol):
        return functools.partial(type(self), **self.extra), self.args
    def __init__(self, message, **extra):
        Exception.__init__(self, message)
        self.extra = extra

class ReduceKwonlyNoMessageError(Exception):
    def __init__(self, *, code):  # B042: 4
        super().__init__()
        self.code = code
    def __reduce__(self): ...

class ReduceKwargsNoMessageError(Exception):
    def __init__(self, message, **extra):  # B042: 4
        super().__init__(**extra)
    def __reduce__(self): ...

class GetstateKwonlyError(Exception):
    def __init__(self, message, *, code):  # B042: 4
        super().__init__(message)
    def __getstate__(self): ...

# without a message the default __str__ is still empty
class ReduceNoMessageError(Exception):
    def __init__(self, message, consumed):  # B042: 4
        super().__init__()
    def __reduce__(self): ...

class ReduceExplicitBaseNoMessageError(Exception):
    def __init__(self, message, consumed):  # B042: 4
        Exception.__init__(self)
    def __reduce__(self): ...

# __getstate__ doesn't replace BaseException.__reduce__, which calls cls(*self.args)
class GetstateWithMessageError(Exception):
    def __init__(self, message, consumed):  # B042: 4
        super().__init__(message)
    def __getstate__(self): ...

### Calling a base class's __init__ explicitly is checked like super().__init__()
class MyError_explicit_base_good(Exception):
    def __init__(self, foo, bar=3):
        Exception.__init__(self, foo, bar)

class ExplicitDottedBaseError(configparser.Error):
    def __init__(self, msg):
        configparser.Error.__init__(self, msg)

class MyError_explicit_base_vararg_good(Exception):
    def __init__(self, *args):
        Exception.__init__(self, *args)

class MyError_explicit_base_bad(Exception):
    def __init__(self, foo, bar=3):  # B042: 4
        Exception.__init__(self, foo)

class MyError_explicit_base_vararg_bad(Exception):
    def __init__(self, *args):  # B042: 4
        Exception.__init__(self)

class MyError_explicit_base_vararg_not_unpacked(Exception):
    def __init__(self, *args):  # B042: 4
        Exception.__init__(self, args)

class MyError_explicit_base_transformed(Exception):
    def __init__(self, msg, opt=""):  # B042: 4
        Exception.__init__(self, f"Error: {msg}", opt)

class MyError_explicit_base_reordered(Exception):
    def __init__(self, msg, opt=""):  # B042: 4
        Exception.__init__(self, opt, msg)

class MyError_explicit_base_substituted(Exception):
    def __init__(self, msg, opt=""):  # B042: 4
        Exception.__init__(self, msg, "replacement")

class MyError_explicit_base_reassigned(Exception):
    def __init__(self, msg):  # B042: 4
        msg = f"Error: {msg}"
        Exception.__init__(self, msg)

class MyError_explicit_base_keyword(Exception):
    def __init__(self, msg):  # B042: 4
        Exception.__init__(self, msg, unexpected=True)

class MyError_explicit_base_receiver_reassigned(Exception):
    def __init__(self, msg):  # B042: 4
        self = Exception()
        Exception.__init__(self, msg)

class MyError_explicit_base_reassigned_in_if(Exception):
    def __init__(self, msg):  # B042: 4
        if not msg:
            msg = "default"
        Exception.__init__(self, msg)

class MyError_explicit_base_walrus_in_comprehension(Exception):
    def __init__(self, msg):  # B042: 4
        self.labels = [(msg := label) for label in ("label",)]
        Exception.__init__(self, msg)

# names bound in nested scopes don't change the parameters
class MyError_explicit_base_comprehension_target(Exception):
    def __init__(self, msg):
        self.labels = [msg for msg in ("label",)]
        Exception.__init__(self, msg)

class MyError_explicit_base_nested_scopes(Exception):
    def __init__(self, msg):
        self.format = lambda msg: msg
        def helper():
            msg = "inner"
        class Inner:
            msg = "inner"
        Exception.__init__(self, msg)

# a mixin's __init__ before the one that sets `args`
class Mixin:
    def __init__(self): ...

class MyError_mixin_then_super(Exception, Mixin):
    def __init__(self, msg):
        Mixin.__init__(self)
        super().__init__(msg)

class MyError_mixin_then_explicit_base(Exception, Mixin):
    def __init__(self, msg):
        Mixin.__init__(self)
        Exception.__init__(self, msg)

class MyError_mixin_only(Exception, Mixin):
    def __init__(self, msg):  # B042: 4
        Mixin.__init__(self)

class MyError_mixin_then_bad_super(Exception, Mixin):
    def __init__(self, msg):  # B042: 4
        Mixin.__init__(self)
        super().__init__()

# only a base that looks like an exception class sets `args`
class MyError_mixin_forwarding(Exception, Mixin):
    def __init__(self, msg):  # B042: 4
        Mixin.__init__(self, msg)

# (named ...Error, since B042 only checks classes named like exceptions)
class ExplicitBuiltinBaseError(KeyboardInterrupt):
    def __init__(self, msg):
        KeyboardInterrupt.__init__(self, msg)

class ExplicitQualifiedBuiltinBaseError(builtins.KeyboardInterrupt):
    def __init__(self, msg):
        builtins.KeyboardInterrupt.__init__(self, msg)

class ExplicitOtherModuleInterruptError(signals.KeyboardInterrupt):
    def __init__(self, msg):  # B042: 4
        signals.KeyboardInterrupt.__init__(self, msg)

# a nested definition's decorators, defaults and bases run in the enclosing scope
class MyError_explicit_base_walrus_in_default(Exception):
    def __init__(self, msg):  # B042: 4
        def helper(value=(msg := "changed")): ...
        Exception.__init__(self, msg)

class MyError_explicit_base_walrus_in_kwonly_default(Exception):
    def __init__(self, msg):  # B042: 4
        def helper(*, value=(msg := "changed")): ...
        Exception.__init__(self, msg)

class MyError_explicit_base_walrus_in_decorator(Exception):
    def __init__(self, msg):  # B042: 4
        @(msg := staticmethod)
        def helper(): ...
        Exception.__init__(self, msg)

class MyError_explicit_base_walrus_in_class_base(Exception):
    def __init__(self, msg):  # B042: 4
        class Inner((msg := object)): ...
        Exception.__init__(self, msg)

class MyError_explicit_base_walrus_in_lambda_default(Exception):
    def __init__(self, msg):  # B042: 4
        self.format = lambda value=(msg := "changed"): value
        Exception.__init__(self, msg)

class MyError_explicit_base_nested_definition_unchanged(Exception):
    def __init__(self, msg):
        @staticmethod
        def helper(value: str = "x", *, other: int = 0) -> str:
            msg = value
            return msg
        class Inner(Exception, metaclass=type): ...
        Exception.__init__(self, msg)

class MyError_explicit_not_a_base(Exception):
    def __init__(self, foo):  # B042: 4
        ValueError.__init__(self, foo)

class MyError_explicit_other_instance(Exception):
    def __init__(self, foo):  # B042: 4
        Exception.__init__(Exception(), foo)


# Assigning the arguments to self.args works like passing them to super().__init__()
class MyError_own_args(Exception):
    def __init__(self, foo, bar=3):
        super().__init__(f"{foo}: {bar}")
        self.args = (foo, bar)

class MyError_own_args_explicit_base(configparser.Error):
    def __init__(self, section):
        configparser.Error.__init__(self, f"No section: {section!r}")
        self.section = section
        self.args = (section,)

class MyError_own_args_without_init_call(Exception):
    def __init__(self, foo):
        self.args = [foo]

class MyError_own_args_vararg(Exception):
    def __init__(self, *args):
        super().__init__("message")
        self.args = args

class MyError_own_args_param_and_vararg(Exception):
    def __init__(self, foo, *args):
        super().__init__(foo)
        self.args = (foo, *args)

class MyError_own_args_incomplete(Exception):
    def __init__(self, foo, bar=3):  # B042: 4
        super().__init__(f"{foo}: {bar}")
        self.args = (foo,)

class MyError_own_args_reordered(Exception):
    def __init__(self, foo, bar=3):  # B042: 4
        super().__init__(f"{foo}: {bar}")
        self.args = (bar, foo)

class MyError_own_args_vararg_not_unpacked(Exception):
    def __init__(self, *args):  # B042: 4
        super().__init__("message")
        self.args = (args,)

class MyError_own_args_reassigned(Exception):
    def __init__(self, foo):  # B042: 4
        foo = f"Error: {foo}"
        super().__init__("message", foo)
        self.args = (foo,)

class MyError_own_args_kwonly(Exception):
    def __init__(self, foo, *, bar):  # B042: 4
        super().__init__(f"{foo}: {bar}")
        self.args = (foo, bar)

class MyError_own_args_replaced_by_init(Exception):
    def __init__(self, foo, bar=3):  # B042: 4
        self.args = (foo, bar)
        super().__init__(f"{foo}: {bar}")

class MyError_args_of_something_else(Exception):
    def __init__(self, foo, bar=3):  # B042: 4
        super().__init__(f"{foo}: {bar}")
        self.command.args = (foo, bar)


# Qualified exception bases should be treated like bare exception names.
class RemoteFailure(errors.RemoteError):
    def __init__(self, message): ...  # B042: 4

class BadArgument(builtins.TypeError):
    def __init__(self, message): ...  # B042: 4

class QualifiedGenericFailure(errors.RemoteError[int]):
    def __init__(self, message): ...  # B042: 4

class ForwardingFailure(errors.RemoteError):
    def __init__(self, message):
        errors.RemoteError.__init__(self, message)

class UnrelatedInterrupt(other.KeyboardInterrupt):
    def __init__(self, message): ...


# Known non-exception bases should not trigger B042 even without type parameters
class QualifiedObjectException(builtins.object):
    def __init__(self, x): ...

class FailOnUnparameterizedException(typing.ContextManager):
    def __init__(self, x): ...

class FailOnAbstractContextError(contextlib.AbstractContextManager):
    def __init__(self, x): ...

class ErrorProtocol(typing.Protocol):
    def __init__(self, x): ...

class StatusError(enum.Enum):
    def __init__(self, x): ...

class AbstractError(abc.ABC):
    def __init__(self, x):
        self.x = x

    @abc.abstractmethod
    def handle(self): ...


class RealAbstractError(abc.ABC, Exception):
    def __init__(self, x):  # B042: 4
        self.x = x

    @abc.abstractmethod
    def handle(self): ...


# Builtin exceptions whose names don't look like exceptions are still
# exceptions, however they are spelled, unless shadowed.
from builtins import KeyboardInterrupt as Interrupt


class Handler(KeyboardInterrupt):
    def __init__(self, msg): ...  # B042: 4
class ExitHandler(builtins.SystemExit):
    def __init__(self, msg): ...  # B042: 4
class StopHandler(StopIteration):
    def __init__(self, msg): ...  # B042: 4
class AsyncStopHandler(StopAsyncIteration):
    def __init__(self, msg): ...  # B042: 4
class GeneratorHandler(GeneratorExit):
    def __init__(self, msg): ...  # B042: 4
class AliasHandler(Interrupt):
    def __init__(self, msg): ...  # B042: 4
class ForwardingHandler(KeyboardInterrupt):
    def __init__(self, msg):
        KeyboardInterrupt.__init__(self, msg)
class ForwardingAliasHandler(Interrupt):
    def __init__(self, msg):
        Interrupt.__init__(self, msg)


def shadowed_builtin(KeyboardInterrupt):
    class Handler(KeyboardInterrupt):  # safe, the parameter shadows the builtin
        def __init__(self, msg): ...


# Bases defined in this module are resolved through their own bases, even
# when neither name looks like an exception.
class BaseFailure(Exception): ...
class NotFound(BaseFailure):
    def __init__(self, msg): ...  # B042: 4
class DeepNotFound(NotFound):
    def __init__(self, msg): ...  # B042: 4
class ForwardingNotFound(BaseFailure):
    def __init__(self, msg):
        BaseFailure.__init__(self, msg)


class Manager: ...
class FailOnException(Manager):  # safe, Manager is not an exception
    def __init__(self, x): ...
class PlainError: ...
class SubManager(PlainError):  # safe, PlainError is not an exception either
    def __init__(self, x): ...


# A redefined or cyclic base cannot be trusted, so fall back to names.
class RedefinedBase(Exception): ...
class RedefinedBase: ...
class UsesRedefined(RedefinedBase):  # safe, RedefinedBase may not be an exception
    def __init__(self, msg): ...
class CyclicA(CyclicB): ...
class CyclicB(CyclicA): ...
class UsesCyclic(CyclicA):  # safe, and must not hang
    def __init__(self, msg): ...


# Assignments inside a top-level function are local to it, so they don't
# make a same-module base untrusted either way.
class ScopedBase(Exception): ...
class ScopedNotFound(ScopedBase):
    def __init__(self, msg): ...  # B042: 4
def reset_scoped_base():
    ScopedBase = None

class ScopedMixin: ...
class ScopedBarError(ScopedMixin):  # safe, ScopedMixin is not an exception
    def __init__(self, x): ...
def helper_scoped_mixin():
    ScopedMixin = 1


# But a walrus in a default is evaluated at module level and does rebind.
class WalrusBase(Exception): ...
def rebind_walrus_base(default=(WalrusBase := None)): ...
class UsesWalrusBase(WalrusBase):  # safe, WalrusBase was rebound
    def __init__(self, msg): ...


# Comprehension targets are local to the comprehension.
class CompBase(Exception): ...
_ = [x for CompBase in ()]
class CompNotFound(CompBase):
    def __init__(self, msg): ...  # B042: 4


# A module-level match capture pattern rebinds the name.
class MatchBase(Exception): ...
match None:
    case MatchBase:
        pass
class UsesMatchBase(MatchBase):  # safe, MatchBase was rebound
    def __init__(self, msg): ...


# An __init__ without parameters can't be called again with what it passes on,
# so copying or unpickling these raises a TypeError.
class NoParams(Exception):
    def __init__(self):  # B042: 4
        super().__init__("no data")

class NoParamsSeveral(OSError):
    def __init__(self):  # B042: 4
        self.path = None
        super(NoParamsSeveral, self).__init__(2, "no data")

class NoParamsVariable(builtins.KeyError):
    def __init__(self, /):  # B042: 4
        message = "no data"
        super().__init__(message)

class NoParamsExplicitBase(Exception, Mixin):
    def __init__(self):  # B042: 4
        Mixin.__init__(self, "mixin")
        Exception.__init__(self, "no data")

class NoParamsStr(Exception):
    def __init__(self):  # B042: 4
        super().__init__("no data")
    def __str__(self): ...

# __getstate__ doesn't change what the class is called with
class NoParamsGetstate(Exception):
    def __init__(self):  # B042: 4
        super().__init__("no data")
    def __getstate__(self): ...

# the message is a default, so the class can be called with it again
class NoParamsDefault(Exception):
    def __init__(self, message="no data"):
        super().__init__(message)

# `self.args` stays empty
class NoParamsEmpty(Exception):
    def __init__(self):
        super().__init__()

class NoParamsMixinOnly(Exception, Mixin):
    def __init__(self):
        Mixin.__init__(self, "mixin")

class NoParamsExplicitBaseEmpty(Exception):
    def __init__(self):
        Exception.__init__(self)

class NoParamsOwnArgs(Exception):
    def __init__(self):
        super().__init__("no data")
        self.args = ()

# these may be empty or not reach BaseException
class NoParamsUnpacked(Exception):
    def __init__(self):
        super().__init__(*DEFAULTS)

class NoParamsKeyword(ImportError):
    def __init__(self):
        super().__init__(name="no_data")

class NoParamsMixinFirst(Mixin, Exception):
    def __init__(self):
        super().__init__("mixin")

class NoParamsOtherObject(Exception):
    def __init__(self):
        self.command.__init__("no data")
        Exception.__init__(Exception(), "no data")

class NoParamsReduce(Exception):
    def __init__(self):
        super().__init__("no data")
    def __reduce__(self):
        return type(self), ()

# a base from another module may not pass its arguments on, like the
# HTTPException of werkzeug and starlette
class NoParamsImportedBase(errors.RemoteError):
    def __init__(self):
        super().__init__(404, "no data")

class ImportedBase(errors.RemoteError): ...
class NoParamsIndirectlyImportedBase(ImportedBase):
    def __init__(self):
        super().__init__(404, "no data")

# a base in this module can keep the arguments to itself or handle pickling
class KeepsArguments(Exception):
    def __init__(self, message):  # B042: 4
        self.message = message
class InheritsKeepsArguments(KeepsArguments): ...
class NoParamsKept(InheritsKeepsArguments):
    def __init__(self):
        super().__init__("no data")

class EmptiesArguments(Exception):
    def __init__(self, message):  # B042: 4
        Exception.__init__(self)
class NoParamsEmptied(EmptiesArguments):
    def __init__(self):
        super().__init__("no data")

class DefinesReduce(Exception):
    def __reduce__(self): ...
class NoParamsInheritedReduce(DefinesReduce):
    def __init__(self):
        super().__init__("no data")

class PassesMessage(Exception):
    def __init__(self, code, message):  # B042: 4
        super().__init__(message)
class NoParamsPassed(PassesMessage):
    def __init__(self):  # B042: 4
        super().__init__(404, "no data")

class AssignsArgs(Exception):
    def __init__(self, message):
        self.args = (message,)
class NoParamsAssigned(AssignsArgs):
    def __init__(self):  # B042: 4
        super().__init__("no data")

class ClearsArgs(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.args = ()
class NoParamsCleared(ClearsArgs):
    def __init__(self):
        super().__init__("no data")

class PassesToMixinOnly(Exception, Mixin):
    def __init__(self, message):  # B042: 4
        Mixin.__init__(self, message)
class NoParamsPassedToMixin(PassesToMixinOnly):
    def __init__(self):
        super().__init__("no data")
