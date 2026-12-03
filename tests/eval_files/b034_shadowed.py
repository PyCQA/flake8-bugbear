"""
Should emit:
B034 - on line 14
"""

import re
from re import split
from shlex import split

# Replaced by shlex.split at module level.
split("a b", False, True)

re.split(" ", "a a a", 2)  # B034: 23, "split", "maxsplit"
