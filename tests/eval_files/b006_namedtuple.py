import enum
import sys
import typing
import typing as t
from collections import defaultdict, namedtuple
from dataclasses import dataclass, field
from typing import Generic, NamedTuple, TypeVar
from typing import NamedTuple as NT

import typing_extensions

T = TypeVar("T")


class Job(NamedTuple):
    name: str
    tags: list[str] = []  # B006: 22
    options: dict[str, str] = {}  # B006: 30
    seen: set[int] = {1}  # B006: 21
    squares: list[int] = [i**2 for i in range(3)]  # B006: 25
    counts: dict[str, int] = dict()  # B006: 29
    buffer: bytearray = bytearray()  # B006: 24
    sizes: list[int] = list[int]()  # B006: 23
    groups: defaultdict[str, list[int]] = defaultdict(list)  # B006: 42
    sort_key: object = lambda job, cache={}: cache  # B006: 41


class AttributeBase(typing.NamedTuple):
    tags: list[str] = []  # B006: 22


class ModuleAlias(t.NamedTuple):
    tags: list[str] = []  # B006: 22


class NameAlias(NT):
    tags: list[str] = []  # B006: 22


class Backport(typing_extensions.NamedTuple):
    tags: list[str] = []  # B006: 22


class GenericTuple(NamedTuple, Generic[T]):
    items: list[T] = []  # B006: 21


class ConditionalField(NamedTuple):
    if sys.version_info >= (3, 11):
        tags: list[str] = []  # B006: 26


def build():
    class Local(NamedTuple):
        tags: list[str] = []  # B006: 26

    return Local


class Allowed(NamedTuple):
    name: str = ""
    tags: tuple[str, ...] = ()
    names: frozenset[str] = frozenset({"a", "b"})
    parent: list[str] | None = None
    created: float = compute()
    make: object = lambda: []
    (cache): list[str] = []

    ALIASES = {}

    def add(self, tag):
        found: list[str] = []
        found.append(tag)
        return found


class ChildOfNamedTuple(Allowed):
    extra: list[str] = []


class PlainClass:
    tags: list[str] = []


@dataclass
class DataClass:
    tags: list[str] = field(default_factory=list)


class Color(enum.Enum):
    names: list[str] = []


class CollectionsBase(namedtuple("CollectionsBase", ["name"])):
    tags: list[str] = []
