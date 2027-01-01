import typing
import typing as t
from typing import Annotated, Callable, Literal, Optional, TypeAlias, Union
from typing import Union as U

a: int | int | float  # B050: 9, "int"
b: Union[int, int]  # B050: 14, "int"
c: typing.Union[str, str]  # B050: 21, "str"
d: t.Union[bytes, bytes]  # B050: 18, "bytes"
e: U[bool, bool]  # B050: 11, "bool"
f: list[int] | list[int]  # B050: 15, "list[int]"
g: mod.Type | mod.Type  # B050: 14, "mod.Type"
h: int | None | None  # B050: 16, "None"
i: Union[int, Union[int, str]]  # B050: 20, "int"
j: Union[int, str] | int  # B050: 21, "int"
k: (int | str) | int  # B050: 17, "int"
l: dict[str, int | int]  # B050: 19, "int"
m: Literal["a"] | Literal["a"]  # B050: 18, "Literal['a']"
n: Annotated[int, "x"] | Annotated[int, "x"]  # B050: 25, "Annotated[int, 'x']"
o: Callable[[int], int] | Callable[[int], int]  # B050: 26, "Callable[[int], int]"
q: Union[
    int,
    str,
    int,  # B050: 4, "int"
    str,  # B050: 4, "str"
]


def func(arg: int | int):  # B050: 20, "int"
    pass


def func2() -> str | str:  # B050: 21, "str"
    pass


r: TypeAlias = int | int  # B050: 21, "int"
s: tuple[int, ...] | tuple[int, ...]  # B050: 21, "tuple[int, ...]"
t: Union[tuple[int, ...], tuple[int, ...]]  # B050: 26, "tuple[int, ...]"
u: Callable[..., int] | Callable[..., int]  # B050: 24, "Callable[..., int]"
v: list[tuple[int, ...]] | list[tuple[int, ...]]  # B050: 27, "list[tuple[int, ...]]"
w: ... | ...  # B050: 9, "..."


# No duplicates, or duplicates we deliberately do not report.
ok1: int | str
ok2: Union[int, str]
ok3: list[int] | list[str]
ok4: tuple[int, int]
ok5: Union[int]
# Optional is not expanded into ``X | None`` for now.
ok6: Optional[int] | int
ok7: Optional[int] | None
ok8: Union[Optional[int], int]
# Calls may have side effects or return something different each time.
ok9 = make_type() | make_type()
# String annotations are out of scope.
ok10: "int" | "int"
# Not annotations: these are sets, flags or other operators.
ok11 = flags | flags
assert ok11 | ok11 == ok11
ok12: tuple[int, ...] | tuple[str, ...]
ok13: tuple[int, ...] | tuple[int, int]
# Not an annotation, so ``|`` is not checked even with ``...`` members.
ok14 = tuple[int, ...] | tuple[int, ...]


def shadowed(Union):
    return Union[int, int]

# A union inside a type argument belongs to the enclosing generic.
x: list[int | None] | list[int | None]  # B050: 22, "list[int | None]"
y: Union[
    Callable[[str | bytes], int],
    Callable[[str | bytes], int],  # B050: 4, "Callable[[str | bytes], int]"
]
z: list[int | None] | list[str | None]
with_call: list[make_type() | int] | list[make_type() | int]

# Type argument unions compare by their members, regardless of order or syntax.
a1: list[int | None] | list[None | int]  # B050: 23, "list[None | int]"
a2: list[Union[int, None]] | list[int | None]  # B050: 29, "list[int | None]"
a3: Union[
    Callable[[int | str | bytes], bool],
    Callable[[U[bytes, str | int]], bool],  # B050: 4, "Callable[[U[bytes, str | int]], bool]"
]
# Comparing an outer member must not suppress the inner duplicate.
a4: list[int | int] | str  # B050: 15, "int"

a5: Union[
    Annotated[int | str, "tag"],
    Annotated[str | int, "tag"],  # B050: 4, "Annotated[str | int, 'tag']"
]

different: tuple[int | bytes, str] | tuple[str, bytes | int]
metadata: Annotated[int, a | b] | Annotated[int, b | a]
values: Literal[a | b] | Literal[b | a]
calls: list[make_type() | int] | list[int | make_type()]


def shadowed_inner(Union):
    example: list[Union[str, int]] | list[int | str]


def shadowed_typing_module(typing):
    example: list[typing.Union[int, str]] | list[str | int]
