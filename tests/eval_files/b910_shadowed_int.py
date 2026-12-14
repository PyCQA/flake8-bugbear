import collections
from collections import defaultdict

from mylib import int

# A custom factory need not return zero for a missing key.
_ = defaultdict(int)
_ = collections.defaultdict(int)

# zip is still the builtin.
_ = zip("a", "bc")  # B905: 4
