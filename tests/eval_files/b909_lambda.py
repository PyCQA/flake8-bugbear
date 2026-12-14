items = [1, 2, 3]
callbacks = []

for _item in items:
    callbacks.append(lambda: items.clear())

    # An immediately invoked normal lambda executes during this iteration.
    (lambda: items.append(0))()  # B909: 13

    # Even if the body is deferred, defaults execute at definition time.
    callbacks.append(lambda value=items.pop(): value)  # B909: 34

    # Calling a generator lambda only creates the generator.
    callbacks.append((lambda: (yield items.clear()))())

    # Nested defaults and the first iterable of a comprehension belong to
    # the enclosing lambda's scope, so these enclosing lambdas are generators.
    callbacks.append((lambda: (lambda x=(yield items.clear()): x))())
    callbacks.append((lambda: [x for x in (yield items.clear())])())

    # The yield in a nested lambda's body does not make the outer lambda a generator.
    (lambda: (items.clear(), lambda: (yield 1)))()  # B909: 14
