"""
Should emit:
B025 - on lines 15, 22, 31, 90
"""

import pickle

try:
    a = 1
except ValueError:
    a = 2
finally:
    a = 3

try: # B025: 0, "ValueError", ""
    a = 1
except ValueError:
    a = 2
except ValueError:
    a = 2

try: # B025: 0, "pickle.PickleError", ""
    a = 1
except pickle.PickleError:
    a = 2
except ValueError:
    a = 2
except pickle.PickleError:
    a = 2

try: # B025: 0, "TypeError", "" # B025: 0, "ValueError", ""
    a = 1
except (ValueError, TypeError):
    a = 2
except ValueError:
    a = 2
except (OSError, TypeError):
    a = 2


EXCS = (ValueError, TypeError)
EXCS_A = (ValueError,)
EXCS_B = (TypeError,)
mods = (pickle,)


def get_exc(idx):
    return ValueError if idx == 1 else TypeError


def get_mod(_idx):
    return pickle


try:
    a = 1
except (EXCS[0],):
    a = 2
except (EXCS[1],):
    a = 2

try:
    a = 1
except (*EXCS_A,):
    a = 2
except (*EXCS_B,):
    a = 2

try:
    a = 1
except (get_exc(1),):
    a = 2
except (get_exc(2),):
    a = 2

try:
    a = 1
except mods[0].PickleError:
    a = 2
except mods[1].PickleError:
    a = 2

try:
    a = 1
except get_mod(1).PickleError:
    a = 2
except get_mod(2).PickleError:
    a = 2

try:  # B025: 0, "ValueError", ""
    a = 1
except (*(ValueError, TypeError),):
    a = 2
except ValueError:
    a = 2
