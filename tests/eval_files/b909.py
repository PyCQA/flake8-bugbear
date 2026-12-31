"""
Should emit:
B999 - on lines 11, 25, 26, 40, 46
"""

# lists

some_list = [1, 2, 3]
some_other_list = [1, 2, 3]
for elem in some_list:
    # errors
    some_list.remove(elem) # B909: 4
    del some_list[2] # B909: 4
    some_list.append(elem) # B909: 4
    some_list.sort() # B909: 4
    some_list.reverse() # B909: 4
    some_list.clear() # B909: 4
    some_list.extend([1, 2]) # B909: 4
    some_list.insert(1, 1) # B909: 4
    some_list.pop(1) # B909: 4
    some_list.pop() # B909: 4

    # conditional break should error
    if elem == 2:
        some_list.remove(elem) # B909: 8
        if elem == 3:
            break

    # non-errors
    some_other_list.remove(elem)
    del some_list
    del some_other_list
    found_idx = some_list.index(elem)
    some_list = 3

    # unconditional break should not error
    if elem == 2:
        some_list.remove(elem)
        break


# dicts
mydicts = {'a': {'foo': 1, 'bar': 2}}

for elem in mydicts:
    # errors
    mydicts.popitem() # B909: 4
    mydicts.setdefault('foo', 1) # B909: 4
    mydicts.update({'foo': 'bar'}) # B909: 4

    # no errors
    elem.popitem()
    elem.setdefault('foo', 1)
    elem.update({'foo': 'bar'})

# sets

myset = {1, 2, 3}

for _ in myset:
    # errors
    myset.update({4, 5}) # B909: 4
    myset.intersection_update({4, 5}) # B909: 4
    myset.difference_update({4, 5}) # B909: 4
    myset.symmetric_difference_update({4, 5}) # B909: 4
    myset.add(4) # B909: 4
    myset.discard(3) # B909: 4

    # no errors
    del myset


# members
class A:
    some_list: list

    def __init__(self, ls):
        self.some_list = list(ls)


a = A((1, 2, 3))
# ensure member accesses are handled
for elem in a.some_list:
    a.some_list.remove(elem) # B909: 4
    del a.some_list[2] # B909: 4


# Augmented subscript assignments can resize the iterable, too.
for elem in some_list:
    some_list[1:2] += [elem, elem]  # B909: 4
    some_list[1:2] *= 2  # B909: 4
    some_list[0] += elem  # B909: 4
    some_other_list[1:2] += [elem]

for key in mydicts:
    mydicts[key] |= {"foo": 1}

for key, value in mydicts.items():
    mydicts[key] += value

for elem in a.some_list:
    a.some_list[1:2] += [elem]  # B909: 4

for elem in some_list:
    some_list[1:2] += [elem]
    break


# Augassign

foo = [1, 2, 3]
bar = [4, 5, 6]
for _ in foo:
    foo *= 2 # B909: 4
    foo += bar # B909: 4
    foo[1] = 9 #todo # B909: 4
    foo[1:2] = bar # B909: 4
    foo[1:2:3] = bar # B909: 4

foo = {1,2,3}
bar = {4,5,6}
for _ in foo:
    foo |= bar # B909: 4
    foo &= bar # B909: 4
    foo -= bar # B909: 4
    foo ^= bar # B909: 4


# more tests for unconditional breaks
for _ in foo:
    foo.remove(1)
    for _ in bar:
        bar.remove(1)
        break
    break

# should not error
for _ in foo:
    foo.remove(1)
    for _ in bar:
        ...
    break

for _ in foo:
    foo.remove(1)
    if bar:
        bar.remove(1)
        break
    break

lst: list[dict] = [{}, {}, {}]
for dic in lst:
    dic["key"] = False # no error



for grammar in grammars:
    errors[grammar.version] = InvalidInput() # no error



for key in self.hpo_params:
    if key in nni_config:
        nni_config[key] = self.hpo_params[key] # no error


some_dict = {"foo": "bar"}
for key in some_dict:
    some_dict[key] = 3 # no error

for key in some_dict.keys():
    some_dict[key] = 3 # no error

for key in some_dict.keys():
    some_dict.pop(key) # B909: 4

for _ in some_dict.values():
    some_dict.clear() # B909: 4

for value in some_dict.values():
    some_dict[value] = 1 # B909: 4

for key, value in some_dict.items():
    some_dict[key] = value * 2 # no error
    some_dict[key.upper()] = value # B909: 4
    del some_dict[key] # B909: 4

for [key, value] in some_dict.items():
    some_dict[key] = value * 2 # no error
    del some_dict[key] # B909: 4

for item in some_dict.items():
    some_dict[item] = 1 # B909: 4

for key, value in self.some_dict.items():
    self.some_dict.update({key.upper(): value}) # B909: 4

for key in list(some_dict.keys()):
    some_dict.pop(key) # no error


# Visit every branch and the condition of an if statement.
some_list = [1, 2, 3]
for elem in some_list:
    if elem == 1:
        pass
    elif elem == 2:
        some_list.remove(elem) # B909: 8
    else:
        some_list.clear() # B909: 8

for _ in some_list:
    if some_list.pop(): # B909: 7
        break

for elem in some_list:
    if elem == 1:
        some_list.remove(elem) # B909: 8
    else:
        some_list.clear()
        break

for elem in some_list:
    if elem == 1:
        pass
    else:
        some_list.remove(elem) # B909: 8
        if elem == 2:
            break


# Unpacking the loop target does not make mutations to the iterable safe.
records = [("name", 1)]
for name, value in records:
    records.append((name.upper(), value)) # B909: 4
    del records[0] # B909: 4
    records[:1] = []  # B909: 4
    other_records[:1] = []

for [_name, _value] in holder.records:
    holder.records.clear() # B909: 4
    holder.records[1:] += more  # B909: 4

for name, *values in records:
    records += [(name, *values)] # B909: 4

registry = {("group", "name"): 1}
for group, name in registry:
    registry[group, name] = 2 # updating the current key is safe

for group, name in registry.keys():
    if not name:
        del registry[group, name] # B909: 8

for (group, name), value in registry.items():
    registry[group, name] = value * 2
    removed = registry.pop((group, name)) # B909: 14

for *key, _value in registry.items():
    registry.pop(key[0]) # B909: 4

for name, value in records:
    other_records.append((name, value))
    records[:1] = []
    records.clear()
    break

# These targets rebind the iterable name or an attribute receiver.
items = [([1], "label")]
for items, label in items: # B020: 4
    items.append(label)

for holder, label in holder.records: # B020: 4
    holder.records.append(label)

for (group, name), registry in registry.items(): # B020: 19
    registry.pop((group, name))

for [name, *records] in records: # B020: 12
    records.append(name)

# A receiver read to assign into a target is not a rebinding.
for holder.names[0], value in holder.records:
    holder.records.append((holder.names[0], value)) # B909: 4

# A single subscript target also leaves the receiver intact.
for holder.names[0] in holder.records:
    holder.records.append(holder.names[0])  # B909: 4

# Annotating a write can still mutate the iterable.
for key in registry:
    registry[("new", "entry")]: int = 1 # B909: 4
    registry[key]: int = 2  # updating the current key is safe
    registry[("new", "entry")]: int # B032: 4

for key in registry:
    other_registry[key]: int = 1

for _key in registry:
    registry[("new", "entry")]: int = 1
    break

# Unpacking assignment and deletion targets can still mutate the iterable.
for key in registry:
    registry["new"], other = 1, 2 # B909: 4
    [registry["new"], other] = 1, 2 # B909: 4
    other, [registry["new"], extra] = 1, [2, 3] # B909: 4
    other, *registry["new"] = 1, 2, 3 # B909: 4
    result = registry["new"], other = 1, 2 # B909: 4
    del (registry[key], other) # B909: 4
    del [registry[key], other] # B909: 4
    del (other, [registry[key], extra]) # B909: 4

for key in holder.registry:
    holder.registry["new"], other = 1, 2 # B909: 4
    del (holder.registry[key], other) # B909: 4

# Keep the current-key exemption, including unpacked targets over dict views.
for key, value in registry.items():
    registry[key], other = value, 2
    [registry[key], other] = value, 2
    other, *registry[key] = 1, 2, 3
    registry["new"], other = value, 2 # B909: 4

# Reads inside targets and mutations of nested containers do not change registry.
for key in registry:
    registry[key][0], other = 1, 2
    other[registry[key]], extra = 1, 2
    other, registry = 1, 2
    del (registry[key][0], other)
    del [other[registry[key]], extra]
    del (registry, other)
    del [holder.registry, extra]

# Calls in deletion targets can mutate the iterable while computing the target.
for key in registry:
    del other[registry.pop(key)] # B909: 14
    del registry.pop(key).field # B909: 8
    del (other[registry.pop(key)], extra) # B909: 15
    del other[registry[key]]

for key in registry:
    del other[registry.pop(key)]
    break

for _key in registry:
    registry["new"], other = 1, 2
    break

for key in registry:
    del [registry[key], other]
    break

# Assignment targets are written from left to right. A later subscript can
# refer to a rebound iterable or receiver rather than the object being iterated.
for _key in registry:
    registry, registry["new"] = {}, 1
    [registry, registry["new"]] = {}, 1
    other, (registry, registry["new"]) = 1, ({}, 2)
    registry, *registry["new"] = {}, 1, 2
    result = registry, registry["new"] = {}, 1

for _key in holder.registry:
    holder, holder.registry["new"] = replacement, 1
    holder.registry, holder.registry["new"] = {}, 1

# A subscript written before the rebinding still mutates the original iterable.
for _key in registry:
    registry["new"], registry = 1, {} # B909: 4
    other, (registry["new"], registry) = 1, (2, {}) # B909: 4
    *registry["new"], registry = 1, 2, {} # B909: 4

for _key in holder.registry:
    holder.registry["new"], holder = 1, replacement # B909: 4
    holder.registry["new"], holder.registry = 1, {} # B909: 4

# Rebinding a target does not suppress mutating calls evaluated on the RHS.
for key in registry:
    registry, other = {}, registry.pop(key) # B909: 26

# Preserve checks on direct targets: rebinding can leave the object unchanged.
previous_registry = registry
for _key in registry:
    registry = registry["new"] = registry # B909: 4
    registry = registry["new"] = previous_registry # B909: 4

for _key in holder.registry:
    holder.registry = holder.registry["new"] = holder.registry # B909: 4
    holder = holder.registry["new"] = holder # B909: 4

# A statement that mutates the iterable through several targets is reported once.
for _key in registry:
    registry["a"], registry["b"] = 1, 2  # B909: 4
    registry["a"] = registry["b"] = 1  # B909: 4
    del (registry["a"], registry["b"])  # B909: 4
    del registry["a"], registry["b"]  # B909: 4

# After the name is bound to a new container, it no longer refers to the iterable.
for elem in some_list:
    some_list = []
    some_list.append(elem)
    some_list.extend([elem])

for elem in some_list:
    if elem == 2:
        some_list.append(elem) # B909: 8
    else:
        some_list = [x for x in some_list if x != elem]
        some_list.remove(elem)
    some_list.append(elem) # B909: 4

for elem in some_list:
    with open("file") as f:
        some_list = sorted(some_list)
        for line in f:
            some_list.append(line)
    some_list.append(elem) # B909: 4

for _key in registry:
    registry: dict = {}
    registry["new"] = 1

for _ in holder.registry:
    holder.registry = dict(holder.registry)
    holder.registry.clear()

# Rebinding to an expression that may be the iterable itself keeps the check.
for elem in some_list:
    some_list = some_list or []
    some_list.append(elem) # B909: 4

# Only expressions evaluated when a function is defined run in this loop.
for elem in some_list:
    def deferred():
        some_list.append(1)

    async def deferred_async():
        some_list.clear()

    @decorate(some_list.pop())  # B909: 14
    def eager(
        value=some_list.pop(),  # B008: 14 # B909: 14
        *,
        option=some_list.pop(),  # B008: 15 # B909: 15
    ):
        pass

    async def eager_async(
        value=some_list.pop(),  # B008: 14 # B909: 14
    ):
        pass

    class Eager:
        some_list.reverse()  # B909: 8

        def deferred_method(self):
            some_list.remove(1)

    some_list.append(elem)  # B909: 4


# Uncaught raise exits the loop, like break or return.
for elem in some_list:
    some_list.remove(elem)
    raise ValueError("stop")

for elem in some_list:
    if elem == 2:
        some_list.remove(elem)
        raise ValueError("stop")

for elem in some_list:
    if elem == 2:
        some_list.remove(elem)  # B909: 8
        if elem == 3:
            raise ValueError("stop")


# A raise inside a try body with except handlers can be caught and continue the loop.
for elem in some_list:
    try:
        some_list.remove(elem)  # B909: 8
        raise ValueError("caught")
    except ValueError:
        pass

for elem in some_list:
    try:
        if elem == 2:
            some_list.remove(elem)  # B909: 12
            raise ValueError("caught")
    except ValueError:
        pass

for elem in some_list:
    try:
        some_list.remove(elem)  # B909: 8
        raise ValueError("caught")
    except* ValueError:
        pass


# A bare raise inside an except handler is not caught by the same try statement.
for elem in some_list:
    try:
        risky(elem)
    except ValueError:
        some_list.remove(elem)
        raise


# Conditional exits in handlers cannot clear mutations outside the try statement.
for elem in some_list:
    some_list.remove(elem)  # B909: 4
    try:
        risky(elem)
    except ValueError:
        raise
    except TypeError:
        break


# try/finally without except handlers and try/except/else uncaught raises exit the loop.
for elem in some_list:
    try:
        some_list.remove(elem)
        raise ValueError("stop")
    finally:
        cleanup()

for elem in some_list:
    try:
        risky(elem)
    except ValueError:
        pass
    else:
        some_list.remove(elem)
        raise ValueError("stop")


# Enclosing except handlers still catch raises from inner try/finally blocks.
for elem in some_list:
    try:
        try:
            some_list.remove(elem)  # B909: 12
            raise ValueError("caught by outer")
        finally:
            cleanup()
    except ValueError:
        pass

for elem in some_list:
    try:
        some_list.remove(elem)
        break
    except ValueError:
        pass


# Post-try break/return still clears mutations from try and finally bodies.
for elem in some_list:
    try:
        some_list.remove(elem)
    except ValueError:
        pass
    break

for elem in some_list:
    try:
        some_list.remove(elem)
    finally:
        cleanup()
    break


def exit_after_try(items):
    for elem in items:
        try:
            items.remove(elem)
        except ValueError:
            pass
        return elem


def exit_after_try_finally(items):
    for elem in items:
        try:
            items.remove(elem)
        finally:
            cleanup()
        return elem


# Handler blocks stay isolated even after block restoration.
for elem in some_list:
    try:
        if elem == 1:
            pass
        some_list.remove(elem)
    except ValueError:
        pass
    break

for elem in some_list:
    try:
        some_list.remove(elem)  # B909: 8
    except ValueError:
        pass
    if cond:
        some_list.append(elem)  # B909: 8
    else:
        some_list.clear()  # B909: 8


# Post-try break also clears mutations from non-exiting except and else branches.
for elem in some_list:
    try:
        risky(elem)
    except ValueError:
        some_list.remove(elem)
    break

for elem in some_list:
    try:
        risky(elem)
    except ValueError:
        pass
    else:
        some_list.remove(elem)
    break

for elem in some_list:
    try:
        risky(elem)
    except ValueError:
        some_list.remove(elem)  # B909: 8
    else:
        some_list.append(elem)  # B909: 8
    if cond:
        break


# The loop target can replace the iterable or its receiver before the body runs.
for rows in rows:  # B020: 4
    rows.clear()

for _key, rows in rows.items():  # B020: 10
    rows.clear()

for owner in owner.rows:  # B020: 4
    owner.rows.clear()

for _key, _row in rows.items():
    rows.clear()  # B909: 4


# A break in an inner loop doesn't end the outer one.
for key, records in some_dict.items():
    for record in records:
        if record.expired:
            del some_dict[key]  # B909: 12
            break

for elem in some_list:
    while elem:
        some_list.remove(elem)  # B909: 8
        break

for elem in some_list:
    for other in elem:
        some_list.append(other)  # B909: 8
        break
    else:
        some_list.remove(elem)
        break

for elem in some_list:
    for other in elem:
        some_list.remove(other)
    break


# One-argument iter() reads the same iterable and preserves its keys.
for elem in iter(some_list):
    some_list.remove(elem)  # B909: 4
for key, value in iter(mydict.items()):
    mydict[key] = value
    mydict.pop(key)  # B909: 4

# Reverse iterators still read the original container.
for key in reversed(mydict):
    del mydict[key]  # B909: 4
for key, value in reversed(mydict.items()):
    mydict[key] = value
    mydict.pop(key)  # B909: 4
for key in reversed(mydict):
    mydict.pop(key)  # B909: 4
# Removing items from a list is safe in reverse order.
for elem in reversed(some_list):
    some_list.remove(elem)
for _i, elem in enumerate(reversed(some_list)):
    some_list.remove(elem)
for elem in reversed(some_list):
    some_list.append(elem)
    some_list.pop()
for elem in reversed(some_list.copy()):
    some_list.remove(elem)


def shadowed_reversed(items, reversed):
    for item in reversed(items):
        items.remove(item)


# Neither wrapper makes a copy, in either order.
for i, elem in enumerate(iter(some_list)):
    some_list[i] = elem
    some_list.remove(elem)  # B909: 4
for _i, (key, _value) in iter(enumerate(mydict.items())):
    mydict.pop(key)  # B909: 4

# A copy, a callable with a sentinel, or a different function.
for elem in iter(list(some_list)):
    some_list.remove(elem)
for _i, elem in enumerate(iter(list(some_list))):
    some_list.remove(elem)
for _elem in iter(source, None):
    source.clear()


def shadowed_iter(items, iter):
    for item in iter(items):
        items.remove(item)
    for _i, item in enumerate(iter(items)):
        items.remove(item)


def shadowed_module(items, builtins):
    for item in builtins.iter(items):
        items.remove(item)


# `enumerate(x)` reads `x` while the loop runs.
for _i, elem in enumerate(some_list):
    some_list.remove(elem)  # B909: 4
for i, _elem in enumerate(some_list, start=1):
    del some_list[i]  # B909: 4
for pair in enumerate(some_list):
    some_list += [pair]  # B909: 4
for i, _elem in enumerate(some_list):
    some_list[i:] = []  # B909: 4
for _i, (key, _value) in enumerate(mydict.items()):
    mydict.pop(key)  # B909: 4

# replacing an item keeps the size
for i, elem in enumerate(some_list):
    some_list[i] = elem * 2
    some_list[i] += 1
# a copy, or the loop ends after the mutation
for _i, elem in enumerate(list(some_list)):
    some_list.remove(elem)
for _i, elem in enumerate(some_list):
    some_list.remove(elem)
    break
# not the builtin
for _i, elem in other.enumerate(some_list):
    some_list.remove(elem)


# `filter(function, x)` and `map(function, x)` also read `x` while the loop runs.
for elem in filter(is_old, some_list):
    some_list.remove(elem)  # B909: 4
for elem in filter(None, some_list):
    some_list.append(elem)  # B909: 4
for elem in map(str.lower, some_list):
    some_list.append(elem)  # B909: 4
for key, _value in filter(is_old, mydict.items()):
    del mydict[key]  # B909: 4
for _i, elem in enumerate(filter(is_old, iter(some_list))):
    some_list.remove(elem)  # B909: 4
for i, _elem in filter(is_old, enumerate(some_list)):
    del some_list[i]  # B909: 4
for key in filter(is_old, reversed(mydict)):
    mydict.pop(key)  # B909: 4

# `filter()` yields the keys themselves
for key in filter(is_old, mydict):
    mydict[key] = None
    mydict[key + 1] = None  # B909: 4
# `map()` can yield indexes, and replacing an item keeps the size
for i in map(int, some_list):
    some_list[i] = 0
# a copy, a safe order, or the loop ends after the mutation
for elem in filter(is_old, list(some_list)):
    some_list.remove(elem)
for elem in list(filter(is_old, some_list)):
    some_list.remove(elem)
for elem in filter(is_old, reversed(some_list)):
    some_list.remove(elem)
for elem in map(str.lower, some_list):
    some_list.append(elem)
    break
# not the builtin
for elem in some_list.filter(is_old, some_list):
    some_list.remove(elem)
# more than one iterable isn't checked
for elem in map(max, some_list, others, strict=True):
    some_list.append(elem)


def shadowed_filter(items, filter, map):
    for item in filter(is_old, items):
        items.remove(item)
    for item in map(is_old, items):
        items.remove(item)


def exit_in_inner_loop(items):
    for elem in items:
        items.append(elem)  # B909: 8
        for other in elem:
            items.remove(other)
            return other


# The usual ways to leave two loops at once.
for elem in some_list:
    for other in elem:
        if other.bad:
            some_list.remove(elem)
            break
    else:
        continue
    break


def return_after_inner_loop(items):
    for elem in items:
        for other in elem:
            if other.bad:
                items.remove(elem)
                break
        else:
            continue
        return elem


for elem in some_list:
    for other in elem:
        if other.bad:
            some_list.remove(elem)  # B909: 12
            break
    else:
        break


# A `break` or `return` in a `with` or `match` block leaves the loop too.
for elem in some_list:
    with lock:
        some_list.remove(elem)
        break


async def break_in_async_with(items):
    for elem in items:
        async with lock:
            items.remove(elem)
            break


for elem in some_list:
    match elem:
        case 1:
            some_list.remove(elem)
            break


def return_in_match(items):
    for elem in items:
        match elem:
            case 1:
                items.remove(elem)
                return


for elem in some_list:
    match elem:
        case 1:
            some_list.remove(elem)
    break


# Without an exit the loop goes on, and a context manager may swallow the exception.
for elem in some_list:
    with lock:
        some_list.remove(elem)  # B909: 8
    match elem:
        case 1:
            some_list.append(elem)  # B909: 12
        case 2:
            break

for elem in some_list:
    with contextlib.suppress(ValueError):
        some_list.remove(elem)  # B909: 8
        raise ValueError

# Most context managers don't swallow an exception, so the `raise` leaves the loop.
for x in items:
    with lock:
        if x.bad:
            items.remove(x)
            raise ValueError


# Continuing jumps to the next iteration, so a later break/return/raise cannot undo it.
for x in items:
    match x:
        case 1:
            items.append(x)  # B909: 12
            continue
    break

for x in items:
    try:
        items.append(x)  # B909: 8
        continue
    except ValueError:
        pass
    break

for x in items:
    try:
        f()
    except ValueError:
        items.append(x)  # B909: 8
        continue
    break

for x in items:
    if cond:
        items.append(x)  # B909: 8
        continue
    break

# Unconditional exit after if/else clears surviving branch mutations.
for x in items:
    if cond:
        items.append(x)
    break

for x in items:
    if cond:
        items.append(x)
    else:
        items.remove(x)
    return

for x in items:
    if cond:
        items.append(x)
    raise ValueError

for x in items:
    if cond:
        items.append(x)
    else:
        pass
    break


def f(items):
    for x in items:
        if a:
            items.remove(x)  # B909: 12
            if b:
                continue
        break


# Assigning to a literal key that the loop variable equals replaces its value.
for key, value in schema.items():
    if key == "$ref" and isinstance(value, str):
        schema["$ref"] = remap(value)
    elif "$defs" == key:
        schema["$defs"] = {key: remap(value) for key, value in value.items()}
    elif key == -1:
        schema[-1] += 1
    else:
        schema[key] = remap(value)

for key in self.schema:
    if key is None:
        with lock:
            if ready:
                self.schema[None] = 1

# The comparison doesn't show that any other key exists.
for key, value in schema.items():
    if key == "a":
        schema["b"] = 1  # B909: 8
        schema["a"], schema["b"] = 1, 2  # B909: 8
        del schema["a"]  # B909: 8
        schema.pop("a")  # B909: 8
    else:
        schema["a"] = 1  # B909: 8
    if key == "a" or value:
        schema["a"] = 1  # B909: 8
    if key != "a":
        schema["a"] = 1  # B909: 8
    if key < "a" == value:
        schema["a"] = 1  # B909: 8
    if value == "a":
        schema["a"] = 1  # B909: 8
    schema["a"] = 1  # B909: 4

for value in schema.values():
    if value == "a":
        schema["a"] = 1  # B909: 8

# A key that is bound again may not be in the dict.
for key in schema:
    key = key.lower()
    if key == "a":
        schema["a"] = 1  # B909: 8

for key in schema:
    for key in other:  # B045: 8, "key"
        if key == "a":
            schema["a"] = 1  # B909: 12

for key in schema:
    match value:
        case [key]:
            if key == "a":
                schema["a"] = 1  # B909: 16

for key in schema:
    if any((key := name) for name in names) and key == "a":
        schema["a"] = 1  # B909: 8
