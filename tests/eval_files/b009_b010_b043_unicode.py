# These names can be used unchanged after a dot.
getattr(row, "नाम")  # B009: 0
setattr(row, "température", 20)  # B010: 0
delattr(row, "μ")  # B043: 0

# Python normalizes identifiers, but not the strings passed to these calls.
# The micro sign in row.µ would become the Greek letter μ.
getattr(row, "µ")
setattr(row, "cafe\u0301", 1)
delattr(row, "K")

# Not every string containing non-ASCII letters is an identifier.
getattr(row, "température (°C)")
