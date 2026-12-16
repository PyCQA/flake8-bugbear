"""
Should emit:
B911 - on line 37
B911 - on line 42
B911 - on line 45
B911 - on line 46
"""

# The module imports itertools.batched, but a parameter or local variable of a
# function, or a lambda parameter, hides it there.
import itertools
from itertools import batched
from itertools import batched as bt


def chunks(items, batched):
    return batched(items, 10)


def pairs(items, bt):
    return bt(items, 2)


def rows(items):
    batched = list
    bt = tuple
    return batched(items), bt(items)


split = lambda bt, items: bt(items, 2)


def nested(items):
    def inner(batched):
        return batched(items, 2)

    return inner(batched), batched(items, 2)  # B911: 27


def reassigned(items):
    bt = itertools.batched
    return bt(items, 2)  # B911: 11


batched(range(3), 2)  # B911: 0
bt(range(3), 2)  # B911: 0
