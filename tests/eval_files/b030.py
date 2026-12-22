try:
    pass
except (ValueError, (RuntimeError, (KeyError, TypeError))):  # error # B030: 0
    pass

try:
    pass
except (ValueError, *(RuntimeError, *(KeyError, TypeError))):  # ok
    pass

try:
    pass
except 1:  # error # B030: 0
    pass

try:
    pass
except (1, ValueError):  # error # B030: 0
    pass

try:
    pass
except (ValueError, *(RuntimeError, TypeError)):  # ok
    pass


def what_to_catch():
    return (ValueError, TypeError)


try:
    pass
except what_to_catch():  # ok
    pass


try:
    pass
except a.b[1].c:  # ok
    pass


# Handlers that are only known at runtime may be valid exception classes
try:
    pass
except ERRORS[key]:  # ok
    pass

try:
    pass
except (ValueError, ERRORS[key]):  # ok
    pass

try:
    pass
except ValueError if cond else ():  # ok
    pass

try:
    pass
except ValueError or TypeError:  # error # B030: 0
    pass

try:
    pass
except (error := ValueError):  # ok
    pass


async def await_handler():
    try:
        pass
    except await get_errors():  # ok
        pass


try:
    pass
except ValueError | TypeError:  # error # B030: 0
    pass

try:
    pass
except (ERRORS[key], 1):  # error # B030: 0
    pass


# Tuples can be put together with `+` and `*`
try:
    pass
except ERRORS + (ValueError,):  # ok
    pass

try:
    pass
except (ValueError, ERRORS[key]) + a.b.ERRORS + what_to_catch():  # ok
    pass

try:
    pass
except (ValueError,) * catch_errors:  # ok
    pass

try:
    pass
except ERRORS + (ValueError,) * catch_errors:  # ok
    pass

try:
    pass
except ERRORS + (1,):  # error # B030: 0
    pass

try:
    pass
except ERRORS + [ValueError]:  # error # B030: 0
    pass

try:
    pass
except ValueError + TypeError:  # error # B030: 0
    pass

try:
    pass
except ERRORS - (ValueError,):  # error # B030: 0
    pass

try:
    pass
except (ERRORS + (ValueError,), TypeError):  # error # B030: 0
    pass
