def arbitrary_fun(*args, **kwargs): ...


# classic case
try:
    ...
except Exception as e: # B040: 0
    e.add_note("...")  # error

try:
    ...
except Exception as e:  # safe (other linters will catch this)
    pass

try:
    ...
except Exception as e:
    e.add_note("...")
    raise  # safe

# other exception raised
try:
    ...
except Exception as e: # B040: 0
    f = ValueError()
    e.add_note("...")  # error
    raise f

# raised as cause
try:
    ...
except Exception as e:
    f = ValueError()
    e.add_note("...")  # safe
    raise f from e

# assigned to other variable
try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    foo = e

# "used" in function call
try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    # not that printing the exception is actually using it, but we treat
    # it being used as a parameter to any function as "using" it
    print(e)

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    list(e)

# kwarg
try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    arbitrary_fun(kwarg=e)

# stararg
try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    arbitrary_fun(*(e,))

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    arbitrary_fun(**{"e": e})


# multiple ExceptHandlers
try:
    ...
except ValueError as e: # B040: 0
    e.add_note("")  # error
except TypeError as e:
    raise e

# exception variable used before `add_note`
mylist = []
try:
    ...
except Exception as e: # safe
    mylist.append(e)
    e.add_note("")


# AnnAssign
try:
    ...
except Exception as e:  # safe
    e.add_note("")
    ann_assign_target: Exception = e

# AugAssign
errors = []
try:
    ...
except Exception as e:  # safe
    e.add_note("")
    errors += [e]


# returned or yielded
def return_exception():
    try:
        ...
    except Exception as e:  # safe
        e.add_note("")
        return e


def return_exception_in_tuple():
    try:
        ...
    except Exception as e:  # safe
        e.add_note("")
        return None, e


def yield_exception():
    try:
        ...
    except Exception as e:  # safe
        e.add_note("")
        yield e


def yield_from_exception():
    try:
        ...
    except Exception as e:  # safe
        e.add_note("")
        yield from (e,)


# returning something else doesn't use it
def return_nothing():
    try:
        ...
    except Exception as e:  # error # B040: 4
        e.add_note("")
        return


def return_other():
    try:
        ...
    except Exception as e:  # error # B040: 4
        e.add_note("")
        return ValueError()

# special case: e is only used in the `add_note` call itself
try:
    ...
except Exception as e:  # error # B040: 0
    e.add_note(str(e))
    e.add_note(str(e))

# check nesting
try:
    ...
except Exception as e:  # error # B040: 0
    e.add_note("")
    try:
        ...
    except ValueError as e:
        raise

# A bare raise in a nested handler re-raises the inner exception.
try:
    load()
except ValueError as exc:  # B040: 0
    exc.add_note("loading failed")
    try:
        recover()
    except:  # B001: 4
        raise

# Explicit references to the outer exception still count.
try:
    load()
except ValueError as exc:
    exc.add_note("loading failed")
    try:
        recover()
    except:  # B001: 4
        raise RuntimeError("recovery failed") from exc

# The same goes for a nested handler with another name, or without one.
try:
    load()
except ValueError as exc:
    exc.add_note("loading failed")
    try:
        recover()
    except OSError:
        raise exc

try:
    load()
except ValueError as exc:
    exc.add_note("loading failed")
    try:
        recover()
    except OSError as other:
        raise other from exc

try:
    load()
except ValueError as exc:
    exc.add_note("loading failed")
    try:
        recover()
    except OSError as other:
        try:
            recover()
        except KeyError:
            print(exc)
        raise other

try:
    load()
except ValueError as exc:
    try:
        recover()
    except OSError as other:
        exc.add_note(f"recovery failed: {other}")
    raise

# A bare raise there still refers to the exception of the nested handler.
try:
    load()
except ValueError as exc:  # B040: 0
    exc.add_note("loading failed")
    try:
        recover()
    except OSError:
        raise

try:
    load()
except ValueError as exc:  # B040: 0
    exc.add_note("loading failed")
    try:
        recover()
    except OSError as other:
        raise

# The name refers to the exception of the nested handler.
try:
    load()
except ValueError as exc:  # B040: 0
    exc.add_note("loading failed")
    try:
        recover()
    except OSError as exc:
        raise RuntimeError("recovery failed") from exc

# The note is added in the nested handler, but the exception is not used.
try:
    load()
except ValueError as exc:  # B040: 0
    try:
        recover()
    except OSError as other:
        exc.add_note(f"recovery failed: {other} after {str(exc)}")

# Each exception is used by the note that is added to the other one.
try:
    load()
except ValueError as exc:
    exc.add_note("loading failed")
    try:
        recover()
    except OSError as other:
        other.add_note("recovery failed")
        exc.add_note(str(other))
        other.add_note(str(exc))

# questionable if this should error
try:
    ...
except Exception as e: # B040: 0
    e.add_note("")
    e = ValueError()

# *** unhandled cases ***


# This should ideally error
def exc_add_note_not_in_except():
    exc = ValueError()
    exc.add_note("")


# but not this
def exc_add_note_not_in_except_safe(exc: ValueError):
    exc.add_note("")


# we currently only check the target of the except handler, even though this clearly
# is hitting the same general pattern. But handling this case without a lot of false
# alarms is very tricky without more infrastructure.
try:
    ...
except Exception as e:
    e2 = ValueError()  # should error
    e2.add_note(str(e))


def foo_add_note_in_excepthandler():
    e2 = ValueError()
    try:
        ...
    except Exception as e:
        e2.add_note(str(e))  # safe
    raise e2


# We don't currently handle lambdas or function definitions inside the exception
# handler. This isn't conceptually difficult, but not really worth it with current
# infrastructure
try:
    ...
except Exception as e:  # should error
    e.add_note("")
    f = lambda e: e

try:
    ...
except Exception as e:  # should error
    e.add_note("")

    def habla(e):
        raise e


# We also don't track other variables
try:
    ...
except Exception as e:
    e3 = e
    e3.add_note("")  # should error


# the exception being handled is reported without being passed in
import logging
import sys
import traceback
from traceback import print_exc

logger = logging.getLogger(__name__)

try:
    load()
except ValueError as exc:  # B040: 0
    exc.add_note("loading failed")
    try:
        recover()
    except:  # B001: 4
        logger.exception("recovery failed")

try:
    load()
except ValueError as exc:
    exc.add_note("loading failed")
    try:
        recover()
    except:  # B001: 4
        logger.exception("recovery failed")
    raise

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    logger.exception("failed")

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    logging.exception("failed")

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    logger.error("failed", exc_info=True)

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    traceback.print_exc()

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    print_exc()

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    msg = traceback.format_exc()

import traceback as tb

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    tb.print_exc()


def shadowed_traceback_alias(tb):
    try:
        ...
    except Exception as e:  # B040: 4
        e.add_note("...")
        tb.print_exc()


try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    sys.excepthook(*sys.exc_info())

# exc_info=False doesn't log the exception
try:
    ...
except Exception as e:  # B040: 0
    e.add_note("...")
    logger.error("failed", exc_info=False)

# exc_info=False on logger.exception() turns the traceback off
try:
    ...
except Exception as e:  # B040: 0
    e.add_note("...")
    logger.exception("failed", exc_info=False)

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    logger.exception(msg="failed")

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    logger.exception(**kwargs)

try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    sys.exception()

# Future.exception() / Task.exception() return a different exception
try:
    ...
except Exception as e:  # B040: 0
    e.add_note("...")
    fut.exception()

try:
    ...
except Exception as e:  # B040: 0
    e.add_note("...")
    task.exception()

# an assignment expression keeps the exception like `error = e` does
try:
    ...
except Exception as e:
    e.add_note("...")  # safe
    if (error := e) and verbose:
        print("failed")

try:
    ...
except Exception as e:  # B040: 0
    e.add_note("...")
    if (error := other):
        print("failed")

# the note itself isn't a use, even if it is given a name
try:
    ...
except Exception as e:  # B040: 0
    e.add_note(note := str(e))
