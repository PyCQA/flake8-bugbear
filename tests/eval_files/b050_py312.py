# PEP 695 bounds are type expressions, so a repeated member is a duplicate union.
def func[T: int | int](x: T):  # B050: 18, "int"
    pass


def nested[T: list[int | int]](x: T):  # B050: 25, "int"
    pass


async def async_func[T: str | str]():  # B050: 30, "str"
    pass


class Box[T: bytes | bytes]:  # B050: 21, "bytes"
    pass


type Alias[T: float | float] = T  # B050: 22, "float"


# Union in a bound is already reported, including through an import alias.
from typing import Union
from typing import Union as U


def union_bound[T: Union[int, int]]():  # B050: 30, "int"
    pass


def alias_bound[T: U[str, str]]():  # B050: 26, "str"
    pass


# No duplicates, or ``|`` used as a set operation outside a type expression.
def ok_bound[T: int | str](x: T):
    pass


def ok_nested[T: list[int | str]](x: T):
    pass


class OkBox[T: bytes | str]:
    pass


type OkAlias[T: float | int] = T

flags = 1
combined = flags | flags
