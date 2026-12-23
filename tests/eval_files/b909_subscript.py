slot = [None]
items = [1, 2, 3]
for slot[0] in items:
    items.pop()  # B909: 4

for slot[0] in items:
    items[:] = []  # B909: 4

mapping = {"a": 1}
for slot[0] in mapping:
    mapping[slot[0]] = 2

for slot[0] in mapping:
    del mapping[slot[0]]  # B909: 4

for slot[0] in items:
    items.clear()
    break
