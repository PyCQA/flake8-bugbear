# OPTIONS: select=["B918"]

# Dict unpacking has only one expression in a dict comprehension.
local_unpack = {**entry for entry in entries}

for entry in entries:
    print(entry)

shadowed_unpack = {**entry for entry in entries}
outer_unpack = {**entry for _ in entries}  # B918: 18, "entry"
