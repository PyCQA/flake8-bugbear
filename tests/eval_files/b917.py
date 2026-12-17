"""
Should emit:
B917 - on line 8
"""

import re

if re.match(r"spam", subject):  # B917: 3
    pass

# re.search looks anywhere in the string, so it is not reported.
re.search(r"spam", subject)
re.fullmatch(r"spam", subject)

# A compiled pattern's match() is not re.match, so it is not reported.
pattern = re.compile(r"spam")
pattern.match(subject)


class Table:
    def match(self, move):
        return move


Table().match(1)
