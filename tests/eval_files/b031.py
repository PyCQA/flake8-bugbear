"""
Should emit:
B031 - on lines 30, 34, 43
"""

import itertools
from itertools import groupby

shoppers = ["Jane", "Joe", "Sarah"]
items = [
    ("lettuce", "greens"),
    ("tomatoes", "greens"),
    ("cucumber", "greens"),
    ("chicken breast", "meats & fish"),
    ("salmon", "meats & fish"),
    ("ice cream", "frozen items"),
]

carts = {shopper: [] for shopper in shoppers}


def collect_shop_items(shopper, items):
    # Imagine this an expensive database query or calculation that is
    # advantageous to batch.
    carts[shopper] += items


# Group by shopping section
for _section, section_items in groupby(items, key=lambda p: p[1]):
    for shopper in shoppers:
        collect_shop_items(shopper, section_items) # B031: 36, "section_items"

for _section, section_items in groupby(items, key=lambda p: p[1]):
    collect_shop_items("Jane", section_items)
    collect_shop_items("Joe", section_items) # B031: 30, "section_items"


for _section, section_items in groupby(items, key=lambda p: p[1]):
    # This is ok
    collect_shop_items("Jane", section_items)

for _section, section_items in itertools.groupby(items, key=lambda p: p[1]):
    for shopper in shoppers:
        collect_shop_items(shopper, section_items) # B031: 36, "section_items"

for group in groupby(items, key=lambda p: p[1]):
    # This is bad, but not detected currently
    collect_shop_items("Jane", group[1])
    collect_shop_items("Joe", group[1])


#  Make sure we ignore - but don't fail on more complicated invocations
for _key, (_value1, _value2) in groupby(
    [("a", (1, 2)), ("b", (3, 4)), ("a", (5, 6))], key=lambda p: p[1]
):
    collect_shop_items("Jane", group[1])
    collect_shop_items("Joe", group[1])

#  Make sure we ignore - but don't fail on more complicated invocations
for (_key1, _key2), (_value1, _value2) in groupby(
    [(("a", "a"), (1, 2)), (("b", "b"), (3, 4)), (("a", "a"), (5, 6))],
    key=lambda p: p[1],
):
    collect_shop_items("Jane", group[1])
    collect_shop_items("Joe", group[1])


# Annotating the loop variable is not a second usage of the generator (#465)
for _section, section_items in groupby(items, key=lambda p: p[1]):
    section_items: list
    collect_shop_items("Jane", section_items)


# Mutually exclusive branches cannot consume the group more than once (#465)
for _section, section_items in groupby(items, key=lambda p: p[1]):
    if _section == "greens":
        collect_shop_items("Jane", section_items)
    else:
        collect_shop_items("Joe", section_items)

# Only the selected arm of a conditional expression consumes the group.
for key, group in groupby(items):
    result = list(group) if key else tuple(group)
    print(group)  # B031: 10, "group"

for key, group in groupby(items):
    result = list(group) if key == "a" else tuple(group) if key == "b" else set(group)

# The test runs before the selected arm, and uses in one arm still add up.
for _, group in groupby(items):
    result = list(group) if any(group) else []  # B031: 18, "group"

for key, group in groupby(items):
    result = (list(group), tuple(group)) if key else []  # B031: 33, "group"

# Each arm of an if/elif/else chain is also mutually exclusive
for _section, section_items in groupby(items, key=lambda p: p[1]):
    if _section == "greens":
        collect_shop_items("Jane", section_items)
    elif _section == "meats & fish":
        collect_shop_items("Joe", section_items)
    else:
        collect_shop_items("Sarah", section_items)

# Repeated uses on the same path must still warn
for _section, section_items in groupby(items, key=lambda p: p[1]):
    if _section == "greens":
        collect_shop_items("Jane", section_items)
        collect_shop_items("Joe", section_items)  # B031: 34, "section_items"
    else:
        collect_shop_items("Sarah", section_items)

# A use after a conditional can follow a use inside either branch
for _section, section_items in groupby(items, key=lambda p: p[1]):
    if _section == "greens":
        collect_shop_items("Jane", section_items)
    collect_shop_items("Joe", section_items)  # B031: 30, "section_items"

# A use in the condition happens before either branch
for _section, section_items in groupby(items, key=lambda p: p[1]):
    if list(section_items):
        collect_shop_items("Jane", section_items)  # B031: 35, "section_items"
    else:
        collect_shop_items("Joe", section_items)  # B031: 34, "section_items"


# Conditional branches in a repeating while body can run on different iterations
for _section, section_items in groupby(items, key=lambda p: p[1]):
    while shoppers:
        if _section == "greens":
            collect_shop_items("Jane", section_items)  # B031: 39, "section_items"
        else:
            collect_shop_items("Joe", section_items)  # B031: 38, "section_items"


async def async_shoppers():
    yield "Jane"


# The same applies to async for bodies
async def collect_async_groups():
    for _section, section_items in groupby(items, key=lambda p: p[1]):
        async for shopper in async_shoppers():
            if shopper == "Jane":
                collect_shop_items("Jane", section_items)  # B031: 43, "section_items"
            else:
                collect_shop_items("Joe", section_items)  # B031: 42, "section_items"


# Materializing the generator under its original name makes it reusable (#395)
for _section, section_items in groupby(items, key=lambda p: p[1]):
    section_items = list(section_items)
    collect_shop_items("Jane", section_items)
    collect_shop_items("Joe", section_items)

for _section, section_items in groupby(items, key=lambda p: p[1]):
    section_items = tuple(section_items)
    for shopper in shoppers:
        collect_shop_items(shopper, section_items)

# Annotated and chained assignments also replace the original binding
for _, group in groupby(items):
    group: list = list(group)
    print(group)
    print(group)

for _, group in groupby(items):
    saved = group = list(group)
    print(group)
    print(saved)

# The generator is reusable after every branch has materialized it
for _, group in groupby(items):
    if shoppers:
        group = list(group)
    else:
        group = tuple(group)
    print(group)
    print(group)

# A branch that only consumes the generator still makes later uses unsafe
for _, group in groupby(items):
    if shoppers:
        group = list(group)
    else:
        print(group)
    print(group)  # B031: 10, "group"

# A branch can leave the original generator untouched
for _, group in groupby(items):
    if shoppers:
        group = list(group)
    print(group)
    print(group)  # B031: 10, "group"

# Materialization must still warn if the generator has already been used
for _, group in groupby(items):
    print(group)
    group = list(group)  # B031: 17, "group"
    print(group)

# Saving to another name does not make the original generator reusable
for _, group in groupby(items):
    saved = list(group)
    print(group)  # B031: 10, "group"

# Arbitrary calls, including iter(), may return the original iterator
for _, group in groupby(items):
    group = iter(group)
    print(group)  # B031: 10, "group"

# Nested loops may execute zero times, leaving the original generator intact
for _, group in groupby(items):
    for _shopper in shoppers:
        group = list(group)  # B031: 21, "group"
    print(group)
    print(group)  # B031: 10, "group"

for _, group in groupby(items):
    while shoppers:
        group = tuple(group)  # B031: 22, "group"
    print(group)
    print(group)  # B031: 10, "group"

# Assignments in deferred bodies do not replace the enclosing loop variable
for _, group in groupby(items):
    def materialize_later(group):
        if shoppers:
            group = list(group)
        else:
            group = tuple(group)
    print(group)
    print(group)  # B031: 10, "group"

# Short/empty or wrong-arity unpacking targets must not raise IndexError
for () in groupby(items):
    pass

for (_section,) in groupby(items):
    pass

for [_section] in groupby(items):
    pass

for _a, _b, _c in groupby(items):
    pass

# List unpacking of (key, group) is still checked
for [_section, section_items] in groupby(items, key=lambda p: p[1]):
    collect_shop_items("Jane", section_items)
    collect_shop_items("Joe", section_items)  # B031: 30, "section_items"

# Rebinding to a new container built from the group makes the name reusable
for _, group in groupby(items):
    group = tuple(map(str, group))
    print(group)
    print(group)

for _, group in groupby(items):
    group = sorted(group, key=str)
    print(group)
    print(group)

for _, group in groupby(items):
    group = set(group)
    print(group)
    print(group)

for _, group in groupby(items):
    group = dict(group)
    print(group)
    print(group)

for _, group in groupby(items):
    group = [name for name, _ in group]
    print(group)
    print(group)

for _, group in groupby(items):
    group = {name for name, _ in group}
    print(group)
    print(group)

for _, group in groupby(items):
    group = {name: section for name, section in group}
    print(group)
    print(group)

for _, group in groupby(items):
    group = [*group]
    print(group)
    print(group)

for section, group in groupby(items):
    group = {"section": section, "items": [*group]}
    print(group)
    print(group)

# Part of a new container, or an operation on one, doesn't hold the generator
for _, group in groupby(items):
    group = list(group)[:5]
    print(group)
    print(group)

for _, group in groupby(items):
    group = sorted(group, key=str)[0]
    print(group)
    print(group)

for _, group in groupby(items):
    group = shoppers + list(group)
    print(group)
    print(group)

for _, group in groupby(items):
    group = list(group) or None
    print(group)
    print(group)

for key, group in groupby(items):
    group = tuple(group) if key else ()
    print(group)
    print(group)

# Neither does a value that isn't made from the group
for key, group in groupby(items):
    print(key, list(group))
    group = carts[key]
    print(group)
    print(group)

# One of the results is still the original generator
for key, group in groupby(items):
    group = list(group) if key else group
    print(group)  # B031: 10, "group"

for _, group in groupby(items):
    group = [group][0]
    print(group)  # B031: 10, "group"

for _, group in groupby(items):
    group = group or []
    print(group)  # B031: 10, "group"

# A slice of an iterator over the group
for _, group in groupby(items):
    group = itertools.islice(group, 5)
    print(group)  # B031: 10, "group"

# These still hold the original generator
for _, group in groupby(items):
    group = (item for item in group)
    print(group)  # B031: 10, "group"

for section, group in groupby(items):
    group = (section, group)
    print(group)  # B031: 10, "group"

for section, group in groupby(items):
    group = {"section": section, "items": group}
    print(group)  # B031: 10, "group"

# The comprehension itself still uses the group
for _, group in groupby(items):
    print(group)
    group = [name for name, _ in group]  # B031: 33, "group"
    print(group)

# map() is lazy, so it may still wrap the original generator
for _, group in groupby(items):
    group = map(str, group)
    print(group)  # B031: 10, "group"

# A nested loop that rebinds the name refers to the new value in its body
for _, group in groupby(items):
    for _, group in groupby(group):  # B020: 11, "group"  # B045: 11, "group"
        print(group)
        print(group)  # B031: 14, "group"

for _, group in groupby(items):
    for group in shoppers:  # B045: 8, "group"
        print(group)
        print(group)

# The outer generator is still consumed by the nested loop's iterable
for _, group in groupby(items):
    print(group)
    for group in group:  # B020: 8, "group"  # B045: 8, "group"  # B031: 17, "group"
        print(group)

# Only a name the nested loop assigns rebinds it, not one it reads
for _, group in groupby(items):
    for d[group] in range(3):
        print(d, group)  # B031: 17, "group"

for _, group in groupby(items):
    for group.x in range(3):
        print(group)  # B031: 14, "group"

# The nested loop's else still sees the outer group if the loop never ran
for _, group in groupby(items):
    print(group)
    for _x, group in enumerate(items):  # B045: 12, "group"
        print(group)
    else:
        print(group)  # B031: 14, "group"

# A comprehension inside a subscript target binds its own name, not the group
for _, group in groupby(items):
    for d[sum(1 for group in range(1))] in [0, 1]:
        print(d, sum, range, group)  # B031: 29, "group"


# A parameter named like the builtin need not build a new container
def materialize_with(sorted, items):
    for _, group in groupby(items):
        group = sorted(group)
        print(group)  # B031: 14, "group"
        print(group)  # B031: 14, "group"


# next() takes a single item, so the rest of the group can still be used once
for _, group in groupby(items):
    first = next(group)
    print(first, list(group))

for _, group in groupby(items):
    first = next(group, None)
    second = next(group, None)
    for item in group:
        print(first, second, item)

for _, group in groupby(items):
    while (item := next(group, None)) is not None:
        print(item)

for _, group in groupby(items):
    first = next(group)
    print(group)
    print(group)  # B031: 10, "group"

# After the group has been consumed, next() has nothing left to take
for _, group in groupby(items):
    print(list(group))
    last = next(group, None)  # B031: 16, "group"

# The default is evaluated before next() takes the item
for _, group in groupby(items):
    first = next(group, list(group))
    print(group)  # B031: 10, "group"


def with_own_next(next, items):
    for _, group in groupby(items):
        first = next(group)
        print(first, list(group))  # B031: 26, "group"


# A branch that leaves the loop body can't be followed by a later use
for key, group in groupby(items):
    if key == "greens":
        print(list(group))
        continue
    print(list(group))

for key, group in groupby(items):
    if key == "greens":
        print(list(group))
        continue
    elif key == "frozen items":
        print(tuple(group))
        break
    print(list(group))

for key, group in groupby(items):
    if key != "greens":
        pass
    else:
        print(list(group))
        raise ValueError(key)
    print(list(group))


def first_groups(items):
    for key, group in groupby(items):
        if key == "greens":
            if items:
                return list(group)
            else:
                return tuple(group)
        print(list(group))


# Repeated uses on the same path must still warn
for key, group in groupby(items):
    if key == "greens":
        print(list(group))
        print(list(group))  # B031: 19, "group"
        continue
    print(list(group))
    print(list(group))  # B031: 15, "group"

for _, group in groupby(items):
    if any(group):
        continue
    print(list(group))  # B031: 15, "group"

# Only one of the inner branches leaves
for key, group in groupby(items):
    if key == "greens":
        print(list(group))
        if items:
            continue
    print(list(group))  # B031: 15, "group"

# `break` only leaves the nested loop
for _, group in groupby(items):
    for shopper in shoppers:
        if shopper == "Jane":
            print(list(group))  # B031: 23, "group"
            break
    print(list(group))  # B031: 15, "group"

# The handler runs after the branch that raises
for key, group in groupby(items):
    try:
        if key == "greens":
            print(list(group))
            raise ValueError(key)
    except ValueError:
        print(list(group))  # B031: 19, "group"

# The path that leaves doesn't hide that the others have saved the group
for key, group in groupby(items):
    if key == "greens":
        if items:
            continue
        group = list(group)
    else:
        group = sorted(group)
    print(group)
    print(group)

for key, group in groupby(items):
    if key == "greens":
        if items:
            print(list(group))
            continue
    print(list(group))

# After `break` the group is used up, although the other path saves it
for _, group in groupby(items):
    for shopper in shoppers:
        if shopper == "Jane":
            print(list(group))  # B031: 23, "group"
            break
        group = list(group)  # B031: 21, "group"
    print(list(group))  # B031: 15, "group"

for _, group in groupby(items):
    for shopper in shoppers:
        if shopper:
            if shopper == "Jane":
                print(list(group))  # B031: 27, "group"
                break
            break
    print(list(group))  # B031: 15, "group"


# Only one case of a match statement consumes the group
for key, group in groupby(items):
    match key:
        case "greens":
            print(list(group))
        case "frozen items":
            print(tuple(group))
        case _:
            print(set(group))

# Repeated uses on the same path must still warn
for key, group in groupby(items):
    match key:
        case "greens":
            print(list(group))
            print(list(group))  # B031: 23, "group"
        case _:
            print(list(group))

for key, group in groupby(items):
    match key:
        case "greens":
            print(list(group))
    print(list(group))  # B031: 15, "group"

# The subject and the guards are evaluated before a case body
for _, group in groupby(items):
    match list(group):
        case []:
            print(list(group))  # B031: 23, "group"

for key, group in groupby(items):
    match key:
        case "greens" if any(group):
            pass
        case _:
            print(list(group))  # B031: 23, "group"

# If no case matches, the name still refers to the original generator
for key, group in groupby(items):
    match key:
        case "greens":
            group = list(group)
    print(group)
    print(group)  # B031: 10, "group"


def enumerated_groups(items, collect_shop_items):
    for i, (_section, section_items) in enumerate(groupby(items, key=lambda p: p[1])):
        collect_shop_items(i, section_items)
        collect_shop_items(i, section_items)  # B031: 30, "section_items"

    for _i, (_section, section_items) in enumerate(itertools.groupby(items), start=1):
        for shopper in shoppers:
            collect_shop_items(shopper, section_items)  # B031: 40, "section_items"

    for i, (_section, section_items) in enumerate(groupby(items)):
        section_items = list(section_items)
        collect_shop_items(i, section_items)
        collect_shop_items(i, section_items)

    # the second target is the whole (key, group) pair
    for i, pair in enumerate(groupby(items)):
        collect_shop_items(i, pair)
        collect_shop_items(i, pair)

    # not a loop over groupby()
    for i, (_first, second) in enumerate(items.pairs()):
        collect_shop_items(i, second)
        collect_shop_items(i, second)


def enumerate_is_not_the_builtin(items, enumerate, collect_shop_items):
    for i, (_section, section_items) in enumerate(groupby(items)):
        collect_shop_items(i, section_items)
        collect_shop_items(i, section_items)

# A comprehension is a loop too: its conditions and result can use the group once
first_and_last = {min(group): max(group) for _, group in groupby(items)}  # B031: 34, "group"
non_empty = [list(group) for _, group in groupby(items) if any(group)]  # B031: 18, "group"
totals = [(sum(group), len(list(group))) for _, group in groupby(items)]  # B031: 32, "group"
numbered = [(sum(g), len(list(g))) for i, (_, g) in enumerate(groupby(items))]  # B031: 30, "g"

by_section = {section: list(group) for section, group in groupby(items)}
flat = [item for _, group in groupby(items) for item in group]
either = [list(group) if key else tuple(group) for key, group in groupby(items)]
heads_and_tails = [(next(group), list(group)) for _, group in groupby(items)]

# Its further generators are nested loops
pairs = [(a, b) for _, group in groupby(items) for a in group for b in group]  # B031: 71, "group"
sized = [(item, len(list(group))) for _, group in groupby(items) for item in group]  # B031: 25, "group"
shared = [(shopper, list(group)) for _, group in groupby(items) for shopper in shoppers]  # B031: 25, "group"

# `for name in [value]` runs once, to assign a variable
titled = [(title, list(group)) for key, group in groupby(items) for title in [key.title()]]
sizes = [(sum(group), len(group)) for _, group in groupby(items) for group in [list(group)]]
carted = [
    (shopper, sum(group), len(group))
    for _, group in groupby(items)
    for shopper in shoppers
    for group in [list(group)]
]

# A comprehension in the body of a loop is a nested loop as well
for _, group in groupby(items):
    known = [shopper for shopper in shoppers if shopper in group]  # B031: 59, "group"

for _, group in groupby(items):
    known = [item for item in group if item in shoppers]

# Only its first iterable sees a group that has the name of its own variable
for _, group in groupby(items):
    print(list(group))
    names = [group for group in shoppers]
    rest = [group for group in group]  # B031: 31, "group"

nested = [[list(group) for _, group in groupby(group)] for _, group in groupby(items)]

# An assignment expression or a tuple assignment can save the group too
for key, group in groupby(items):
    if len(group := list(group)) > 1:
        print(group)
    print(key, group)

for key, group in groupby(items):
    if (group := sorted(group)) and key:
        print(group, len(group))
    print(group)

for _, group in groupby(items):
    print(len(group := [*group]), group, group)

for _, group in groupby(items):
    for item in (group := list(group)):
        print(item, group)
    print(group)

for key, group in groupby(items):
    key, group = key.title(), list(group)
    print(group)
    print(group)

# These may still hold the generator
for _, group in groupby(items):
    print(group := iter(group))
    print(group)  # B031: 10, "group"

for key, group in groupby(items):
    key, group = list(key), [group]
    print(group)  # B031: 10, "group"

for key, group in groupby(items):
    key, group = list(group), group  # B031: 30, "group"

# An assignment expression that may not run doesn't replace the group after it
for key, group in groupby(items):
    if key and (group := list(group)):
        pass
    print(group)
    print(group)  # B031: 10, "group"

for _, group in groupby(items):
    print(1 < 2 < len(group := list(group)))
    print(group)
    print(group)  # B031: 10, "group"

for _, group in groupby(items):
    sizes = [len(group := list(group)) for _ in shoppers]  # B031: 31, "group"
    print(group)
    print(group)  # B031: 10, "group"

for _, group in groupby(items):
    later = lambda: (group := [])
    print(group)
    print(group)  # B031: 10, "group"

for key, group in groupby(items):
    match key:
        case "greens" if (group := list(group)):
            print(group)
            print(group)
        case _:
            print(group)
            print(group)  # B031: 18, "group"
