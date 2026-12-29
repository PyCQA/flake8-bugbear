# A parameter or a method in an unrelated scope doesn't hide the lazy builtin.
def dispatch(items, map):
    map(print, items)


class Query:
    def filter(self, predicate): ...


def discard(items):
    map(print, items)  # B018: 4, "Call"
    filter(None, items)  # B018: 4, "Call"


# Conversely, an explicit import doesn't override a local binding.
from builtins import reversed


def reverse_in_place(items, reversed):
    reversed(items)


reversed([1, 2])  # B018: 0, "Call"
