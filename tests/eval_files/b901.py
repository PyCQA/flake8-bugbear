"""
Should emit:
B901
"""

import collections.abc as cabc
import types
import types as ty
import typing as t
from collections import abc
from collections.abc import Generator as Gen
from types import coroutine
from types import coroutine as coro

import tornado.gen
import twisted.internet.defer
import twisted.internet.defer as tx_defer
from tornado import gen
from tornado.gen import coroutine as tornado_coroutine
from twisted.internet import defer
from twisted.internet import defer as d
from twisted.internet.defer import inlineCallbacks
from twisted.internet.defer import inlineCallbacks as inline


def broken():
    if True:
        return [1, 2, 3]  # B901 # B901: 8

    yield 3
    yield 2
    yield 1


def not_broken():
    if True:
        return

    yield 3
    yield 2
    yield 1


def not_broken2():
    return not_broken()


def not_broken3():
    return

    yield from not_broken()


def broken2():
    return [3, 2, 1]  # B901 # B901: 4

    yield from not_broken()


async def not_broken4():
    import asyncio

    await asyncio.sleep(1)
    return 1


def not_broken5():
    def inner():
        return 2

    yield inner()


def not_broken6():
    return (yield from [])


def not_broken7():
    x = yield from []
    return x


def not_broken8():
    x = None

    def inner(ex):
        nonlocal x
        x = ex

    inner((yield from []))
    return x


class NotBroken9(object):
    def __await__(self):
        yield from function()
        return 42


def broken3():
    if True:
        return [1, 2, 3]  # B901 # B901: 8
    else:
        yield 3


def broken4() -> Iterable[str]:
    yield "x"
    return ["x"]  # B901 # B901: 4


def broken5() -> Generator[str]:
    yield "x"
    return ["x"]  # B901 # B901: 4


def not_broken10() -> Generator[str, int, float]:
    yield "x"
    return 1.0


def not_broken11() -> typing.Generator[str, int, float]:
    yield "x"
    return 1.0


def not_broken12() -> collections.abc.Generator[str, int, float]:
    yield "x"
    return 1.0


def not_broken13() -> "Generator[str, int, float]":
    yield "x"
    return 1.0


def not_broken14() -> t.Generator[str, int, float]:
    yield "x"
    return 1.0


def not_broken15() -> cabc.Generator[str, int, float]:
    yield "x"
    return 1.0


def not_broken16() -> abc.Generator[str, int, float]:
    yield "x"
    return 1.0


def not_broken17() -> Gen[str, int, float]:
    yield "x"
    return 1.0


def not_broken18() -> "t.Generator[str, int, float]":
    yield "x"
    return 1.0


def broken6() -> "Generator[str]":
    yield "x"
    return ["x"]  # B901 # B901: 4


def broken7() -> "not valid[":
    yield "x"
    return ["x"]  # B901 # B901: 4


def broken8() -> other.Generator[str, int, float]:
    yield "x"
    return 1.0  # B901 # B901: 4


def not_broken_return_none(items):
    if not items:
        return None
    yield from items
    return None


def broken_after_return_none(items):
    if not items:
        return ["x"]  # B901: 8
    yield from items
    return None


@types.coroutine
def not_broken_types_coroutine(trap):
    yield trap
    return "result"


@ty.coroutine
def not_broken_types_coroutine_module_alias(trap):
    yield trap
    return "result"


@coroutine
def not_broken_types_coroutine_imported(trap):
    yield trap
    return "result"


@functools.wraps(other)
@coro
def not_broken_types_coroutine_alias(trap):
    yield trap
    return "result"


@types.coroutine
def broken_nested_in_types_coroutine():
    def inner():
        yield 1
        return ["x"]  # B901: 8

    yield from inner()


@other.coroutine
def broken_other_coroutine():
    yield 1
    return ["x"]  # B901: 4


def broken_shadowed_coroutine(coroutine):
    @coroutine
    def inner():
        yield 1
        return ["x"]  # B901: 8

    return inner


@defer.inlineCallbacks
def not_broken_inline_callbacks(client):
    yield client.connect()
    return "result"


@d.inlineCallbacks
def not_broken_inline_callbacks_module_alias(client):
    yield client.connect()
    return "result"


@tx_defer.inlineCallbacks
def not_broken_inline_callbacks_dotted_alias(client):
    yield client.connect()
    return "result"


@twisted.internet.defer.inlineCallbacks
def not_broken_inline_callbacks_dotted(client):
    yield client.connect()
    return "result"


@inlineCallbacks
def not_broken_inline_callbacks_imported(client):
    yield client.connect()
    return "result"


@functools.wraps(other)
@inline
def not_broken_inline_callbacks_alias(client):
    yield client.connect()
    return "result"


@gen.coroutine
def not_broken_tornado_coroutine(client):
    yield client.connect()
    return "result"


@tornado.gen.coroutine
def not_broken_tornado_coroutine_dotted(client):
    yield client.connect()
    return "result"


@tornado_coroutine
def not_broken_tornado_coroutine_alias(client):
    yield client.connect()
    return "result"


class NotBrokenInlineCallbacksMethod:
    @defer.inlineCallbacks
    def fetch(self):
        yield self.connect()
        return "result"


@defer.inlineCallbacks
def broken_nested_in_inline_callbacks():
    def inner():
        yield 1
        return ["x"]  # B901: 8

    yield from inner()


@defer.ensureDeferred
def broken_other_defer_function():
    yield 1
    return ["x"]  # B901: 4


@other.inlineCallbacks
def broken_other_inline_callbacks():
    yield 1
    return ["x"]  # B901: 4


@contextlib.contextmanager
def broken_contextmanager():
    yield 1
    return ["x"]  # B901: 4


def broken_shadowed_defer(defer, gen):
    @defer.inlineCallbacks
    def inner():
        yield 1
        return ["x"]  # B901: 8

    @gen.coroutine
    def inner2():
        yield 1
        return ["x"]  # B901: 8

    return inner, inner2
