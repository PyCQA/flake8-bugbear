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


def shadowed(Union):
    return Union[int, int]
