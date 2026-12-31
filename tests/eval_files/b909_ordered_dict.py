from collections import OrderedDict

pending = OrderedDict.fromkeys("abc")
processed = OrderedDict.fromkeys("abc")

for key in pending:
    pending.move_to_end(key)  # B909: 4
    processed.move_to_end(key)

for key, _value in pending.items():
    pending.move_to_end(key, last=False)  # B909: 4

for key in list(pending):
    pending.move_to_end(key)

for key in pending:
    pending.move_to_end(key)
    break
