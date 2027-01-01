# OPTIONS: select=["B918"]

for item in items:
    print(item)
print(item)  # B918: 6, "item"

value: item
type Alias = item


def deferred(value: item) -> item:
    pass
