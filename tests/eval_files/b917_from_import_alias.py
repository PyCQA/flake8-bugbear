"""
Should emit:
B917 - on lines 16, 20, 26
"""

# match() imported from re under another name is re.match.
from re import match as m

# A plain import of re.match is re.match too.
from re import match

from urllib.parse import unquote


def scan(subject):
    return m(r"spam", subject)  # B917: 11


def find(subject):
    return match(r"spam", subject)  # B917: 11


def other(subject):
    from re import match as _match

    return _match(r"spam", subject)  # B917: 11


unquote("%20")
