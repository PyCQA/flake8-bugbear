# OPTIONS: select=["B918"]


def generic[T](items):
    for T, alias in items:
        print(T, alias)
    print(T, alias)
    type alias = int


for Base in bases:
    print(Base)
print(Base)  # B918: 6, "Base"


class Generic[Base](Base):
    pass


__base = dict


class Outer:
    for __base in [list]:
        pass

    class Ordinary(__base):  # B918: 19, "__base"
        pass

    class Inner[T](__base):
        pass

    class Explicit[T](_Outer__base):  # B918: 22, "_Outer__base"
        pass

    for __T, _Shadowed__T in [(int, str)]:
        pass

    class Shadowed[__T](tuple[__T, _Shadowed__T]):
        pass
