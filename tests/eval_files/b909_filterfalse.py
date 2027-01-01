import itertools
import itertools as it
from itertools import filterfalse
from itertools import filterfalse as reject

for item in itertools.filterfalse(None, items):
    items.remove(item)  # B909: 4
for index, _item in enumerate(reject(is_valid, items)):
    items.pop(index)  # B909: 4
for key, _value in it.filterfalse(is_valid, data.items()):
    del data[key]  # B909: 4

# Unlike map(), filterfalse() yields the original keys.
for key in filterfalse(is_valid, data):
    data[key] = 0
    data.pop(key)  # B909: 4
for item in reject(is_valid, items.copy()):
    items.remove(item)
for item in filterfalse(is_valid, reversed(items)):
    items.remove(item)
for item in other.filterfalse(is_valid, items):
    items.remove(item)


def shadowed(items, it, filterfalse):
    for item in it.filterfalse(is_valid, items):
        items.remove(item)
    for item in filterfalse(is_valid, items):
        items.remove(item)
