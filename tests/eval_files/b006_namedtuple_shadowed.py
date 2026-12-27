from mylib import NamedTuple as Record


class NamedTuple:
    pass


class Settings(NamedTuple):
    tags: list[str] = []


class Row(Record):
    tags: list[str] = []


def sort(items=[]):  # B006: 15
    return sorted(items)
