import re
import re as regex
from re import compile as pattern

# A compiled regex can be a BeautifulSoup filter, but not a substring.
if soup.find(re.compile("^h[1-6]$")):
    pass

if not soup.find(regex.compile("^a")):
    pass

if soup.find(pattern("title")):
    pass

if haystack.find(normalize(needle)):  # B048: 3
    pass

if haystack.rfind(other.compile(needle)):  # B048: 3
    pass


def search(pattern):
    if haystack.find(pattern(needle)):  # B048: 7
        pass


def search_with_compiler(regex):
    if haystack.find(regex.compile(needle)):  # B048: 7
        pass
