# An optional module can replace a builtin with an eager function.
try:
    from helpers import map
except ImportError:
    pass

map(print, items)

try:
    from helpers import measure as len
except ImportError:
    pass

len(items)

# A compatibility fallback that explicitly imports the builtin still counts.
try:
    from helpers import filter
except ImportError:
    from builtins import filter

filter(None, items)  # B018: 0, "Call"


def other_scope():
    from helpers import reversed

    reversed(items)


reversed(items)  # B018: 0, "Call"
