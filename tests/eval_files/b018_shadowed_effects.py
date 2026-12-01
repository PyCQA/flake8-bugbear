"""
Should emit:
B018 - on line 25
"""

# The module's own len() is not the builtin, so calling it as a statement may
# well do the work. The same goes for a name imported from elsewhere.
import os


def len(items):
    os.stat("probe")
    return 0


from mylib import sorted  # noqa: E402


def use(items):
    len(items)
    sorted(items)


def check(items):
    tuple(items)  # B018: 4, "Call"
