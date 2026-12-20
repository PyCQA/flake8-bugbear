import collections
from collections import defaultdict
from collections import defaultdict as dd


def custom_mapping(defaultdict):
    return defaultdict(int)


def custom_alias(dd):
    return dd(int)


def custom_factory(int):
    return collections.defaultdict(int)


def local_factory():
    int = str
    return defaultdict(int)


def counts():
    return dd(int)  # B910: 11


def counts_with_local_import():
    from builtins import int

    return defaultdict(int)  # B910: 11
