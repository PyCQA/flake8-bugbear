import contextvars
import contextvars as cv
import time
from contextvars import ContextVar
from contextvars import ContextVar as Var

ContextVar("cv", default=[])  # bad # B039: 25
ContextVar("cv", default=list())  # bad # B039: 25
ContextVar("cv", default=set())  # bad # B039: 25
ContextVar("cv", default=time.time())  # bad (B008-like) # B039: 25
contextvars.ContextVar("cv", default=[])  # bad # B039: 37
ContextVar("cv", default=[0] * 3)  # bad # B039: 25
ContextVar("cv", default=[1] + [2])  # bad # B039: 25


# good
ContextVar("cv", default=())
contextvars.ContextVar("cv", default=())
ContextVar("cv", default=tuple())
ContextVar("cv", default=(0,) * 3)

# see tests/b006_b008.py for more comprehensive tests

cv.ContextVar("cv", default=[])  # B039: 28
Var("cv", default=dict())  # B039: 18
Var("cv", default=())
other.ContextVar("cv", default=[])

ContextVar[list[str]]("items", default=[])  # B039: 39
cv.ContextVar[dict[str, int]]("counts", default={})  # B039: 48
Var[set[int]]("ids", default=set())  # B039: 29
ContextVar[tuple]("items", default=())
ContextVar("items", default=tuple[int, ...]())
cv.ContextVar[list[str]]("items")
other.ContextVar[list[str]]("items", default=[])


def shadowed(ContextVar, Var):
    ContextVar("cv", default=[])
    Var("cv", default={})
    Var[list[str]]("items", default=[])
