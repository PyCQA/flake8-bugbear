items = [1, 2, 3]
callbacks = []

for _item in items:
    callbacks.append(lambda: items.clear())

    # An immediately invoked normal lambda executes during this iteration.
    (lambda: items.append(0))()  # B909: 13

    # Even if the body is deferred, defaults execute at definition time.
    callbacks.append(lambda value=items.pop(): value)  # B008: 34 # B909: 34
