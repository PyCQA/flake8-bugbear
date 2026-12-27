"""
Should emit:
B904 - on lines 10, 11 and 16
"""

try:
    raise ValueError
except ValueError:
    if "abc":
        raise TypeError # B904: 8, ""
    raise UserWarning # B904: 4, ""
except AssertionError:
    raise  # Bare `raise` should not be an error
except Exception as err:
    assert err
    raise Exception("No cause here...") # B904: 4, ""
except BaseException as base_err:
    # Might use this instead of bare raise with the `.with_traceback()` method
    raise base_err
finally:
    raise Exception("Nothing to chain from, so no warning here")

try:
    raise ValueError
except TypeError as err:
    # `with_traceback()` returns the same exception, so there is nothing to chain
    raise err.with_traceback(None)
except KeyError as err:
    try:
        cleanup()
    except OSError:
        raise err.with_traceback(err.__traceback__.tb_next)
except ValueError as err:
    if "abc":
        raise ValueError("new").with_traceback(err.__traceback__) # B904: 8, ""
    elif "def":
        new = ValueError("new")
        raise new.with_traceback(err.__traceback__) # B904: 8, ""
    raise err.copy() # B904: 4, ""

try:
    raise ValueError
except ValueError:
    # should not emit, since we are not raising something
    def proxy():
        raise NameError


try:
    from preferred_library import Thing
except ImportError:
    try:
        from fallback_library import Thing
    except ImportError:

        class Thing:
            def __getattr__(self, name):
                # same as the case above, should not emit.
                raise AttributeError


try:
    from preferred_library import Thing
except ImportError:
    try:
        from fallback_library import Thing
    except ImportError:

        def context_switch():
            try:
                raise ValueError
            except ValueError:
                raise Exception # B904: 16, ""


try:
    raise ValueError
except ValueError as E:
    raise E
except TypeError as myError:
    raise myError
except KeyError as _:
    raise _
except RuntimeError as E:
    try:
        cleanup()
    except OSError as err:
        assert err
        raise E
except ArithmeticError as err:
    assert err
    if "abc":
        raise TypeError  # B904: 8, ""
    MyError = TypeError("new")
    raise MyError  # B904: 4, ""


try:
    raise ValueError
except ValueError as E:
    raise E
except KeyError:
    raise E  # B904: 4, ""


try:
    raise ValueError
except ValueError as E:
    def nested_context():
        try:
            raise TypeError
        except TypeError:
            raise E  # B904: 12, ""
