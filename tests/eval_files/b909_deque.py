from collections import deque

pending = deque([1, 2, 3])
other = deque()

for item in pending:
    pending.appendleft(item)  # B909: 4
    pending.extendleft([item])  # B909: 4
    pending.popleft()  # B909: 4
    pending.rotate()  # B909: 4
    other.appendleft(item)

for _ in pending.copy():
    pending.popleft()

for _ in pending:
    pending.rotate(-1)
    break
