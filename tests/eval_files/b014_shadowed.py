"""
Should emit:
B014 - on lines 27 and 32
"""

# The module's own TimeoutError, ConnectionError and IOError are not the
# builtins, so OSError doesn't make them redundant.
from mylib import IOError, TimeoutError


class ConnectionError(Exception):
    pass


try:
    pass
except (OSError, TimeoutError, ConnectionError):
    pass

try:
    pass
except (IOError, OSError):
    pass

try:
    pass
except (TimeoutError, TimeoutError):  # B014: 0, "TimeoutError, TimeoutError", "", "TimeoutError", ""
    pass

try:
    pass
except (OSError, PermissionError):  # B014: 0, "OSError, PermissionError", "", "OSError", ""
    pass

# These module names are not the standard library ones, so their exceptions
# may not be subclasses of the builtins.
import simplejson as json
from mylib import socket

try:
    pass
except (ValueError, json.JSONDecodeError):
    pass

try:
    pass
except (OSError, socket.error, socket.timeout):
    pass
