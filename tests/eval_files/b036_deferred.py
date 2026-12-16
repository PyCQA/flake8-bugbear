# Defining a function does not execute the raise in its body.
try:
    pass
except BaseException:  # B036: 0
    def reraise():
        raise


try:
    pass
except BaseException as exc:  # B036: 0
    async def reraise_async():
        raise exc


# A class body executes, but its methods do not.
try:
    pass
except BaseException:  # B036: 0
    class Handler:
        def reraise(self):
            raise


# The earlier exit-exception handlers must actually re-raise, too.
try:
    pass
except (SystemExit, KeyboardInterrupt):
    def deferred_exit():
        raise
except BaseException:  # B036: 0
    pass


# A re-raise in the handler itself still counts.
try:
    pass
except BaseException:
    def unrelated():
        pass

    raise


# A re-raise in an executed class body still counts.
try:
    pass
except BaseException:
    class Reraiser:
        raise
