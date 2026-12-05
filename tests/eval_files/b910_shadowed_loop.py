"""
Should emit:
B910 - on line 22
"""

# A module-level for or with target replaces defaultdict and zip.
import collections
import contextlib
from collections import defaultdict

for defaultdict in (collections.Counter,):
    print(defaultdict.__name__)

_ = defaultdict(int)

with contextlib.nullcontext(lambda *iterables: iterables) as zip:
    pass

_ = zip("a", "bc")

# collections.defaultdict() is still reported
_ = collections.defaultdict(int)  # B910: 4
