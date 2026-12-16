"""
Should emit:
B031 - on line 20
"""

# groupby assigned to another name at module level is itertools.groupby.
import itertools

import other

gb = itertools.groupby
ogb = other.groupby

for _, group in ogb(None, None):
    list(group)
    list(group)

for _, group in gb(None, None):
    list(group)
    list(group)  # B031: 9, "group"
