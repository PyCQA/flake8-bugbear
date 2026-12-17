"""
Should emit:
B018 - on lines 22, 31, 39, 46
"""

# The module's own len() is not the builtin, so calling it as a statement may
# well do the work. The same goes for a name imported from elsewhere.
from mylib import sorted


def len(items):
    print(items)
    return 0


def use(items):
    len(items)
    sorted(items)


def check(items):
    tuple(items)  # B018: 4, "Call"


# A method named like a builtin does not replace the builtin.
class Sized:
    def max(self): ...


def use_max(items):
    max(items)  # B018: 4, "Call"


# Nor does a parameter of an unrelated function.
def f(any=any): ...


def g(items):
    any(items)  # B018: 4, "Call"


# A local import of the builtin restores it despite the module's own len().
def restored(items):
    from builtins import len

    len(items)  # B018: 4, "Call"


# A parameter of this function is not the builtin.
def own_parameter(items, min):
    min(items)
