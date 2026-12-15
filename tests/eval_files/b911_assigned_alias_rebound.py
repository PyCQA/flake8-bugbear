"""
Should emit:
B911 - on line 13
"""

# A later assignment replaces bt = itertools.batched.
import itertools

import mylib

bt = itertools.batched
bt = mylib.batched
itertools.batched(range(3), 2)  # B911: 0
bt(range(3), 2)
