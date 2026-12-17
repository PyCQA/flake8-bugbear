"""
Should emit:
B917 - on lines 11, 18, 21
"""

# match() from an aliased re import is re.match.
import re as regex

import fnmatch as fnm

if regex.match(r"spam", subject):  # B917: 3
    pass


def scan(subject):
    import re as _re

    return _re.match(r"spam", subject)  # B917: 11


regex.match(r"spam", subject)  # B917: 0
fnm.match("*.py", "x.py")
