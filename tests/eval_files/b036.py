
try:
    pass
except BaseException:  # bad # B036: 0
    print("aaa")
    pass


try:
    pass
except BaseException as ex:  # bad # B036: 0
    print(ex)
    pass


try:
    pass
except ValueError:
    raise
except BaseException:  # bad # B036: 0
    pass


try:
    pass
except BaseException:  # ok - reraised
    print("aaa")
    raise


try:
    pass
except BaseException as ex:  # bad - raised something else # B036: 0
    print("aaa")
    raise KeyError from ex

try:
    pass
except BaseException as e:
    raise e  # ok - raising same thing

try:
    pass
except BaseException:
    if 0:
        raise  # ok - raised somewhere within branch

try:
    pass
except BaseException: # B036: 0
    try:  # nested try
        pass
    except ValueError:
        raise  # bad - raising within a nested try/except, but not within the main one

try:
    pass
except BaseException: # B036: 0
    raise a.b from None  # bad (regression test for #449)

# ok - SystemExit and KeyboardInterrupt are re-raised first, as asyncio does to
# catch everything else, including CancelledError
try:
    pass
except (SystemExit, KeyboardInterrupt):
    raise
except BaseException:
    pass

try:
    pass
except SystemExit as exc:
    raise exc
except KeyboardInterrupt:
    print("interrupted")
    raise
except BaseException as ex:
    print(ex)

try:
    pass
except (SystemExit, KeyboardInterrupt):
    raise
except ValueError:
    pass
except BaseException:
    pass

try:
    pass
except SystemExit:
    raise
except BaseException:  # bad - KeyboardInterrupt isn't re-raised # B036: 0
    pass

try:
    pass
except (SystemExit, KeyboardInterrupt):
    print("swallowed")
except BaseException:  # bad - the exit exceptions are swallowed # B036: 0
    pass

try:
    pass
except (SystemExit, KeyboardInterrupt):
    try:
        pass
    except ValueError:
        raise  # doesn't re-raise the exit exceptions
except BaseException:  # bad # B036: 0
    pass

try:
    pass
except BaseException as e:
    raise e.with_traceback(None)  # ok - with_traceback() returns the same exception

try:
    pass
except BaseException as e:  # bad - raises a new exception # B036: 0
    raise ValueError().with_traceback(e.__traceback__) from e
