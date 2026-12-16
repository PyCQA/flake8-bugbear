"""
Should emit:
B911 - on line 14
"""

# batched assigned to another name at module level is itertools.batched.
import itertools as it

import more_itertools

bt = it.batched
mbt = more_itertools.batched

for chunk in bt(range(3), 2):  # B911: 13
    print(chunk)


bt(range(3), 2, strict=True)
mbt(range(3), 2)
