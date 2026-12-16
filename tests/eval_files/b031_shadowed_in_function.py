"""
Should emit:
B031 - on line 33
B031 - on line 37
"""

# The module imports itertools.groupby, but a parameter or local variable of a
# function hides it there.
import itertools
from itertools import groupby
from itertools import groupby as gb


def summarize(rows, key, groupby):
    for _, group in groupby(rows, key):
        print(list(group), list(group))


def summarize_alias(rows, key, gb):
    for _, group in gb(rows, key):
        print(list(group), list(group))


def summarize_local(rows, key):
    groupby = sorted
    for _, group in groupby(rows, key=key):
        print(list(group), list(group))


def reassigned(rows, key):
    gb = itertools.groupby
    for _, group in gb(rows, key):
        print(list(group), list(group))  # B031: 32, "group"


for _, v in groupby(None, None):
    print(list(v), list(v))  # B031: 24, "v"
