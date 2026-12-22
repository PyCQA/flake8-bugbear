def a():
    try:
        pass
    finally:
        return  # warning  # B012: 8, ""


def b():
    try:
        pass
    finally:
        if 1 + 0 == 2 - 1:
            return  # warning  # B012: 12, ""


def c():
    try:
        pass
    finally:
        try:
            return  # warning  # B012: 12, ""
        except Exception:
            pass


def d():
    try:
        try:
            pass
        finally:
            return  # warning  # B012: 12, ""
    finally:
        pass


def e():
    if 1 == 2 - 1:
        try:

            def f():
                try:
                    pass
                finally:
                    return  # warning  # B012: 20, ""

        finally:
            pass


def g():
    try:
        pass
    finally:

        def h():
            return  # no warning

        e()


def i():
    while True:
        try:
            pass
        finally:
            break  # warning  # B012: 12, ""

            def j():
                while True:
                    break  # no warning


def h():
    while True:
        try:
            pass
        finally:
            continue  # warning  # B012: 12, ""

            def j():
                while True:
                    continue  # no warning


def k():
    try:
        pass
    finally:
        while True:
            break  # no warning
        while True:
            continue  # no warning
        while True:
            return  # warning  # B012: 12, ""


async def k_async(xs):
    try:
        pass
    finally:
        async for _ in xs:
            break  # no warning
        async for _ in xs:
            continue  # no warning
        async for _ in xs:
            return  # warning  # B012: 12, ""


while True:
    try:
        pass
    finally:
        continue  # warning  # B012: 8, ""

while True:
    try:
        pass
    finally:
        break  # warning  # B012: 8, ""


def loop_else_break():
    for _ in range(1):
        try:
            raise ValueError
        finally:
            for _ in ():
                pass
            else:
                break  # warning  # B012: 16, ""


def loop_else_continue():
    for _ in range(1):
        try:
            raise ValueError
        finally:
            while False:
                pass
            else:
                continue  # warning  # B012: 16, ""


async def async_loop_else_break(items):
    for _ in range(1):
        try:
            raise ValueError
        finally:
            async for _ in items:
                pass
            else:
                break  # warning  # B012: 16, ""


def loop_else_break_inside_finally():
    try:
        pass
    finally:
        for _ in range(1):
            for _ in ():
                pass
            else:
                break  # no warning


def nested_cleanup():
    try:
        work()
    finally:
        try:
            if done:
                return  # B012: 16, ""
        finally:
            return  # B012: 12, ""


def nested_loop_cleanup():
    for item in items:
        try:
            process(item)
        finally:
            try:
                cleanup()
            finally:
                if done:
                    break  # B012: 20, ""
                continue  # B012: 16, ""
