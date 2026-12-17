# Assignment and del are statements, so neither can replace a call here.
request.addfinalizer(lambda: delattr(obj, "flag"))
register(lambda value: setattr(obj, "flag", value))
enabled and setattr(obj, "flag", True)
[delattr(item, "cache") for item in items]


def clear(obj):
    return delattr(obj, "flag")


# Ordinary attribute access still works in an expression.
register(lambda: getattr(obj, "flag"))  # B009: 17

# The direct replacements are valid for standalone calls.
if enabled:
    setattr(obj, "flag", True)  # B010: 4
    delattr(obj, "flag")  # B043: 4
