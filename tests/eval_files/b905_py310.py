_ = zip("a", "b") # B905: 4
_ = zip("a", "b", *zip("c", "d")) # B905: 4 # B905: 19
_ = zip(zip("a", "b"), "c", strict=False) # B905: 8
_ = zip(zip("a", "b", strict=True), "c") # B905: 4

# fewer than two iterables have no lengths to compare
_ = zip()
_ = zip(range(3))
_ = zip(zip("a"))
_ = zip("a", "b", *zip("c")) # B905: 4

# an unpacked argument can stand for any number of iterables
_ = zip(*rows) # B905: 4
_ = zip("a", *rows) # B905: 4
_ = zip(*rows, strict=True)

_ = zip(range(3), strict=True)
_ = zip("a", "b", strict=False)
_ = zip("a", "b", "c", strict=True)

# infinite iterators from itertools module should not raise errors
import itertools

_ = zip([1, 2, 3], itertools.cycle("ABCDEF"))
_ = zip([1, 2, 3], itertools.count())
_ = zip([1, 2, 3], itertools.repeat(1))
_ = zip([1, 2, 3], itertools.repeat(object=1))
_ = zip([1, 2, 3], itertools.repeat(1, None))
_ = zip([1, 2, 3], itertools.repeat(1, times=None))

_ = zip([1, 2, 3], itertools.repeat(1, 1)) # B905: 4
_ = zip([1, 2, 3], itertools.repeat(1, times=4)) # B905: 4
_ = zip([1, 2, 3], itertools.repeat(object=1, times=4)) # B905: 4
_ = zip([1, 2, 3], itertools.repeat(*args)) # B905: 4

_ = zip("a", "b", **{"strict": False})
_ = zip("a", "b", **{})  # B905: 4
_ = zip("a", "b", **options)  # B905: 4
