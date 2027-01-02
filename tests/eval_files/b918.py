# OPTIONS: select=["B918"]

from values import *

print(item)
for item in items:
    print(item)
else:
    print(item)
print(item, item)  # B918: 6, "item" # B918: 12, "item"
for item in expand(item):  # B020: 4 # B918: 19, "item"
    for item in expand(item):  # B020: 8 # B045: 8, "item"
        print(item)
    print(item)
for sink[item] in items:  # B918: 9, "item"
    print(item)  # B918: 10, "item"
for item, sink[item] in items:
    pass

for [_private, (*others,)] in rows:
    print(_private, others)
print(_private, others)  # B918: 6, "_private" # B918: 16, "others"
print([item for item in items])
print([item + i for i in items])  # B918: 7, "item"
print([item for item in expand(item)])  # B918: 31, "item"
print([item for i in items for item in expand(item)])
print({i: item for i in items})  # B918: 10, "item"
print({item for i in items})  # B918: 7, "item"
print(list(item for i in items))  # B918: 11, "item"


@decorate(item)  # B918: 10, "item"
def nested(value=item, *, other=item):  # B918: 17, "item" # B918: 32, "item"
    return item


callback = lambda value=item: item  # B918: 24, "item"


class Example(base(item), metaclass=meta(item)):  # B918: 19, "item" # B918: 41, "item"
    print(item)
    for cls_item in items:
        print(cls_item)
    print(cls_item)  # B918: 10, "cls_item"
    values = [cls_item for i in items]
    values = [i for i in cls_item]  # B918: 25, "cls_item"

    def method(self):
        return cls_item


async def process(stream):
    async for record in stream:
        print(record)
    else:
        print(record)
    return record  # B918: 11, "record"


def search(items):
    found = None
    for item in items:
        if item:
            found = item
            break
    return item, found  # B918: 11, "item"


def terminating(items):
    for returned in items:
        return returned
    print(returned)  # B918: 10, "returned"
    for raised in items:
        raise RuntimeError(raised)
    print(raised)  # B918: 10, "raised"


def branches(flag, subject):
    if flag:
        for first in items:
            print(first)
    else:
        print(first)
        for first in items:
            print(first)
        print(first)  # B918: 14, "first"
    print(first)  # B918: 10, "first"
    match subject:
        case 1:
            for second in items:
                print(second)
        case 2:
            print(second)
    print(second)  # B918: 10, "second"
    try:
        for third in items:
            print(third)
        call()
    except TypeError:
        print(third)  # B918: 14, "third"
        for fourth in items:
            print(fourth)
    except ValueError:
        print(fourth)
    else:
        print(fourth)
    finally:
        print(fourth)  # B918: 14, "fourth"
    try:
        call()
    except* TypeError:
        for fifth in items:
            print(fifth)
    except* ValueError:
        print(fifth)  # B918: 14, "fifth"
    else:
        print(fifth)


def bindings(parameter, /, regular, *args, keyword=None, **kwargs):
    for (
        assigned, augmented, annotated, walrus, comp_walrus, imported, alias,
        context, handler, capture, star, rest, function, cls, parameter,
        regular, args, keyword, kwargs, deleted, header_walrus,
    ) in rows:
        consume(
            assigned, augmented, annotated, walrus, comp_walrus, imported, alias,
            context, handler, capture, star, rest, function, cls, parameter,
            regular, args, keyword, kwargs, deleted, header_walrus,
        )
    consume(
        assigned, augmented, annotated, walrus, comp_walrus, imported, alias,
        context, handler, capture, star, rest, function, cls, parameter,
        regular, args, keyword, kwargs, deleted, header_walrus,
    )
    assigned = None
    augmented += 1
    annotated: int
    if (walrus := value):
        pass
    consume([(comp_walrus := part) for part in items])
    import imported.submodule
    from pkg import symbol as alias
    with manager() as context:
        pass
    try:
        call()
    except ValueError as handler:
        pass
    match value:
        case {"x": capture, **rest}:
            pass
        case [*star]:
            pass

    def function(arg=(header_walrus := value)):
        pass

    class cls:
        pass

    del deleted


for global_name, global_loop, module_only in rows:
    print(global_name, global_loop, module_only)
print(global_name, global_loop)
print(module_only)  # B918: 6, "module_only"


def declares_global():
    global global_name


def writes_global():
    global global_loop
    for global_loop in items:
        print(global_loop)
    print(global_loop)


def outer():
    for captured, declared_only, shadowed, independent in rows:
        print(captured, declared_only, shadowed, independent)

    def declares_nonlocal():
        nonlocal declared_only

    def middle():
        nonlocal captured
        for captured in items:
            pass
        print(captured)
        shadowed = None

        def inner():
            nonlocal captured, shadowed

    def reads_only():
        return independent

    print(captured, declared_only)
    print(shadowed, independent)  # B918: 10, "shadowed" # B918: 20, "independent"


class Private:
    for __local in items:
        pass
    print(_Private__local)  # B918: 10, "_Private__local"

    for __managed in items:
        pass
    print(__managed)
    _Private__managed = None
