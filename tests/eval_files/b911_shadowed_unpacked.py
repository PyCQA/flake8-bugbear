"""
Should emit:
B911 - on line 16
"""

# Unpacking into batched replaces the imported itertools.batched.
import itertools
from itertools import batched

from more_itertools import chunked

batched, size = chunked, 2

batched(range(3), size)
[*_, batched] = [chunked]
itertools.batched(range(3), size)  # B911: 0
