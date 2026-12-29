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

# Python 2 compatibility imports leave these as builtins on Python 3.
try:
    from itertools import izip as zip
except ImportError:
    pass

zip(a, b, strict=True)  # B018: 0, "Call"
_ = zip(a, b)  # B905: 4

try:
    from six.moves import enumerate
except ImportError:
    pass

enumerate(items)  # B018: 0, "Call"
