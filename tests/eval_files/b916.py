A = []  # B916: 0, "A", "tuple"
B_2: dict[str, int] = {"a": 1}  # B916: 0, "B_2", "types.MappingProxyType"
LOW = values = {1, 2}  # B916: 0, "LOW", "frozenset"
items = FLAGS = {1, 2}  # B916: 8, "FLAGS", "frozenset"
NUMBERS = [i for i in range(3)]  # B916: 0, "NUMBERS", "tuple"
SET = {i for i in range(3)}  # B916: 0, "SET", "frozenset"
LOOKUP = {i: i for i in range(3)}  # B916: 0, "LOOKUP", "types.MappingProxyType"

if condition:
    COLORS = ["red"]  # B916: 4, "COLORS", "tuple"

lowercase = []
Mixed_Case = {}
UNANNOTATED: list[str]
TUPLE = ("a", "b")
INTEGER = 1
MAYBE = make_object()
ALIAS = A
THING.ONE = []
LEFT, RIGHT = ([], [])


def example():
    LOCAL = []


class Example:
    LOCAL = {}
