"""
Should emit:
B016 - on the marked lines
"""

raise False  # B016: 0
raise 1  # B016: 0
raise "string"  # B016: 0
fstring = "fstring"
raise f"fstring {fstring}"  # B016: 0
raise Exception(False)
raise Exception(1)
raise Exception("string")
raise Exception(f"fstring {fstring}")
raise b"bytes"  # B016: 0
raise ...  # B016: 0
raise Exception(b"bytes")
raise Exception(...)

# A container is not an exception, even if its elements are.
raise (ValueError, "bad input")  # B016: 0
raise [ValueError()]  # B016: 0
raise {"error": message}  # B016: 0
raise {ValueError}  # B016: 0

raise ValueError((code, message))
raise ValueError({"error": message})
raise errors[0]
