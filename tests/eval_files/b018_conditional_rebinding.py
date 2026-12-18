from builtins import reversed, sorted

import mylib

if mylib.use_custom_sort:
    sorted = mylib.sort_in_place

sorted([3, 1, 2])


def configure():
    if mylib.use_custom_sort:
        reversed = mylib.reverse_in_place


reversed([1, 2])  # B018: 0, "Call"
