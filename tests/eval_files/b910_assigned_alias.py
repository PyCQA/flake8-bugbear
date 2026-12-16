"""
Should emit:
B910 - on line 14
"""

# defaultdict assigned to another name at module level is collections.defaultdict.
import collections

import more_collections

dd = collections.defaultdict
mdd = more_collections.defaultdict

_ = dd(int)  # B910: 4
_ = dd(list)
_ = mdd(int)
