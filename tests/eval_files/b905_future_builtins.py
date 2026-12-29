try:
    from future_builtins import zip
except ImportError:
    pass

_ = zip(a, b)  # B905: 4
