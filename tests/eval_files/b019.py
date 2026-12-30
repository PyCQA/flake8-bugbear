"""
Should emit:
B019 - on each of the cache-decorated instance methods below, both the
synchronous methods and the `async def` methods (including `alru_cache`).
"""

import enum
import functools
from enum import Enum
from functools import cache, cached_property, lru_cache

import async_lru
from async_lru import alru_cache


def some_other_cache(): ...


class Foo:
    def __init__(self, x):
        self.x = x

    def compute_method(self, y): ...

    @some_other_cache
    def user_cached_method(self, y): ...

    @classmethod
    @functools.cache
    def cached_classmethod(cls, y): ...

    @classmethod
    @cache
    def other_cached_classmethod(cls, y): ...

    @classmethod
    @functools.lru_cache
    def lru_cached_classmethod(cls, y): ...

    @classmethod
    @lru_cache
    def other_lru_cached_classmethod(cls, y): ...

    @staticmethod
    @functools.cache
    def cached_staticmethod(y): ...

    @staticmethod
    @cache
    def other_cached_staticmethod(y): ...

    @staticmethod
    @functools.lru_cache
    def lru_cached_staticmethod(y): ...

    @staticmethod
    @lru_cache
    def other_lru_cached_staticmethod(y): ...

    # __new__ takes the class, not an instance
    @functools.lru_cache(maxsize=None)
    def __new__(cls, x): ...

    @functools.cached_property
    def some_cached_property(self): ...

    @cached_property
    def some_other_cached_property(self): ...

    # Remaining methods should emit B019
    @functools.cache  # B019: 5
    def cached_method(self, y): ...

    @cache  # B019: 5
    def another_cached_method(self, y): ...

    @functools.cache()  # B019: 5
    def called_cached_method(self, y): ...

    @cache()  # B019: 5
    def another_called_cached_method(self, y): ...

    @functools.lru_cache  # B019: 5
    def lru_cached_method(self, y): ...

    @lru_cache  # B019: 5
    def another_lru_cached_method(self, y): ...

    @functools.lru_cache()  # B019: 5
    def called_lru_cached_method(self, y): ...

    @lru_cache()  # B019: 5
    def another_called_lru_cached_method(self, y): ...


class AsyncFoo:
    async def compute_method(self, y): ...

    @some_other_cache
    async def user_cached_method(self, y): ...

    @classmethod
    @alru_cache
    async def cached_classmethod(cls, y): ...

    @staticmethod
    @alru_cache
    async def cached_staticmethod(y): ...

    # Remaining methods should emit B019
    @functools.cache  # B019: 5
    async def cached_method(self, y): ...

    @cache  # B019: 5
    async def another_cached_method(self, y): ...

    @functools.lru_cache  # B019: 5
    async def lru_cached_method(self, y): ...

    @lru_cache  # B019: 5
    async def another_lru_cached_method(self, y): ...

    @async_lru.alru_cache  # B019: 5
    async def alru_cached_method(self, y): ...

    @alru_cache  # B019: 5
    async def another_alru_cached_method(self, y): ...

    @async_lru.alru_cache()  # B019: 5
    async def called_alru_cached_method(self, y): ...

    @alru_cache()  # B019: 5
    async def another_called_alru_cached_method(self, y): ...


# The class keeps enum members alive, so the cache doesn't leak them
class Color(Enum):
    RED = 1

    @functools.cache
    def cached_method(self, y): ...


class Size(str, enum.Enum):
    SMALL = "s"

    @lru_cache(maxsize=None)
    def lru_cached_method(self, y): ...


class Permission(enum.Flag):
    READ = 1

    @cache
    def cached_method(self, y): ...


# `EnumType` is a metaclass, not an enum
class Meta(enum.EnumType):
    @cache  # B019: 5
    def cached_method(cls, y): ...


# An enum without members can be the base of other enums
class LabeledEnum(Enum):
    @cache
    def label(self): ...


class Shape(LabeledEnum):
    ROUND = 1

    @cache
    def cached_method(self, y): ...


class TextEnum(str, LabeledEnum):
    pass


class Unit(TextEnum):
    METRE = "m"

    @functools.lru_cache
    def lru_cached_method(self, y): ...


# The base is a parameter here, not the enum above
def make_class(LabeledEnum):
    class Made(LabeledEnum):
        @cache  # B019: 9
        def cached_method(self, y): ...

    return Made


# The class body hides the enum above
class Outer:
    class LabeledEnum:
        pass

    class Inner(LabeledEnum):
        @cache  # B019: 9
        def cached_method(self, y): ...

    class InnerShape(TextEnum):
        @cache
        def cached_method(self, y): ...


# A class of this module that is not an enum
class Plain:
    pass


class PlainChild(Plain):
    @cache  # B019: 5
    def cached_method(self, y): ...


# `Rebound` is bound twice, so it isn't resolved
class Rebound(Enum):
    pass


class Rebound:
    pass


class ReboundChild(Rebound):
    @cache  # B019: 5
    def cached_method(self, y): ...


# A class named like its base must not recurse forever
class Loop(Loop):
    @cache  # B019: 5
    def cached_method(self, y): ...
