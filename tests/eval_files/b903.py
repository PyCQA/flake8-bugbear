class NoWarningsMoreMethods:
    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar

    def other_function(self): ...


class NoWarningsClassAttributes:
    spam = "ham"

    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar


class NoWarningsComplicatedAssignment:
    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar
        self.spam = " - ".join([foo, bar])


class NoWarningsMoreStatements:
    def __init__(self, foo, bar):
        foo = " - ".join([foo, bar])
        self.foo = foo
        self.bar = bar


class Warnings: # B903: 0
    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar


class WarningsWithDocstring: # B903: 0
    """A docstring should not be an impediment to a warning"""

    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar


class WarningsExplicitObjectBase(object): # B903: 0
    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar


class WarningsAnnotatedAssignments: # B903: 0
    def __init__(self, foo: str, bar: int):
        self.foo: str = foo
        self.bar = bar


class NoWarningsAnnotationWithoutValue:
    def __init__(self, foo):
        self.foo: str


class NoWarningsAnnotatedComplicatedAssignment:
    def __init__(self, foo):
        self.foo: int = int(foo)


class NoWarningsExceptionSubclass(ValueError):
    """A namedtuple can't replace a subclass of another class"""

    def __init__(self, foo): # B042: 4
        self.foo = foo


class NoWarningsDictSubclass(dict):
    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar


class NoWarningsAttributeBase(module.Base):
    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar


class NoWarningsMetaclass(metaclass=Singleton):
    """A namedtuple can't have a metaclass"""

    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar


class NoWarningsObjectBaseAndMetaclass(object, metaclass=module.Meta):
    def __init__(self, foo, bar):
        self.foo = foo
        self.bar = bar


class UpdatesOther:
    def __init__(self, target, value):
        self.target = target
        target.value = value


class UpdatesNestedAttribute:
    def __init__(self, value):
        self.child.value = value


class PositionalOnlyReceiver: # B903: 0
    def __init__(self, /, value):
        self.value = value


class UpdatesClassAttribute:
    @classmethod
    def __init__(cls, value):
        cls.value = value


class UpdatesStaticArgument:
    @staticmethod
    def __init__(target, value):
        target.value = value


class NoWarningsVariablePositionalArguments:
    def __init__(self, *values):
        self.values = values


class NoWarningsVariableArguments:
    def __init__(self, name, *args, **kwargs):
        self.name = name
        self.args = args
        self.kwargs = kwargs


class NoWarningsKeywordOnlyArguments:
    def __init__(self, *, foo, bar=None):
        self.foo = foo
        self.bar = bar


class NoWarningsMixedKeywordOnlyArguments:
    def __init__(self, foo, *, bar):
        self.foo = foo
        self.bar = bar
