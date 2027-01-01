# `zip(x, y)` reads both `x` and `y` while the loop runs.
for elem, _other in zip(some_list, other_list, strict=True):
    some_list.remove(elem)  # B909: 4
for _elem, other in zip(some_list, other_list, strict=True):
    other_list.remove(other)  # B909: 4
for elem, other in zip(some_list, other_list, strict=True):
    some_list.remove(elem)  # B909: 4
    other_list.remove(other)  # B909: 4
for elem, _following in zip(some_list, some_list[1:], strict=False):
    some_list.remove(elem)  # B909: 4
for key, _value in zip(mydict, mydict.values(), strict=True):
    del mydict[key]  # B909: 4
for _i, (elem, _other) in enumerate(zip(some_list, other_list, strict=True)):
    some_list.remove(elem)  # B909: 4
for (_i, elem), _other in zip(enumerate(some_list), other_list, strict=True):
    some_list.remove(elem)  # B909: 4
for elem, _other in zip(some_list, reversed(other_list), strict=True):
    some_list.remove(elem)  # B909: 4
for i, _elem in zip(range(10), some_list, strict=True):
    some_list[i:] = []  # B909: 4
for elem, _rest in zip(some_list, zip(mydict, other_list, strict=True), strict=True):
    some_list.remove(elem)  # B909: 4
    mydict.clear()  # B909: 4
    other_list.clear()  # B909: 4
for elem, _other in filter(is_old, zip(some_list, other_list, strict=True)):
    some_list.remove(elem)  # B909: 4

# The same mutation is reported once.
for elem, _other in zip(some_list, some_list, strict=True):
    some_list.append(elem)  # B909: 4

# Replacing an item keeps the size.
for i, elem in zip(range(10), some_list, strict=True):
    some_list[i] = elem * 2
for key, value in zip(mydict, other_list, strict=True):
    mydict[key] = value

# A copy, a safe order, or the loop ends after the mutation.
for elem, _following in zip(some_list[:], some_list[1:], strict=False):
    some_list.remove(elem)
for elem, _other in list(zip(some_list, other_list, strict=True)):
    some_list.remove(elem)
for elem, _other in zip(reversed(some_list), other_list, strict=True):
    some_list.remove(elem)
for elem, _other in zip(some_list, other_list, strict=True):
    some_list.remove(elem)
    break

# Unpacking reads the whole list before the loop starts.
for elem, _other in zip(*some_list, strict=True):
    some_list.remove(elem)

# Not the builtin.
for elem, _other in other.zip(some_list, other_list):
    some_list.remove(elem)


def shadowed_zip(items, others, zip):
    for item, _other in zip(items, others):
        items.remove(item)


# Only the first name is replaced by the loop target.
for some_list, _other in zip(some_list, other_list, strict=True):  # B020: 4
    some_list.clear()
    other_list.clear()  # B909: 4
