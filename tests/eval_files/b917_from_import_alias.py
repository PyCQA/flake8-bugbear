"""
Should emit:
B917 - on lines 14, 18, 24
"""

# A plain import of re.match is re.match too.
# match() imported from re under another name is re.match.
from re import match
from re import match as m
from urllib.parse import unquote


def scan(subject):
    return m(r"spam", subject)  # B917: 11


def find(subject):
    return match(r"spam", subject)  # B917: 11


def other(subject):
    from re import match as _match

    return _match(r"spam", subject)  # B917: 11


# A parameter rebinds the name away from re.match, so it is not reported.
def shadowed(subject, match):
    return match(r"spam", subject)


unquote("%20")
