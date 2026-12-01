"""
Should emit:
B910 - on lines 11, 17
"""

# defaultdict() imported from collections under another name is collections.defaultdict.
from collections import defaultdict as dd

from more_collections import defaultdict as mdd

_ = dd(int)  # B910: 4


def counts():
    from collections import defaultdict as _defaultdict

    return _defaultdict(int)  # B910: 11


_ = dd(list)
_ = mdd(int)
