"""
Should emit:
B034 - on lines 12, 13, 14, 20, 29
"""

import re as regex
from operator import sub as op_sub
from re import split as re_split
from re import subn
from shlex import split as shlex_split

regex.sub("a", "b", "aaa", regex.IGNORECASE)  # B034: 27, "sub", "count"
subn("a", "b", "aaa", 5)  # B034: 22, "subn", "count"
re_split(" ", "a a a", 2)  # B034: 23, "split", "maxsplit"


def local_import():
    from re import split as local_split

    local_split(" ", "a a a", 2)  # B034: 30, "split", "maxsplit"


class Splitter:
    def split(self, sep, text, maxsplit):
        return text.split(sep, maxsplit)


# Method in a class body does not shadow the module-level import.
re_split(" ", "a a a", 2)  # B034: 23, "split", "maxsplit"

regex.sub("a", "b", "aaa", flags=regex.IGNORECASE)
subn("a", "b", "aaa", count=5)
re_split(" ", "a a a", maxsplit=2)
op_sub(10, 3)
shlex_split("a b", False, True)


def shadowed_param(re_split):
    re_split(" ", "a a a", 2)


def shadowed_local(fn):
    subn = fn
    subn("a", "b", "aaa", 5)


def shadowed_comprehension(funcs):
    return [re_split(" ", "a a a", 2) for re_split in funcs]


def shadowed_inner_def():
    def subn(a, b, c, d):
        return c

    return subn("a", "b", "aaa", 5)

