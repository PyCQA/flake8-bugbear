"""
Should emit:
B047 - on lines 28 and 39
"""

# The module's own TimeoutError and ConnectionError are not the builtins, so an
# earlier `except OSError:` doesn't catch them.
from mylib import ConnectionError


class TimeoutError(Exception):
    pass


class Handler:
    def PermissionError(self):  # a method doesn't change the module's name
        pass


try:
    pass
except OSError:
    pass
except TimeoutError:
    pass
except ConnectionError:
    pass
except PermissionError:  # B047: 0, "PermissionError", "OSError", ""
    pass

try:
    pass
except TimeoutError:
    pass
except ConnectionError:
    pass
except OSError:
    pass
except FileNotFoundError:  # B047: 0, "FileNotFoundError", "OSError", ""
    pass
