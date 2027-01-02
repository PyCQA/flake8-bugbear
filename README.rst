==============
flake8-bugbear
==============

.. image:: https://github.com/PyCQA/flake8-bugbear/actions/workflows/ci.yml/badge.svg
   :target: https://github.com/PyCQA/flake8-bugbear/actions/workflows/ci.yml

.. image:: https://img.shields.io/badge/code%20style-black-000000.svg
    :target: https://github.com/psf/black

.. image:: https://results.pre-commit.ci/badge/github/PyCQA/flake8-bugbear/main.svg
   :target: https://results.pre-commit.ci/latest/github/PyCQA/flake8-bugbear/main
   :alt: pre-commit.ci status

A plugin for ``flake8`` finding likely bugs and design problems in your
program.  Contains warnings that don't belong in ``pyflakes`` and
``pycodestyle``::

    bug·bear  (bŭg′bâr′)
    n.
    1. A cause of fear, anxiety, or irritation: *Overcrowding is often
       a bugbear for train commuters.*
    2. A difficult or persistent problem: *"One of the major bugbears of
       traditional AI is the difficulty of programming computers to
       recognize that different but similar objects are instances of the
       same type of thing" (Jack Copeland).*
    3. A fearsome imaginary creature, especially one evoked to frighten
       children.

It is felt that these lints don't belong in the main Python tools as they
are very opinionated and do not have a PEP or standard behind them. Due to
``flake8`` being designed to be extensible, the original creators of these lints
believed that a plugin was the best route. This has resulted in better development
velocity for contributors and adaptive deployment for ``flake8`` users.

Scope
-----

``flake8-bugbear`` checks for likely bugs and design problems in Python code and the
Python standard library.  Checks that are specific to third-party libraries (for
example, library-specific API misuse) are out of scope for this plugin, even when the
library is popular.  Such checks are a better fit for a dedicated flake8 plugin for
that library, or for a security-focused tool such as `Bandit
<https://github.com/PyCQA/bandit>`_ when the issue is security-related.

Existing pytest support is an exception; we don't plan to add other libraries.

If you are unsure whether a proposed check fits ``flake8-bugbear``, please open an
issue describing the bug pattern before starting a PR.

Installation
------------

Install from ``pip`` with:

.. code-block:: sh

     pip install flake8-bugbear

It will then automatically be run as part of ``flake8``; you can check it has
been picked up with:

.. code-block:: sh

    $ flake8 --version
    3.5.0 (assertive: 1.0.1, flake8-bugbear: 18.2.0, flake8-comprehensions: 1.4.1, mccabe: 0.6.1, pycodestyle: 2.3.1, pyflakes: 1.6.0) CPython 3.7.0 on Darwin

Development
-----------

If you'd like to do a PR we have development instructions `here <https://github.com/PyCQA/flake8-bugbear/blob/master/DEVELOPMENT.md>`_.

When adding a code example to a warning below, label the snippets with
``# Avoid:`` and ``# Prefer:`` comments, and link to the warning's test file
under ``tests/eval_files/`` for more examples.

List of warnings
----------------

.. _B001:

**B001**: Do not use bare ``except:``, it also catches unexpected events
like memory errors, interrupts, system exit, and so on.  Prefer ``except
Exception:``.  If you're sure what you're doing, be explicit and write
``except BaseException:``.  Disable ``E722`` to avoid duplicate warnings.

.. _B002:

**B002**: Python does not support the unary prefix increment. Writing
``++n`` is equivalent to ``+(+(n))``, which equals ``n``. You meant ``n
+= 1``.

.. _B003:

**B003**: Assigning to ``os.environ`` doesn't clear the
environment.  Subprocesses are going to see outdated
variables, in disagreement with the current process.  Use
``os.environ.clear()`` or the ``env=``  argument to Popen.

.. _B004:

**B004**: Using ``hasattr(x, '__call__')`` to test if ``x`` is callable
is unreliable.  If ``x`` implements custom ``__getattr__`` or its
``__call__`` is itself not callable, you might get misleading
results.  Use ``callable(x)`` for consistent results.

.. code-block:: python

    # Avoid: a __call__ attribute alone does not tell you whether x is callable.
    if hasattr(x, "__call__"):
        x()

    # Prefer: check whether Python treats x as callable.
    if callable(x):
        x()

``getattr(x, '__call__', None)`` is reported in the same way when only its truth
is used, as in a condition or in ``bool(...)``, and when it is compared with
``None``. It isn't when the method itself is used, as in
``func = getattr(x, '__call__', x)``.

More examples: `B004 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b004.py>`_.

.. _B005:

**B005**: Using ``.strip()`` with a multi-character string that repeats
characters is misleading the reader. It looks like stripping a substring,
but the argument is treated as a set of characters. Move your
character set to a constant if this is deliberate. Use
``.replace()``, ``.removeprefix()``, ``.removesuffix()`` or regular
expressions to remove string fragments.

.. _B006:

**B006**: Do not use mutable data structures for argument defaults.  They
are created during function definition time. All calls to the function
reuse this one instance of that data structure, persisting changes
between them.  The same is true for the default of a ``typing.NamedTuple``
field: all instances created without a value for the field share it.

.. code-block:: python

    # Avoid: calls share the same list.
    def add_item(item, items=[]):
        items.append(item)
        return items

    # Prefer: create a list for each call that omits items.
    def add_item(item, items=None):
        if items is None:
            items = []
        items.append(item)
        return items

More examples: `B006 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b006_b008.py>`_.

.. _B007:

**B007**: Loop control variable not used within the loop body.  If this is
intended, start the name with an underscore.  Loops that call ``locals()``,
``vars()``, or ``eval()`` or ``exec()`` without namespaces are not reported,
since these can read any local variable.  A variable that is assigned a default
before the loop and read after it is not reported either, as in ``index = -1``
before ``for index, item in enumerate(items):`` and ``return index`` after it.

.. code-block:: python

    # Avoid: the loop never reads attempt.
    for attempt in range(3):
        send_ping()

    # Prefer: mark the unused loop variable explicitly.
    for _ in range(3):
        send_ping()

More examples: `B007 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b007.py>`_.

.. _B008:

**B008**: Do not perform function calls in argument defaults.  The call is
performed only once at function definition time. All calls to your
function will reuse the result of that definition-time function call.  If
this is intended, assign the function call to a module-level variable and
use that variable as a default value.

.. code-block:: python

    from datetime import datetime

    # Avoid: the default timestamp is fixed when the function is defined.
    def log(message, timestamp=datetime.now()):
        print(timestamp, message)

    # Prefer: get the current time for each call that omits timestamp.
    def log(message, timestamp=None):
        if timestamp is None:
            timestamp = datetime.now()
        print(timestamp, message)

More examples: `B008 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b006_b008.py>`_.

.. _B009:

**B009**: Do not call ``getattr(x, 'attr')``, instead use normal
property access: ``x.attr``. Missing a default to ``getattr`` will cause
an ``AttributeError`` to be raised for non-existent properties. There is
no additional safety in using ``getattr`` if you know the attribute name
ahead of time.

.. _B010:

**B010**: Do not call ``setattr(x, 'attr', val)``, instead use normal
property access: ``x.attr = val``. There is no additional safety in
using ``setattr`` if you know the attribute name ahead of time.
``setattr(x, '__debug__', val)`` is not reported, because
``x.__debug__ = val`` is a syntax error.

.. _B011:

**B011**: Do not call ``assert False`` since ``python -O`` removes these calls.
Instead callers should ``raise AssertionError()``.

.. _B012:

**B012**: Use of ``break``, ``continue`` or ``return`` inside ``finally`` blocks will
silence exceptions or override return values from the ``try`` or ``except`` blocks.
To silence an exception, do it explicitly in the ``except`` block. To properly use
a ``break``, ``continue`` or ``return`` refactor your code so these statements are not
in the ``finally`` block.

.. The Avoid example intentionally triggers SyntaxWarning on Python 3.14+.

.. rstcheck: ignore-next-code-block
.. code-block:: python

    # Avoid: return in finally overrides the result and suppresses errors.
    def parse_count(text):
        try:
            return int(text)
        finally:
            return 0

.. code-block:: python

    # Prefer: handle the intended error explicitly.
    def parse_count(text):
        try:
            return int(text)
        except ValueError:
            return 0

More examples: `B012 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b012.py>`_.

.. _B013:

**B013**: A length-one tuple literal is redundant.  Write ``except SomeError:``
instead of ``except (SomeError,):``.

.. _B014:

**B014**: Redundant exception types in ``except (Exception, TypeError):``.
Write ``except Exception:``, which catches exactly the same exceptions.
Standard library exceptions that are an alias or a subclass of a builtin one
are checked too, as in ``except (ValueError, json.JSONDecodeError):`` or
``except (OSError, socket.timeout):``.

.. code-block:: python

    from pathlib import Path

    # Avoid: FileNotFoundError is already a subclass of OSError.
    try:
        text = Path("config.txt").read_text()
    except (OSError, FileNotFoundError):
        text = ""

    # Prefer: catch OSError once, including its subclasses.
    try:
        text = Path("config.txt").read_text()
    except OSError:
        text = ""

More examples: `B014 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b014.py>`_.

.. _B015:

**B015**: Pointless comparison. This comparison does nothing but
waste CPU instructions. Either prepend ``assert`` or remove it.
A ``<``, ``<=``, ``>``, ``>=``, ``in`` or ``not in`` comparison directly in
the body of a ``try`` with an ``except``, or of ``with contextlib.suppress(...)``,
is left alone, since it may be run only to see it raise.

.. code-block:: python

    # Avoid: the comparison result is discarded.
    sum([1, 2]) == 3

    # Prefer: fail the test if the result differs.
    assert sum([1, 2]) == 3

More examples: `B015 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b015.py>`_.

.. _B016:

**B016**: Cannot raise a literal, or a string literal formatted with ``%``,
``.format()`` or ``.format_map()``, or extended with ``+``.
Did you intend to return it or raise an Exception?

.. _B017:

**B017**: ``assertRaises(Exception)`` and ``pytest.raises(Exception)`` should
be considered evil. They can lead to your test passing even if the
code being tested is never executed due to a typo. Assert for a more
specific exception (builtin or custom), or use ``assertRaisesRegex``
(if using ``assertRaises``), or add a ``match`` or ``check`` filter (if
using ``pytest.raises``), or use the context manager form with a target
(e.g. ``with self.assertRaises(Exception) as ex:``). A tuple containing
``Exception`` or ``BaseException`` is just as broad. So is the call form,
``self.assertRaises(Exception, func, arg)`` or
``pytest.raises(Exception, func, arg)``, which is reported when its result
is not used. A ``match`` or ``check`` filter needs the context manager form,
since the call form passes keyword arguments on to ``func``.

.. code-block:: python

    import pytest

    # Avoid: an unrelated exception can make the test pass.
    with pytest.raises(Exception):
        int("not a number")

    # Prefer: check for the expected exception type.
    with pytest.raises(ValueError):
        int("not a number")

More examples: `B017 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b017.py>`_.

.. _B018:

**B018**: Found useless expression. Either assign it to a variable or remove it.
The check also considers function calls without side-effects such as ``isinstance``,
unary, arithmetic and boolean operations such as ``-x``, ``a * b`` or ``a and b``,
generator expressions (which are lazy, so their body never runs) and lambdas (which
nothing can call), as long as what they evaluate right away doesn't call a function, like
``(x for x in f())`` or ``lambda x=f(): x``. Calls to ``map``, ``filter``,
``reversed``, ``zip`` and ``enumerate`` are reported too: they are lazy, so in
``map(print, items)`` on its own line ``print`` is never called. A builtin that goes
through its argument does run a generator expression given to it. A call such as
``any(f(x) for x in items)`` is left alone when that calls a function for the items
or assigns a name with ``:=``. Shifts, bitwise
operators and ``@`` are left alone, since libraries overload them for their side
effects, and so is an operation, a generator expression, a lambda with defaults or a
function call directly in a ``try`` or ``with`` block, where it may be run only to see
it raise. The same goes for a tuple, list, set or dict there, such as
``os.fork, os.waitpid``, unless it contains a call or a comparison, or only constants.
Boolean operations are only reported if they combine names, constants and comparisons:
``debug and obj.attr`` may stand for an ``if`` that runs a property getter.
Note that dangling commas will cause things to be interpreted as useless tuples.
For example, in the statement ``print(".."),`` is the same as ``(print(".."),)``
which is an unassigned tuple. Simply remove the comma to clear the error.

.. _B019:

**B019**: Use of ``functools.lru_cache``, ``functools.cache`` or
``async_lru.alru_cache`` on methods can lead to memory leaks. The cache may
retain instance references, preventing garbage collection. This is also checked
on ``async def`` methods, where ``alru_cache`` is typically used. Class methods,
static methods and ``__new__`` don't take an instance, so they aren't reported.
Neither are methods of enums, whose members live as long as the class anyway.
A literal ``maxsize`` of zero or less disables caching in ``functools.lru_cache``,
so it cannot retain the instance.

.. code-block:: python

    from functools import cache

    # Avoid: cached keys include self and keep Normalizer instances alive.
    class Normalizer:
        @cache
        def normalize(self, text):
            return text.casefold()

    # Prefer: when the result is independent of self, cache a static method.
    class Normalizer:
        @staticmethod
        @cache
        def normalize(text):
            return text.casefold()

More examples: `B019 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b019.py>`_.

.. _B020:

**B020**: Loop control variable overrides iterable it iterates

.. code-block:: python

    # Avoid: the loop overwrites the list with its final item.
    items = [1, 2, 3]
    for items in items:
        print(items)

    # Prefer: use a separate name for each item.
    items = [1, 2, 3]
    for item in items:
        print(item)

More examples: `B020 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b020.py>`_.

.. _B021:

**B021**: f-string used as docstring. This will be interpreted by python
as a joined string rather than a docstring.

.. _B022:

**B022**: No arguments passed to `contextlib.suppress`.
No exceptions will be suppressed and therefore this context manager is redundant.
Bare `suppress` calls are only flagged when imported from `contextlib` (and not
shadowed), avoiding false positives on similarly named user-defined functions.

.. _B023:

**B023**: Functions defined inside a loop must not use variables redefined in
the loop, because `late-binding closures are a classic gotcha
<https://docs.python-guide.org/writing/gotchas/#late-binding-closures>`__.

.. code-block:: python

    # Avoid: callbacks read i after the loop has finished.
    callbacks = []
    for i in range(3):
        callbacks.append(lambda: i)
    print([callback() for callback in callbacks])  # [2, 2, 2]

    # Prefer: capture each iteration's value.
    callbacks = []
    for i in range(3):
        callbacks.append(lambda i=i: i)
    print([callback() for callback in callbacks])  # [0, 1, 2]

More examples: `B023 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b023.py>`_.

.. _B024:

**B024**: Abstract base class has methods, but none of them are abstract. This
is not necessarily an error, but you might have forgotten to add the @abstractmethod
decorator, potentially in conjunction with @classmethod, @property and/or @staticmethod.

.. _B025:

**B025**: ``try-except`` block with duplicate exceptions found.
This check identifies exception types that are specified in multiple ``except``
clauses. The first specification is the only one ever considered, so all others can be removed.

.. _B026:

**B026**: Star-arg unpacking after a keyword argument is strongly discouraged, because
it only works when the keyword parameter is declared after all parameters supplied by
the unpacked sequence, and this change of ordering can surprise and mislead readers.
There was `cpython discussion of disallowing this syntax
<https://github.com/python/cpython/issues/82741>`_, but legacy usage and parser
limitations make it difficult.

.. _B027:

**B027**: Empty method in abstract base class, but has no abstract decorator. Consider adding @abstractmethod.

.. _B028:

**B028**: No explicit stacklevel argument found. The warn method from the warnings module uses a
stacklevel of 1 by default. This will only show a stack trace for the line on which the warn method is called.
It is therefore recommended to use a stacklevel of 2 or greater to provide more information to the user.
The check is skipped when ``skip_file_prefixes`` is used, except for an explicitly empty tuple,
which does not affect ``stacklevel``.

.. _B029:

**B029**: Using ``except ():`` with an empty tuple does not handle/catch anything. Add exceptions to handle.

.. _B030:

**B030**: Except handlers should only be exception classes or tuples of exception classes.

.. _B031:

**B031**: Using the generator returned from `itertools.groupby()` more than once will do nothing on the
second usage. Save the result to a list if the result is needed multiple times. Taking single items with
``next(group)`` first is fine, since the rest of the group is still there. Comprehensions are checked like
loops, e.g. ``{min(group): max(group) for _, group in groupby(items)}``.

.. _B032:

**B032**: Possible unintentional type annotation (using ``:``). Did you mean to assign (using ``=``)?

.. code-block:: python

    # Avoid: an annotation leaves the dictionary unchanged.
    settings = {}
    settings["port"]: 8000
    print(settings)  # {}

    # Prefer: assign the value with =.
    settings = {}
    settings["port"] = 8000
    print(settings)  # {'port': 8000}

More examples: `B032 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b032.py>`_.

.. _B033:

**B033**: Sets should not contain duplicate items. Duplicate items will be replaced with a single item at runtime.

.. _B034:

**B034**: Calls to `re.sub`, `re.subn` or `re.split` should pass `flags` or `count`/`maxsplit` as keyword arguments. It is commonly assumed that `flags` is the third positional parameter, forgetting about `count`/`maxsplit`, since many other `re` module functions are of the form `f(pattern, string, flags)`.

.. code-block:: python

    import re

    # Avoid: re.IGNORECASE is treated as count, not flags.
    # On Python 3.13+ this also emits a DeprecationWarning for the positional count.
    print(re.sub("a", "b", "AAA", re.IGNORECASE))  # AAA

    # Prefer: pass flags by name to match case-insensitively.
    print(re.sub("a", "b", "AAA", flags=re.IGNORECASE))  # bbb

More examples: `B034 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b034.py>`_.

.. _B035:

**B035**: Found dict comprehension with a static key - either a constant value or variable not from the comprehension expression, or an expression made of these like ``self.name`` or ``row["id"]``. This will result in a dict with a single key that was repeatedly overwritten. An attribute or item is left alone if the comprehension iterates over its object or uses the object in a call, as in ``{reader.line_num: row for row in reader}``, since it may change then.

.. _B036:

**B036**: Found ``except BaseException:`` without re-raising (no ``raise`` in the top-level of the ``except`` block). This catches all kinds of things (Exception, SystemExit, KeyboardInterrupt...) and may prevent a program from exiting as expected.

.. code-block:: python

    # Avoid: swallow exit and interrupt exceptions.
    try:
        run_task()
    except BaseException:
        cleanup()

    # Prefer: clean up, then re-raise.
    try:
        run_task()
    except BaseException:
        cleanup()
        raise

More examples: `B036 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b036.py>`_.

.. _B037:

**B037**: Found ``return <value>``, ``yield``, ``yield <value>``, or ``yield from <value>`` in class ``__init__()`` method. No values should be returned or yielded, only bare ``return``\s are ok.

.. _B038:

**B038**: **Moved to B909** - Found a mutation of a mutable loop iterable inside the loop body. Changes to the iterable of a loop such as calls to `list.remove()` or via `del` can cause unintended bugs.

.. _B039:

**B039**: ``ContextVar`` with mutable literal or function call as default. This is only evaluated once, and all subsequent calls to `.get()` would return the same instance of the default. This uses the same logic as B006 and B008, including ignoring values in ``extend-immutable-calls``.

.. _B040:

**B040**: Caught exception with call to ``add_note`` not used. Did you forget to ``raise`` it?

.. code-block:: python

    # Avoid: the annotated exception is discarded.
    try:
        load_settings()
    except Exception as exc:
        exc.add_note("while loading settings")

    # Prefer: re-raise it with the added note.
    try:
        load_settings()
    except Exception as exc:
        exc.add_note("while loading settings")
        raise

More examples: `B040 tests <https://github.com/PyCQA/flake8-bugbear/blob/main/tests/eval_files/b040.py>`_.

.. _B041:

**B041**: Repeated key-value pair in dictionary literal. Only emits errors when the key's value is *also* the same, being the opposite of the pyflakes like check.

.. _B042:

**B042**: Exception classes with a custom `__init__` should pass all args to `super().__init__()` to work correctly with `copy.copy` and `pickle`.
Both `BaseException.__reduce__` and `BaseException.__str__` rely on the `args` attribute being set correctly, which is set in `BaseException.__new__` and `BaseException.__init__`.
If you define `__init__` yourself without passing all arguments to `super().__init__` it is very easy to break pickling, especially if they pass keyword arguments which both
`BaseException.__new__` and `BaseException.__init__` ignore. It's also important that `__init__` not accept any keyword-only parameters, unless the class defines ``__reduce__`` or ``__reduce_ex__`` to pass them on.
You can also assign all arguments to ``self.args`` after the call, as in ``self.args = (foo, bar)``.
An ``__init__`` without parameters shouldn't pass a message on, as in ``super().__init__("no data")``: copying or unpickling the exception calls the class with that message and raises a ``TypeError``.
Make the message a default instead, as in ``def __init__(self, message="no data"): super().__init__(message)``.
This is only reported if the base is a builtin exception or one from the same module, since others may not pass the message on.
Alternately you can define both `__str__` and `__reduce__` to bypass the need for correct handling of `args`.
If you define `__str__/__reduce__` in super classes this check is unable to detect it, and we advise disabling it.
Exception classes are recognised by resolving builtin and same-module bases where possible, falling back to names ending in ``Exception``, ``Error``, ``Warning``, or ``ExceptionGroup`` for bases from other modules.

.. _B043:

**B043**: Do not call ``delattr(x, 'attr')``, instead use ``del x.attr``.
There is no additional safety in using ``delattr`` if you know the attribute name ahead of time.
``delattr(x, '__debug__')`` is not reported, because ``del x.__debug__`` is a syntax error
from Python 3.14.

.. _B044:

**B044**: `assert <generator_expression>` is always true. Did you forget `all()`?
Also reported for other values that are always truthy, such as a non-empty string
(often a message without its condition, like ``assert "x must be positive"``), a
non-zero number, an f-string with literal text, a t-string, a non-empty list, set
or dict literal, or a lambda.

.. _B045:

**B045**: A loop control variable overrides a variable in an enclosing loop.
Python loops do not create a new scope, so the inner loop overwrites the outer
loop's value. Use different names for nested ``for`` and ``async for`` targets.
Names beginning with an underscore are ignored to allow intentional discards.
Separate function/class/comprehension scopes and a loop's ``else`` suite do not
count as active enclosing loops.

.. _B046:

**B046**: Mutable value passed to ``dict.fromkeys()``. The same object is shared by every key,
so changing it for one key changes it for all of them. Use a dict comprehension instead, e.g.
``{key: [] for key in keys}``.

.. _B047:

**B047**: Unreachable ``except`` handler. An earlier handler already catches a builtin
exception that this one is a subclass of, e.g. ``except ValueError:`` after
``except Exception:``, or a bare ``except:`` after ``except BaseException:``. Only builtin
exceptions are checked, since the hierarchy of other classes isn't known from the source.

.. _B048:

**B048**: Do not use the result of ``str.find()`` or ``str.rfind()`` directly as a boolean.
They return ``-1`` when the substring is missing, which is truthy, and ``0`` when it is found at the
start of the string, which is falsy, so ``if s.find(x):`` reads backwards from what it does. Compare
the returned index explicitly instead, e.g. ``if s.find(x) != -1:`` or ``if s.find(x) == 0:``.
This also applies when the result is only used through ``not``/``and``/``or`` or a walrus
assignment in a condition (e.g. ``if (i := s.find(x)):``).
This is a name-based check, so it can fire on unrelated objects that also define a ``find`` method
(such as BeautifulSoup); add a ``# noqa: B048`` there if needed. Calls with arguments that
``str.find()`` doesn't take are left alone, like ``soup.find("div", class_="price")``,
``soup.find("div", {"class": "price"})`` or, with a class, ``tree.find(exp.Table)``.
So are calls on an imported module, as in ``import findpython`` and
``if findpython.find("python"):``.

.. _B049:

**B049**: ``@abstractmethod`` must be the innermost decorator. When it is listed *before*
``@property``, ``@classmethod``, ``@staticmethod`` or a property ``.setter``/``.getter``/
``.deleter``, it is applied to the resulting descriptor, which raises ``AttributeError``
when the class is defined. Put ``@abstractmethod`` last, directly above the ``def``.
``functools.cached_property`` isn't covered: it doesn't forward ``__isabstractmethod__``,
so there ``@abstractmethod`` has to be the outer decorator.

.. _B050:

**B050**: Unions should not contain duplicate types, as in ``int | int | float`` or
``Union[int, int]``. ``X | Y`` is only checked in annotations and type parameter
bounds, where it makes a union; elsewhere it is usually a set or flag operation. A
repeated member is almost always a
typo or a bad copy-paste, and the duplicate is replaced with a single type at runtime.
Nested unions are flattened, so
``Union[int, Union[int, str]]`` and ``Union[int, str] | int`` are reported too. Members
are compared structurally, including subscripts such as ``list[int]``; calls are skipped,
since repeating one may have side effects, and string annotations are not checked.
``Optional[X]`` is not expanded into ``X | None``, so ``Optional[int] | int`` is not
reported.


Opinionated warnings
~~~~~~~~~~~~~~~~~~~~

The following warnings are disabled by default because they are
controversial.  They may or may not apply to you, enable them explicitly
in your configuration if you find them useful.  Read below on how to
enable.

.. _B901:

**B901**: Using ``return x`` in a generator function used to be
syntactically invalid in Python 2. In Python 3 ``return x`` can be used
in a generator as a return value in conjunction with ``yield from``.
Users coming from Python 2 may expect the old behavior which might lead
to bugs.  Use native ``async def`` coroutines or mark intentional
``return x`` usage with ``# noqa`` on the same line. ``return None`` is
allowed, since it does the same as a ``return`` without a value. Functions
decorated with ``@types.coroutine``, Twisted's ``@inlineCallbacks`` or Tornado's
``@gen.coroutine`` are allowed too, since their callers get the returned value as
the result.

.. _B902:

**B902**: Invalid first argument used for method. Use ``self`` for
instance methods, and ``cls`` for class methods (which includes ``__new__``
and ``__init_subclass__``) or instance methods of metaclasses (detected as
classes inheriting from ``type``, ``ABCMeta``, ``EnumMeta`` or ``EnumType``, written
either bare or dotted such as ``abc.ABCMeta``, or from another metaclass defined
in the same module). Class methods of metaclasses can use ``metacls``, ``mcs`` or
``mcls``. An underscore-prefixed version of an accepted name (such as ``_self``
or ``_cls``) is also accepted, ``subcls`` and ``submetacls`` are accepted for
``__init_subclass__``, and ``metacls`` is accepted for ``__new__`` even when
``type`` isn't an explicit base.
``_generate_next_value_`` isn't checked, since ``enum`` calls it as a static
method even without the decorator.
A function that only the class body calls after defining it isn't checked
either, as in ``db_for_read = _router_func("db_for_read")`` or a method decorated
with ``@_logged``. It is a helper of the class body and gets its arguments from
that call. It is still checked when the class also uses it as a method, as in
``self.helper()``, or keeps it under another name.
A function that the class body wraps with ``name = classmethod(name)`` or
``name = staticmethod(name)`` is checked like one with the decorator, unless
the body may keep the plain function too, as ``alias = name`` does.

.. _B903:

**B903**: Use ``collections.namedtuple`` (or ``typing.NamedTuple``) for
data classes that only set attributes in an ``__init__`` method, and do
nothing else. If the attributes should be mutable, define the attributes
in ``__slots__`` to save per-instance memory and to prevent accidentally
creating additional attributes on instances. Classes that inherit from another
class, such as an exception or ``dict``, or that have a metaclass, are not
reported, since a namedtuple can't replace them.

.. _B904:

**B904**: Within an ``except`` clause, raise exceptions with ``raise ... from err``
or ``raise ... from None`` to distinguish them from errors in exception handling.
See `the exception chaining tutorial <https://docs.python.org/3/tutorial/errors.html#exception-chaining>`_
for details.

.. _B905:

**B905**: ``zip()`` without an explicit `strict=` parameter set. ``strict=True`` causes the resulting iterator
to raise a ``ValueError`` if the arguments are exhausted at differing lengths.

Exclusions are `itertools.count <https://docs.python.org/3/library/itertools.html#itertools.count>`_, `itertools.cycle <https://docs.python.org/3/library/itertools.html#itertools.cycle>`_ and `itertools.repeat <https://docs.python.org/3/library/itertools.html#itertools.repeat>`_ (with times=None) since they are infinite iterators.

A call with fewer than two iterables, like ``zip(items)``, is not reported since there are no lengths to compare.
An unpacked argument can stand for any number of iterables so ``zip(*rows)`` is still reported.

The ``strict=`` argument was added in Python 3.10, so don't enable this flag for code that should work on <3.10.
For more information: https://peps.python.org/pep-0618/

.. _B906:

**B906**: ``visit_`` function with no further call to a ``visit`` function. This is often an error, and will stop the visitor from recursing into the subnodes of a visited node. Consider adding a call ``self.generic_visit(node)`` at the end of the function.
Will only trigger on function names where the part after ``visit_`` is a valid ``ast`` type with a non-empty ``_fields`` attribute.
This is meant to be enabled by developers writing visitors using the ``ast`` module, such as flake8 plugin writers.

.. _B907:

**B907**: Consider replacing ``f"'{foo}'"`` with ``f"{foo!r}"`` which is both easier to read and will escape quotes inside ``foo`` if that would appear. The check tries to filter out any format specs that are invalid together with ``!r``. If you're using other conversion flags then e.g. ``f"'{foo!a}'"`` can be replaced with ``f"{ascii(foo)!r}"``. Not currently implemented for python<3.8 or ``str.format()`` calls.

.. _B908:

**B908**: Contexts with exceptions assertions like ``with self.assertRaises`` or ``with pytest.raises`` should not have multiple top-level statements. Each statement should be in its own context. That way, the test ensures that the exception is raised only in the exact statement where you expect it.

.. _B909:

**B909**: **Was B038** - Found a mutation of a mutable loop iterable inside the loop body. Changes to the iterable of a loop such as calls to `list.remove()` or via `del` can cause unintended bugs. Loops over ``d.keys()``, ``d.values()`` and ``d.items()`` are checked against ``d``, since those are views of the dict rather than copies. Loops over ``enumerate(x)``, ``iter(x)``, ``filter(function, x)``, ``itertools.filterfalse(function, x)`` and ``map(function, x)`` are checked against ``x``, and loops over ``zip(x, y)`` against both ``x`` and ``y``.

.. _B910:

**B910**: Use Counter() instead of defaultdict(int) to avoid excessive memory use as the default dict will record missing keys with the default value when accessed.

.. _B911:

**B911**: ``itertools.batched()`` without an explicit `strict=` parameter set. ``strict=True`` causes the resulting iterator to raise a ``ValueError`` if the final batch is shorter than ``n``.

Infinite iterators are excluded, as in B905_, since all their batches are complete.

The ``strict=`` argument was added in Python 3.13, so don't enable this flag for code that should work on <3.13.

.. _B912:

**B912**: ``map()`` without an explicit `strict=` parameter set. ``strict=True`` causes the resulting iterator
to raise a ``ValueError`` if the arguments are exhausted at differing lengths.

Infinite iterators are excluded, as in B905_.

.. _B913:

**B913**: In a ``zip()`` loop with at least one retained target, one or more
values are discarded by unused ``_`` targets with a direct argument mapping. Those
iterables still affect how many times the loop runs. If this is intentional, use
descriptive variables; otherwise remove the matching arguments and targets.
Calls with an explicit ``strict=`` argument or starred unpacking are not checked.

.. _B914:

**B914**: Implicit string concatenation of two literals on the same line, inside
brackets or call arguments, as in ``["a", "b" "c"]`` or ``f("-x" "--extra")``. This
is usually a missing comma. To concatenate on purpose, join the strings with ``+``,
or wrap them in parentheses: ``["a", ("b" "c")]``. Strings that continue on the next
line, and concatenations that are not inside brackets, are not reported.

.. _B915:

**B915**: Repetition of a list or tuple literal containing a mutable element, as in
``[[0] * columns] * rows``. Each repeated element refers to the same object,
so changing one row changes the others. Use a comprehension such as
``[[0] * columns for _ in range(rows)]`` to create independent rows.
This optional check recognizes literal containers and comprehensions as elements,
including mutable elements inside tuples. It does not infer the types of names or calls.
Repetition by a literal integer of one or less is not reported, and neither is an
operand of a comparison, as in ``assert grid == [[0, 0]] * 3``, which nothing can
change afterwards.

.. _B916:

**B916**: A module-level name conventionally used for a constant, such as
``COLORS``, is assigned a mutable list, set, or dictionary. This optional check
recognizes literals and comprehensions, not calls, aliases, or unpacking.
Use a tuple, frozenset, or read-only mapping where appropriate, or rename a
deliberately mutable value. Read-only mappings do not freeze their contents.

.. _B917:

**B917**: ``re.match`` anchors the pattern at the start of the string, so a
pattern that matches later in the string silently finds nothing. This optional
check takes that implicit anchor as a mistake and asks for ``re.search`` (find
the pattern anywhere) or ``re.fullmatch`` (require it to cover the whole
string) instead. Only the module-level ``re.match`` call is reported; the
``match()`` method of a compiled pattern is left alone.

.. _B918:

**B918**: A variable bound only by ``for`` or ``async for`` targets is read
after a loop in the same scope. The name retains the last value assigned by
the loop, or may be unbound if the iterable was empty. This check also applies
to search loops that use ``break``. To keep the result, initialize a separate
name such as ``found = None`` before the loop and assign ``found = item``
when the loop finds a match.

Other bindings in the same scope suppress the warning. Names declared
``global`` or ``nonlocal`` are skipped. The loop body, target, and ``else``
are part of the loop, but a later loop's iterable is evaluated before that
loop binds its target. The check skips a read in another branch of the same
``if``, ``match`` or ``try`` when the branches are mutually exclusive. It does
not follow control flow through calls, ``return``, ``raise``, ``break`` or
``continue``. Nested function, lambda and class bodies do not count as reads in
the enclosing scope. Decorators, defaults and bases do, and so do annotations
that Python evaluates right away, except those of generic functions.

.. _B950:

**B950**: Line too long. This is a pragmatic equivalent of
``pycodestyle``'s ``E501``: it considers "max-line-length" but only triggers
when the value has been exceeded by **more than 10%**. ``noqa`` and ``type: ignore`` comments are ignored. You will no
longer be forced to reformat code due to the closing parenthesis being
one character too far to satisfy the linter. At the same time, if you do
significantly violate the line length, you will receive a message that
states what the actual limit is. This is inspired by Raymond Hettinger's
`"Beyond PEP 8" talk <https://www.youtube.com/watch?v=wf-BqAjZb8M>`_ and
highway patrol not stopping you if you drive < 5mph too fast. Disable
``E501`` to avoid duplicate warnings. Like ``E501``, this error ignores long shebangs
on the first line and urls or paths that are on their own line::

  #! long shebang ignored

  # https://some-super-long-domain-name.com/with/some/very/long/paths
  url = (
      "https://some-super-long-domain-name.com/with/some/very/long/paths"
  )

If ``max-doc-length`` is set in your ``flake8`` configuration, ``B950`` measures
docstring lines and comment-only lines against it instead of ``max-line-length``,
with the same 10% tolerance. These are the lines ``pycodestyle``'s ``W505`` checks:
string statements on their own (such as docstrings) and comments that are not
trailing a line of code. Other lines, including code with a trailing comment, still
use ``max-line-length``. Without ``max-doc-length``, nothing changes (#285).


How to enable opinionated warnings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To enable Bugbear's opinionated checks (``B9xx``), use ``--extend-select`` on the
command line or ``extend-select`` in your configuration file. For example, this
``.flake8`` file enables ``B950`` and disables ``E501`` to avoid duplicate warnings::

  [flake8]
  max-line-length = 80
  extend-ignore = E501
  extend-select = B950

To enable all optional warnings, use ``extend-select = B9``.

**Note:** Bugbear's enforcement of explicit opinionated warning selection is deprecated
and will be removed in a future release. It is recommended to use ``extend-ignore`` and
``extend-select`` in your ``flake8`` configuration to avoid implicitly altering selected
and/or ignored codes.

Configuration
-------------

The plugin currently has the following settings:

.. _extend_immutable_calls:

``extend-immutable-calls``: Specify a list of additional immutable calls.
This could be useful, when using other libraries that provide more immutable calls,
beside those already handled by ``flake8-bugbear``. Calls to these method will no longer
raise a ``B008`` or ``B039`` warning.

.. _classmethod_decorators:

``classmethod-decorators``: Specify a list of decorators to additionally mark a method as a ``classmethod`` as used by B902. The default only checks for ``classmethod``. When an ``@obj.name`` decorator is specified it will match against either ``name`` or ``obj.name``.
This functions similarly to how `pep8-naming <https://github.com/PyCQA/pep8-naming>` handles it, but with different defaults, and they don't support specifying attributes such that a decorator will never match against a specified value ``obj.name`` even if decorated with ``@obj.name``.

For example::

  [flake8]
  max-line-length = 80
  max-complexity = 12
  ...
  extend-immutable-calls = pathlib.Path, Path
  classmethod-decorators = myclassmethod, mylibrary.otherclassmethod

Tests / Lints
---------------

Just run::

    coverage run -m pytest tests/test_bugbear.py

For seeing the report afterwards run::

    coverage report


For linting::

    pre-commit run -a


License
-------

MIT


Change Log
----------

UNRELEASED
~~~~~~~~~~

* B042: report an exception whose ``__init__`` takes no arguments but passes some
  to ``super().__init__()``, as in ``def __init__(self): super().__init__("no data")``.
  Copying or unpickling it raises a ``TypeError``.
* B918: add an optional check for reads of loop variables after a ``for`` or
  ``async for`` loop (#79).
* B007: don't report a loop variable that is read in the loop target, as in
  ``for i, out[i] in enumerate(items): pass``.
* B909: also check loops over ``zip(x, y)`` for mutations of ``x`` and ``y``, as in
  ``for old, new in zip(items, others): items.remove(old)``.
* B046: detect shared mutable values in ``defaultdict.fromkeys()`` and
  ``ChainMap.fromkeys()``, and flag ``ChainMap()`` as a shared value.
* B046: detect shared mutable values in ``dict.fromkeys()`` when the mapping
  or the value constructor has type arguments, as in ``dict.fromkeys(keys, list[int]())``.
* Document project scope: third-party-library-specific checks are out of scope for
  ``flake8-bugbear``; propose them in a dedicated plugin instead (#414).
* B018, B031 and other checks that look up builtins: recognize module-level
  rebindings inside compound statements (``if``, ``for``, ``with``, ``match``,
  walrus expressions, and class/function headers) (#874).
* B031: don't report a group that was saved with ``if len(group := list(group)) > 1:``
  or ``key, group = key.title(), list(group)``, as for ``group = list(group)``.
* B023: don't report a function defined in a loop that is only passed to a call that
  is done with it on return, such as ``sorted(rows, key=by_order)``,
  ``re.sub(pattern, replace, text)`` or ``list(map(convert, rows))``, as for a lambda.
* B909: check loops over ``itertools.filterfalse(function, x)`` for mutations of ``x``.
* B909: also check loops over ``filter(function, x)`` and ``map(function, x)`` for
  mutations of ``x``, as in ``for item in filter(is_old, items): items.remove(item)``.
* B909: detect calls to ``OrderedDict.move_to_end()`` while iterating over the
  dictionary or its views.
* B018: report useless boolean operations used as statements, such as
  ``a == b and c == d``.
* B050: detect repeated generic types with a union in a type argument,
  as in ``list[int | None] | list[int | None]``.
* B048: don't report calls to the ``find()`` function of an imported module, as in
  ``import findpython`` and ``if findpython.find("python"):``.
* B019: also skip enums that inherit from another enum class of the same module.
* B040: count an assignment expression such as ``(error := e)`` as using the
  exception, like ``error = e``.
* B040: also recognize calls like ``traceback.print_exc()`` when the module is
  imported under another name, as in ``import traceback as tb``.
* B014: report more standard library exceptions that are an alias or a
  subclass of a builtin one, as in ``except (ValueError, json.JSONDecodeError):``,
  ``except (OSError, socket.timeout):`` and ``except (OSError, os.error):``.
* B047: recognize built-in exceptions imported under an alias when checking
  for unreachable handlers.
* B018, B031 and other checks that look up builtins: use the binding in effect at
  the call instead of the last one in the function or class. For example, ``len([])``
  in a class body is reported even if the class defines ``len()`` after it.
* B016: report raising a template string literal, as in ``raise t"bad value: {value}"``.
* B905: don't report ``zip()`` with fewer than two iterables, as in ``zip(items)``,
  where ``strict=`` has no lengths to compare. A call with an unpacked argument is
  still reported, as in ``zip(*rows)``.
* B023: don't report a lambda that is assigned to a name and only called in the same
  iteration.
* B023: don't report a function that is only returned, since that ends the loop, as in
  ``def callback(): ...`` followed by ``return callback``.
* B902: don't report the ``cls`` argument of a method that the class body turns
  into a class method with ``name = classmethod(name)``, as in Django's
  ``QuerySet.as_manager``. ``name = staticmethod(name)`` is handled like the
  decorator too.
* B008: accept the built-in immutable calls through an import alias too, as in
  ``import re as _re`` with ``_re.compile(...)`` or
  ``from operator import itemgetter as ig`` with ``ig(1)``. Aliases were only
  resolved for ``extend-immutable-calls``.
* B006: treat ``bytearray()`` as a mutable default. It was reported as B008 in a
  function and not at all in a lambda or a ``typing.NamedTuple`` field.
* B006, B008, B039: look through type arguments, so ``list[int]()`` as a default is
  B006 like ``list()``, and ``frozenset[str]()`` is allowed like ``frozenset()``.
* B912: report ``map(function, *iterables)`` without ``strict=`` because the
  unpacked arguments can contain multiple iterables of different lengths.
* B911: don't report ``itertools.batched()`` with an infinite iterator such as
  ``itertools.count()``, whose batches are all complete.
* B905, B911, B912: don't take ``itertools.repeat(*args)`` for an infinite iterator,
  since the unpacked arguments may include ``times``.
* B024, B027: recognize abstract members that are assigned in the class body, such as
  ``name = abc.abstractproperty()``, ``name = property(abstractmethod(function))`` or
  ``name = functools.partialmethod(abstractmethod(function))``, also when several are
  assigned at once, as in ``a, b = abc.abstractproperty(), abc.abstractproperty()``.
* B004: don't report ``getattr(x, "__call__", default)`` when the method itself
  is used, as in ``func = getattr(x, "__call__", x)`` or
  ``iscoroutinefunction(getattr(x, "__call__", x))``. It is still reported as a
  condition and when it is compared with ``None``.
* B018: don't report ``all()``, ``any()``, ``tuple()`` and the other builtins that go
  through their argument when it is a generator expression that calls a function
  for the items or assigns a name with ``:=``, as in
  ``any(handler.close() for handler in handlers)``.
* B902: don't report a function that only the class body calls, such as a
  factory or a decorator the class defines for its own methods, as in
  ``db_for_read = _router_func("db_for_read")``.
* B007: don't report a loop variable that is assigned a default before the loop and
  read after it, as in ``index = -1``, ``for index, item in enumerate(items): ...``
  and ``return index`` (#68).

26.12.30
~~~~~~~~

* B009, B010, B043: report non-ASCII attribute names such as
  ``getattr(row, "नाम")`` when Python would preserve the name in
  ``row.नाम``. Names that change under Unicode normalization are left alone.
* B023: report loop variables read by a generator expression when the
  function returning it is called inside the loop and the generator is
  saved in a container (#844). The same goes for a function that returns a lambda.
* B046: flag a shared mutable buffer in calls such as
  ``dict.fromkeys(keys, bytearray())``.
* B023: don't report a function defined in an ``if``, ``try``, ``match`` or
  nested loop inside the loop if it is only called there, or one whose other
  calls are recursive.
* B040: count uses of an exception, and notes added to it, in the handlers of a
  ``try`` nested in its ``except`` block, such as ``raise other from exc``.
* B031: don't report a group whose name is rebound to a part of a new container, as in
  ``group = list(group)[:5]``, or to a value that has nothing to do with the group.
* B018: don't report a tuple, list, set or dict directly in a ``try`` or ``with``
  block, such as ``os.fork, os.waitpid``, where it may be there only to see a lookup
  raise. It is still reported if it contains a call or a comparison, as in
  ``a == b, "message"`` with a forgotten ``assert``, or only constants.
* B909: don't report an assignment to a literal key that the loop variable was just
  compared with, as in ``if key == "a": d["a"] = 1`` in a loop over ``d``, since it
  replaces the value of an existing key.
* B050: also check unions in type parameter bounds, such as
  ``def f[T: int | int](): ...``.
* B050: report duplicate union members containing ``...``, such as
  ``tuple[int, ...] | tuple[int, ...]``.
* B004, B009, B010, B043: recognize ``getattr``, ``hasattr``, ``setattr``
  and ``delattr`` under another name, such as ``builtins.getattr`` or
  ``from builtins import getattr as get``. A local function of the same
  name is left alone.

26.12.29
~~~~~~~~

* B024: don't report an abstract base class whose only method is
  ``__subclasshook__``, such as rich's ``RichRenderable``. It is there for
  ``isinstance()`` checks, and making the hook abstract would break subclasses.
* B050: new check for duplicate types in a union, such as ``int | int | float``
  or ``Union[int, int]`` (#371).
* B010, B043: don't report ``setattr(x, "__debug__", val)`` and
  ``delattr(x, "__debug__")``. ``x.__debug__ = val`` is a syntax error, and so
  is ``del x.__debug__`` from Python 3.14.
* B903: don't flag classes with a metaclass, as in ``class Connection(metaclass=Singleton)``.
* B016: report raising a string built by concatenation, as in ``raise "bad value: " + value``.
* B015: don't report an ordering or membership test directly in a
  ``with contextlib.suppress(...)``, as in a ``try`` with an ``except``
* B035: report static attributes, items and other expressions of outer names used
  as dict comprehension keys, such as ``self.name``
* B031: check comprehensions too, as in
  ``[(sum(group), len(list(group))) for _, group in groupby(items)]``. A comprehension
  in the body of a loop now counts as a nested loop, and one that uses the group's
  name for its own variable no longer counts as using the group.
* B901: don't report functions decorated with Twisted's ``@inlineCallbacks`` or
  Tornado's ``@gen.coroutine``, which pass the returned value on to the caller.
* B915: don't report a repeated list that is only compared, as in
  ``assert grid == [[0, 0]] * 3``.
* B018, B905 and other checks using the shared lookup now recognize
  optional imports in module-level ``try`` blocks that shadow a builtin,
  such as ``from helpers import map``. Keep Python 2 compatibility imports
  such as ``from itertools import izip as zip`` from hiding builtins.
* B909: detect dictionary mutations while iterating over a dictionary or its
  views with ``reversed()`` (see #454).
* B017: report the call form too, as in
  ``self.assertRaises(Exception, func, arg)`` and
  ``pytest.raises(Exception, func, arg)``.

26.12.28
~~~~~~~~

* Much faster: Bugbear's own checks took about 3.6 times less CPU time on 6,400 real
  files, with identical reports. Each module is now walked once for import lookups,
  not once per lookup. (#832)
* B023: report a lazy iterator that uses the loop variable when it is returned by
  a lambda that is called right away, as in
  ``list(starmap(lambda *a: map(lambda b: b + limit, a), values))``.
* B023: don't flag a lambda that only the iterator of an inner loop calls, as in
  ``for chunk in iter(lambda: f.read(8192), b"")`` or a loop over
  ``itertools.takewhile(lambda v: v < limit, values)``.
* B048: ignore searches with a compiled regular expression, such as
  ``soup.find(re.compile("^h[1-6]$"))``, which ``str.find()`` cannot accept.
* B909: track live mutations per control-flow path so ``continue`` preserves
  mutations from enclosing blocks while unconditional exits after ``if``/``else``
  still clear them.
* B018: a parameter or method in another scope no longer hides a discarded
  call to a lazy builtin like ``map(print, items)``. A local parameter still
  takes precedence over an explicit import of the builtin.
* B019: skip ``functools.lru_cache`` with a literal non-positive ``maxsize``,
  such as ``@lru_cache(0)``, since it stores no keys.
* B044: report assertions on t-strings, which always produce a truthy
  template object, even for ``t""``.
* B007: don't report loops that call ``locals()`` or ``vars()``, or ``eval()`` or
  ``exec()`` without namespaces, which can read the loop variable, as in
  ``print("{name}".format(**locals()))``.
* B016: report raising a string literal formatted with ``.format_map()``.
* B046: detect mutable elements inside tuple literals passed to
  ``dict.fromkeys()``, as in ``dict.fromkeys(keys, (0, []))``.
* B006 and B039: report a mutable literal or comprehension that a conditional
  expression, the last operand of ``and``/``or``, or ``:=`` can return as the
  default, such as ``def f(a=[] if flag else None)``.
* B041: don't flag equal values of different types, such as ``1`` and ``True``,
  even inside tuples.

26.12.27
~~~~~~~~

* B906: don't report a method that passes a visit function to another function,
  as in ``map(self.visit, node.args)``.
* B041: recognize complex literals like ``1 + 2j`` in dictionary keys and values,
  including when a key like ``1 + 0j`` overwrites ``1``.
* B950: ignore ``noqa`` comments in any case, such as ``# NOQA: F401``, as flake8
  does.
* B902: treat classes inheriting from a metaclass defined in the same module as
  metaclasses, so their methods can take ``cls``.
* B904: don't report re-raising a caught exception bound to a non-lowercase
  name, such as ``except ValueError as E: raise E``.
* B903: also report classes whose ``__init__`` annotates the attributes it
  assigns, as in ``self.x: int = x``.
* B041: ignore repeated pairs when a dictionary unpacking or an intervening
  value can make the later assignment necessary.
* B035: report complex literals used as static dict comprehension keys,
  such as ``{1 + 2j: item for item in items}``.
* B909: check loops over ``iter(x)`` for mutations of ``x``, including when
  nested with ``enumerate()``.
* B017: treat ``match=""`` like ``match=None``, as an empty pattern matches every
  message.
* B950: count only the whitespace before a long URL or path when deciding whether
  to skip it, as in E501. A trailing newline or trailing spaces no longer count.
* B035: report a tuple of constants used as a dict comprehension key, such
  as ``{(1, "a"): item for item in items}``.
* B006: also check the defaults of a ``lambda``, which are evaluated
  when the lambda is created and shared between calls, as in
  ``lambda a=[]: a``.
* B023: recognize ``functools.reduce()`` imported under another name.
* B024, B027: recognize abstract methods and properties defined in an ``if`` or ``try``.
* B006 and B039: detect lists built by repetition or concatenation, as in
  ``def f(row=[0] * 3): ...``.
* B901: don't report ``return None``, which does the same as ``return``.
* B901: don't report functions decorated with ``@types.coroutine``, whose return
  value is the result of awaiting them.
* B048: don't report calls that search for a class, as in ``tree.find(exp.Table)``.
* B031: also check loops over ``enumerate(groupby(...))``.
* B903: don't flag classes whose ``__init__`` takes ``*args`` or ``**kwargs``,
  since a namedtuple can't.
* B023: don't flag a name that the function binds itself with an import, an
  ``except ... as`` clause, or a nested function or class.
* B006: also check the defaults of ``typing.NamedTuple`` fields, as in
  ``tags: list[str] = []``. All instances created without a value for the
  field share its default. (#253)
* B042: don't report keyword-only parameters or ``**kwargs`` on an exception
  class that defines ``__reduce__`` or ``__reduce_ex__`` and passes a message
  to ``super().__init__()``.

26.12.25
~~~~~~~~

* B033: detect duplicate complex literals in sets, such as ``{1 + 2j, 1 + 2j}``.
* B902: accept underscore-prefixed canonical first arguments (such as ``_self``
  or ``_cls``), ``metacls`` for ``__new__`` on classes without an explicit
  metaclass base, and ``subcls`` or ``submetacls`` for ``__init_subclass__`` (#33).
* B909: don't report a mutation followed by ``break`` or ``return`` inside a
  ``with`` or ``match`` block.
* B024, B027: recognize import aliases for ``abc`` and its names, such as
  ``from abc import abstractmethod as abstract``.
* B950: don't count the whitespace before an ignored ``noqa``, ``type: ignore`` or
  ``pragma:`` comment. Trailing whitespace is no longer counted, as in E501.
* B036: don't report ``raise e.with_traceback(tb)`` if ``e`` is the caught
  exception, which is raised again.
* B023: don't flag a lambda passed to an ``itertools`` function that is consumed right
  away, as in ``list(itertools.takewhile(lambda ..., x))``.
* B017: also check an exception passed by keyword, as in
  ``pytest.raises(expected_exception=Exception)``.
* B912: don't report ``map()`` with an infinite iterator such as
  ``itertools.count()``, like B905 does for ``zip()``.
* B909: also check loops over ``enumerate(x)`` for mutations of ``x``.
* B031: don't report a use after an ``if`` branch that already used the group but
  ends in ``continue``, ``break``, ``return`` or ``raise``.
* B023: don't flag a lambda passed as the replacement to ``re.sub`` or ``re.subn``,
  which call it before they return.
* B904: don't report ``raise err.with_traceback(tb)`` if ``err`` is the caught
  exception, which is raised again.
* B901: don't report functions whose explicit ``Generator`` return type is quoted or
  uses an import alias, such as ``import typing as t``.
* B909: report mutations followed by a ``break`` that only ends an inner loop,
  such as ``for value in values:`` inside ``for values in some_dict.values():``.
* B015: don't report an ordering or membership test directly in a ``try`` with an
  ``except``, where it may be run only to see it raise.
* B016: also report raising a formatted string literal, as in
  ``raise "bad value: %s" % value`` and ``raise "bad value: {}".format(value)``.
* B019: don't report methods of classes inheriting from ``enum.Enum`` or another
  ``enum`` base, whose members live as long as the class.
* B023: don't flag a lambda passed to ``pytest.raises`` or to unittest's
  ``assertRaises``, ``assertRaisesRegex``, ``assertWarns`` or ``assertWarnsRegex``,
  which call it before they return.

26.12.23
~~~~~~~~

* B909: check for mutations when a loop stores its key in a subscript.
* B031: treat the cases of a ``match`` statement as mutually exclusive, as for
  ``if``/``else``.
* B023: detect closures over names bound by ``with ... as`` and by ``match``
  patterns in a loop. A function in a ``with`` block that is only called there is
  no longer reported if the loop defines its name once.
* B012: report each control statement in nested ``finally`` blocks only once.
* B030: don't report tuples that are put together with ``+`` or ``*``, e.g.
  ``except ERRORS + (ValueError,):``.
* B032: also catch accidental annotations on nested attributes, e.g.
  ``config.server.port: 8000`` and ``servers[0].port: 8000``.
* B020: don't report a name that a comprehension binds and reads in a later
  ``for`` clause, as in
  ``for node in [c for node in nodes for c in node.children]``. A lambda
  parameter in a later ``for`` clause no longer hides the same name read
  elsewhere in the loop's iterable, so
  ``for x in [b for a in x for b in sorted(a, key=lambda x: x)]`` is now
  reported.
* B031: don't count ``next(group)`` as a use of the whole group, as in
  ``first = next(group)`` followed by ``rest = list(group)``.
* B905, B912, B913: recognize renamed builtins such as
  ``from builtins import zip as pair``.
* B019: don't report ``__new__``, which takes the class and not an instance.
* B031: don't report a group that a comprehension, ``dict()`` or ``[*group]``
  replaces, e.g. ``group = [name for name, _ in group]``, as for ``list()``.
* B902: treat classes inheriting from ``enum.EnumType``, the name of ``EnumMeta``
  since Python 3.11, as metaclasses.
* B902: don't report ``_generate_next_value_`` in enums, which is called as a
  static method even without the decorator.
* B018: don't report calls directly in a ``try`` or ``with`` block, such as
  ``len(x)`` in ``with pytest.raises(TypeError):``, as for operations.
* B048: don't report calls with arguments that ``str.find()`` doesn't take, e.g.
  ``soup.find("div", class_="price")``.
* B042: don't report exceptions that assign their arguments to ``self.args``, e.g.
  ``self.args = (foo, bar)``.
* B902: accept ``mcls`` as the first argument of class methods of metaclasses, as
  used by ``abc.ABCMeta`` and ``enum.EnumType``.
* B020: a lambda's parameters now hide outer names in its body only, and its
  default values are read in the enclosing scope. This reports loops that were
  silent before, such as ``for x in sorted(x, key=lambda x: x)`` and
  ``for x in map(lambda r, x=x: r + x, rows)``. Positional-only, keyword-only,
  ``*args`` and ``**kwargs`` parameters, and names the body assigns with ``:=``,
  now count as the lambda's own, so ``for x in map(lambda *x: x, rows)`` is no
  longer reported.

26.12.21
~~~~~~~~

* B019: recognize aliased imports of ``functools`` and ``async_lru`` cache
  decorators on instance methods.
* B042: resolve exception inheritance where it can be known statically.
  Builtin exceptions whose names don't look like exceptions, such as
  ``KeyboardInterrupt`` and ``SystemExit``, and bases defined in the same
  module are now recognised, and a class inheriting only from a plain
  same-module class is no longer treated as an exception. Fixes #538.
* B909: keep checking for mutations when a shadowed ``list``, ``dict``,
  ``set`` or ``sorted`` may return the original iterable.
* B007: don't flag names used to assign to attributes or subscripts in
  loop targets, e.g. ``for row[key] in values:``.
* B023: detect closures over names rebound by assignment expressions in
  a ``while`` condition or loop body, e.g. ``while chunk := stream.read(1024):``.
* B021: also report f-strings used as module docstrings.
* B046: recognize imported mutable constructor aliases in ``dict.fromkeys()``
  and ignore constructors shadowed by function parameters.
* B017: recognize aliases of ``pytest.raises`` and ignore a directly imported
  ``raises`` when a function parameter shadows it.
* B905, B912, B913: skip calls to ``zip`` or ``map`` when a parameter or local
  binding replaces the builtin.
* B910: skip ``defaultdict(int)`` when a parameter or local binding shadows
  the constructor or the factory.
* B040: don't count re-raising or logging the exception in a nested bare
  ``except:`` as using the outer exception.
* B016: also flag raising a tuple, list, set or dictionary literal, such as
  ``raise (ValueError, "bad input")``.
* B005: also flag repeated bytes in byte string arguments to ``strip()``,
  ``lstrip()`` and ``rstrip()``.
* B033: detect duplicate tuple literals in sets, including nested tuples.
* B015, B908: recognize aliases of ``pytest.raises`` and ``pytest.warns``
  in ``with`` statements and ignore locally shadowed assertion helpers.
* B908: report a multi-statement block only once when several assertions
  share a ``with`` statement, e.g. ``pytest.warns`` and ``pytest.raises``.
* B039: recognize aliases of ``contextvars`` and ``ContextVar`` and ignore
  calls to a shadowing parameter.
* B039: check defaults on parameterized calls such as
  ``ContextVar[list[str]]("items", default=[])``.
* B032: catch accidental annotations on subscripts of expressions such as
  ``settings["server"]["port"]: 8000`` and ``self.options["timeout"]: 30``.
* B915: detect shared rows built by repeating a list comprehension,
  a concatenation of lists or an already repeated list.
* B046: detect lists built by repetition or concatenation in
  ``dict.fromkeys()``, e.g. ``dict.fromkeys(keys, [0] * width)``.

26.12.18
~~~~~~~~

* B909: ignore mutations through a name that the loop target has rebound,
  including in loops over dictionary views.
* B044: check the value of an assignment expression used as an assertion.
* B035: report signed numeric keys in dict comprehensions, such as
  ``{-1: item for item in items}``.
* B007: do not report a loop control variable that is used in the loop's
  ``else`` clause.
* B031: don't count uses of a ``groupby()`` iterator in opposite arms of a
  conditional expression as two uses.
* B003: detect replacements of ``os.environ`` in chained assignments,
  unpacking targets and annotated assignments with a value.
* B917: add an optional check for calls to ``re.match``, which implicitly
  anchors the pattern at the start of the string (#132).
* B017: check exception tuples passed to ``assertRaises`` and ``pytest.raises``
  for ``Exception`` and ``BaseException``.
* Respect module-level rebindings of a name declared ``global`` in a function
  or class body.

26.12.17
~~~~~~~~

* Avoid false positives when a module assigns to a builtin or imported name
  inside a compound statement.
* B049: recognize import aliases for ``abc.abstractmethod`` and the built-in
  descriptors ``property``, ``classmethod`` and ``staticmethod``.
* Reuse the result of scanning a function or class body for a local binding
  when the same name is checked repeatedly (#708).
* B909: detect slice assignments to the iterable when a loop unpacks its
  elements.
* B909: treat uncaught ``raise`` like ``break``/``return`` while still flagging
  caught raises inside ``try``/``except`` blocks.
* Reuse cached module imports when resolving names in local scopes.
* B909: ignore deferred lambda bodies, but check eager defaults and direct calls.
* B017: report ``pytest.raises(Exception, match=None)`` when there is no
  ``check`` predicate to filter the exception.
* B010, B043: only suggest assignment or ``del`` for standalone calls. Neither
  statement can replace a call inside an expression such as a lambda body.
* B023, B035: recognize names bound by list and starred unpacking in
  comprehension targets.
* B950: report a long last line that doesn't end with a newline, which was
  measured one character short.
* B042: don't take ``builtins.object`` or a known non-exception stdlib base such
  as ``abc.ABC``, ``typing.Protocol``, ``enum.Enum`` or
  ``contextlib.AbstractContextManager`` for an exception base class.
* B022, B028, B031, B034, B905, B910, B911: recognize names assigned from a
  module under another name at module level, e.g. ``bt()`` after
  ``bt = itertools.batched`` or ``w()`` after ``w = warnings.warn``.
* B905, B911, B912: recognize ``strict`` given in an unpacked dict literal, as in
  ``zip(a, b, **{"strict": False})``.
* B031, B911: don't flag ``groupby()`` or ``batched()`` imported from
  ``itertools`` when a function's parameter or local variable rebinds that name.
* B036: do not count re-raises in nested function or method bodies as re-raising
  the exception handled by the enclosing ``except`` clause.
* B048: catch boolean uses of ``find`` and ``rfind`` in match guards and in the
  branches of a conditional expression whose result is tested.
* B046: detect mutable values in ``OrderedDict.fromkeys()`` when passed with
  ``iterable=`` or when ``OrderedDict`` or ``collections`` is imported under an alias.
* B046: recognize dictionary displays and imports of ``builtins.dict`` in
  ``fromkeys()`` calls, and skip shadowed ``dict`` and ``OrderedDict`` names.
* B014, B047: respect exception names rebound by a function parameter, local
  import, assignment or class definition.
* B909: detect calls to ``appendleft``, ``extendleft``, ``popleft`` and
  ``rotate`` on a deque during iteration.
* B031: allow reusing a group after it is rebound to a new ``list``, ``tuple``,
  ``set``, ``frozenset`` or ``sorted`` container built from it, and when a nested
  loop rebinds the group's name as its loop variable.
* B018: don't report a call such as ``len(x)`` when the module binds that name
  itself, as in ``def len(...)`` or ``from mylib import sorted``.

26.12.14
~~~~~~~~

* B025: don't report duplicates for exception expressions that aren't static
  names, such as ``except get_exc(1).Error``.
* B910: skip ``defaultdict(int)`` when the module binds ``int`` to a different
  factory.
* B909: detect mutations in direct deletion targets, such as
  ``del cache[items.pop()]`` inside a loop over ``items``.
* B909: do not report mutations inside nested function bodies merely because
  the function is defined in the loop.
* B042: recognize module-qualified exception base classes.
* B045: point to the reused loop variable in an unpacking target and report it
  only once per loop.
* B913: report an unused ``_`` in a ``zip()`` loop when a nested function or
  lambda reads its own ``_`` parameter.
* B020: don't report names that a set comprehension binds in its own scope,
  as was already the case for list, dict and generator comprehensions.
* B023: don't flag a name that a function nested inside the loop's function binds as
  one of its own parameters, as in ``return lambda x: x``.
* B915: detect shared rows built by list concatenation, as in
  ``[[0] * columns + [None]] * rows``.
* B017: don't report ``pytest.raises(Exception, check=...)``, which filters the
  exception like ``match=`` does.
* B041: detect duplicate dict entries whose keys or values are signed numbers,
  such as ``{-1: x, -1: x}``.

26.12.12
~~~~~~~~

* B012: report a ``break`` or ``continue`` in the ``else`` suite of a loop inside
  ``finally`` when it exits to a loop outside ``finally``.
* B916: add an optional check for mutable values assigned to module constants.
* B905: recognize ``itertools.repeat(object=value)`` as an infinite iterator.
* B014, B047: don't take a name that the module binds itself for the builtin
  exception, as in ``from mylib import TimeoutError`` or its own
  ``class ConnectionError(Exception)``.
* B909: allow mutating the loop iterable on a path that immediately returns.
* B030: don't flag except handlers that are only known at runtime: subscripts
  (``except ERRORS[key]:``), conditional expressions
  (``except A if cond else ():``), assignment expressions and ``await``.
* B027: don't flag the ``@x.setter``, ``@x.getter`` or ``@x.deleter`` of an abstract
  property, which don't need their own ``@abstractmethod``.
* B036: don't flag ``except BaseException:`` after an earlier handler of the same
  ``try`` re-raises ``SystemExit`` and ``KeyboardInterrupt``, as asyncio does.
* B042: don't flag an exception class that defines ``__reduce__`` or ``__reduce_ex__``
  and passes a message to ``super().__init__()``, like ``asyncio.IncompleteReadError``.
* B023: don't flag a nested function that uses a parameter or local variable of
  the function it is defined in, e.g. ``(lambda x: lambda: x)(x)`` or a
  ``def make(x):`` factory that returns an inner function using ``x``.
* B040: don't flag an exception with an added note that is returned, yielded or
  added with an augmented assignment such as ``errors += [e]``.

26.12.10
~~~~~~~~

* B022, B028, B034: recognize module aliases and names imported from
  ``contextlib``, ``warnings`` and ``re`` (including ``from ... import ... as ...``),
  unless shadowed (#357).
* B905: a parameter or local variable named like an ``itertools`` import
  (``count``, ``cycle``, ``repeat``) is no longer taken for the infinite
  iterator.
* B915: Add an optional check for repeated mutable elements in lists and tuples.
* B903: only suggest a data class when the initializer assigns directly to the instance.
* B909: detect augmented assignments to subscripts and slices of the loop iterable.
* B016: report byte literals and ellipsis in raise statements.
* README: add Avoid/Prefer code examples for B012, B014, B019, B020, B036 and B040.
* B909: detect subscript assignments and deletions in unpacked targets.
* B033: detect duplicate signed numeric literals in sets.
* B910: also report ``collections.defaultdict(int)``, including when
  ``collections`` is imported under another name, or ``defaultdict`` is
  imported from it under another name.
* B031, B905, B911: recognize names imported from ``itertools`` under another
  name, e.g. ``bt()`` after ``from itertools import batched as bt``.
* B031, B905, B910, B911, B912, B913: don't treat ``zip``, ``defaultdict`` and
  the other checked names as the originals once a module-level unpacking
  (``zip, map = ...``), ``for`` loop or ``with ... as`` rebinds them.
* B909: don't report mutations through the loop iterable's name after it is
  bound to a new container, e.g. ``items = []`` inside ``for item in items:``.

26.11.22
~~~~~~~~

* B914: Add an optional check for implicit string concatenation on one line inside
  brackets or call arguments, where a comma is probably missing (#156)
* B009, B010, B043: don't flag a private ``__name`` inside a class, where
  ``obj.__name`` would be name-mangled and not equivalent
* B031: avoid ``IndexError`` crash on empty or 1-element tuple targets in
  ``itertools.groupby()`` loops and support 2-element list unpacking targets
* B909: check annotated subscript assignments inside loops.
* B023: don't flag a lambda that is called right where it is defined, e.g. ``(lambda: x)()``
* B040: still report when the only call is ``fut.exception()``, ``task.exception()``
  or ``logger.exception(..., exc_info=False)``, which don't show the caught exception
* B018, B031, B911: a function parameter named ``map``, ``groupby``, ``batched``
  and so on means the bare name isn't the builtin/itertools one, like a local
  variable of that name already did
* B031, B905, B911: recognize ``itertools`` imported under another name, e.g.
  ``it.batched()`` and ``it.cycle()`` after ``import itertools as it``
* B007, B020: also check ``async for`` loops
* B017, B022: check every item of a multi-item ``with`` statement, not just the
  first one, e.g. ``with open(path), pytest.raises(Exception):``
* README: add Avoid/Prefer code examples for B004, B007 and B034
* B905: don't flag ``zip()`` with a bare ``count()``, ``cycle()`` or ``repeat()``
  imported from ``itertools``, which are infinite like ``itertools.count()``

26.11.16
~~~~~~~~

* B048: Add new check for using the result of `str.find()`/`str.rfind()` directly as a boolean (#170)
* B909: detect mutations when a loop unpacks the iterable's elements.
* B040: don't report an exception whose note is shown by ``logger.exception()``,
  ``exc_info=True``, ``traceback.print_exc()``/``format_exc()`` or ``sys.exc_info()``
* B021: also check f-string docstrings on ``async def`` functions
* README: add Avoid/Prefer code examples for B006, B008, B015, B017, B023 and B032

26.11.9
~~~~~~~

* Drop Python 3.10 support (flake8 itself now requires >=3.11)
* B018: only report a ``map()``, ``filter()``, ``reversed()``, ``zip()`` or
  ``enumerate()`` statement when the name is the builtin, not when the module
  defines or imports its own function under that name, which may well do the work
* B031, B911: a bare ``groupby``/``batched`` imported from ``itertools`` no longer
  counts as ``itertools`` when a later module-level ``def`` or assignment replaces it
* B031, B911: an annotated ``batched: Callable = itertools.batched`` counts as
  ``itertools``, like the same assignment without the annotation
* B912, B913: only report ``map()`` and ``zip()`` when the name is the builtin, not
  when a module-level ``def``, ``class``, import or assignment replaces it with
  something else
* B905, B910: only report ``zip()`` and ``defaultdict(int)`` when the name is the
  builtin ``zip``/``collections.defaultdict``, not when a module-level ``def``,
  ``class``, import or assignment replaces it with something else
* B018, B031, B905, B910, B911: an import or ``zip = builtins.zip`` style alias
  inside a function or class no longer overrides the module's own ``def``,
  ``class`` or import of that name, since it only binds the name locally
* B042: don't report an ``__init__`` that calls a direct base class's ``__init__``
  explicitly and forwards its own arguments unchanged and in order, like
  ``Exception.__init__(self, msg, opt)``, also after another base's ``__init__``
  such as a mixin's
* Add type hints throughout bugbear, checked with ``mypy --strict`` in tox and CI

26.10.27
~~~~~~~~

* B007: don't flag a loop variable that is read by a function or lambda defined
  in the same scope as the loop (#175)
* B049: New check for ``@abstractmethod`` listed before ``@property``,
  ``@classmethod`` or ``@staticmethod`` (or a property ``.setter``/``.getter``/
  ``.deleter``). It must be the innermost decorator, otherwise the class definition
  raises ``AttributeError`` (#279)
* B906: don't flag ``visit_`` methods of libcst visitors (classes inheriting
  from ``libcst``), which have no ``generic_visit`` (#359)
* B045: detect reuse of an enclosing loop's control variable in a nested loop
  in the same scope (#360).
* B046: New check for ``dict.fromkeys()`` called with a mutable value, which is
  shared by every key (#387)
* B005: say in the message that only strings with repeated characters are
  reported, since ``.strip("abc")`` style character sets are fine (#91)
* B047: New check for ``except`` handlers that can never run because an earlier
  handler already catches a builtin parent exception (#349)
* B044: also report asserts on other always-true values, such as a message
  without a condition (``assert "x must be positive"``), non-zero numbers,
  f-strings with literal text, non-empty list/set/dict literals and lambdas
  (#534, #440)
* B031: only treat a bare ``groupby()`` call as ``itertools.groupby`` when the
  module doesn't bind ``groupby`` to something else, such as its own
  ``def groupby`` (#356)
* B025: fix the message running ``except`` and the exception name together
  (``exceptValueError``) and dropping the ``*`` for ``except*`` handlers
* B903: don't flag classes that inherit from another class, like an exception
  or ``dict`` subclass, which a namedtuple can't replace, and fix ``__slot__``
  in the message to ``__slots__`` (#63)
* B950: respect the ``max-doc-length`` option for docstring and comment-only lines,
  as ``pycodestyle``'s ``W505`` does; behavior is unchanged when it is not set (#285)
* B902: treat ``abc.abstractclassmethod`` and ``abc.abstractstaticmethod`` like
  ``classmethod`` and ``staticmethod`` instead of expecting ``self`` (#33)
* B909: also check loops over ``d.keys()``, ``d.values()`` and ``d.items()``,
  which are views of ``d``, so ``for k in d.keys(): d.pop(k)`` is reported like
  ``for k in d: d.pop(k)``
* B012: don't flag ``break`` or ``continue`` in an ``async for`` loop inside a
  ``finally`` block, as for ``for`` and ``while`` loops
* B018: also report generator expressions and lambdas used as statements. A
  statement like ``(print(x) for x in items)`` never runs its body, and a bare
  ``lambda x: True`` is usually an assignment that lost its target (#452)
* B018: also report ``map()``, ``filter()``, ``reversed()``, ``zip()`` and
  ``enumerate()`` calls used as statements. They return lazy iterators, so
  ``map(print, items)`` on its own line never calls ``print`` (#452)
* B909: also check mutations in ``if`` conditions and ``elif``/``else``
  branches inside loops (#606)
* B042: don't treat a class named like an exception as one when its only base is
  ``object``, as in ``class ParsedException(object)`` (#538)
* B911: only treat a bare ``batched()`` call as ``itertools.batched`` when the
  module doesn't bind ``batched`` to something else, such as its own
  ``def batched``, the same way B031 handles ``groupby()``

26.9.30
~~~~~~~

* B008: resolve direct module-level imports and aliases when matching
  ``extend-immutable-calls`` (#252)
* B015: allow comparisons inside pytest/unittest exception and warning assertion
  context managers, where an overloaded comparison may intentionally raise (#462).
* B020: stop flagging names bound inside nested destructuring patterns, like
  ``series`` in ``for i, (ax, (series, name)) in enumerate(zip(axs, series))``;
  the loop rebinds the top-level targets, not those names (#521)
* Add Python 3.15 support / CI
* B913: fix crash on ``{**d for d in ...}`` dict unpacking in comprehensions, new in Python 3.15; B035 no longer mistakes the unpacked expression for a static key
* B018: also report unary and arithmetic operations used as statements, such as a
  ``+c * d`` continuation line that lost its parentheses (#452)
* B042: don't treat a class named like an exception as one when its only bases are
  parameterized generics such as ``ContextManager[T]``; a generic base named like an
  exception, such as ``MyError[int]``, now counts (#538)

26.9.9
~~~~~~

* B044: New check for `assert <generator_expression>`, which is always true (#534)
* B031: allow reusing a group after assigning ``list(group)`` or ``tuple(group)``
  back to the same name (#395)
* B028: report ``warnings.warn`` calls that pass an explicitly empty
  ``skip_file_prefixes`` tuple (#510)
* B019: also flag `async_lru.alru_cache` and check cache decorators on `async def` methods (#488)
* B023: don't flag a function whose every reference is a direct call inside the loop body:
  such a function cannot outlive the iteration it was defined in (#468, #380)
* B020: don't flag `for self.a in self.b`: rebinding an attribute is not rebinding the
  base name, so two different attributes of the same object are two bindings (#248)
* B018: handle also useless calls such as `isinstance(x, int)` without assigning or using the result
* B031: don't count a store-context reference (e.g. an annotation target like `group: T`) as a use of the `groupby` generator,
  and don't treat references in mutually exclusive ``if``/``elif``/``else`` branches as multiple uses while preserving
  warnings when the conditional can run repeatedly (#465)
* B902: don't raise a false positive on a metaclass defined with a dotted base such as `abc.ABCMeta` or `enum.EnumMeta` (#411)
* B913: Add an optional check for unused ``_`` targets in ``zip()`` loops (#545)
* B912: only emit on Python 3.14+ where ``map()`` supports ``strict=`` (#548)
* Recursion errors raised during rules evaluation show a message instead of a raw traceback (#560)

25.11.29
~~~~~~~~

* B043: Add new check to state don't call delattr with constant (#514)
* B042: ignore overloaded init, ignore if str+pickle dunder, improve README

25.10.21
~~~~~~~~

* B042: New check for reminding to call super().__init__ in custom exceptions
* B028: Skip if skip_file_prefixes is used (#503)
* B912: New check for `map()` without an explicit `strict=` parameter. (#516)
* Add python3.14 Support / CI
* Remove python3.9 support / CI
* flake8-bugbear now requires at least Python 3.10, like the next release of flake8

24.12.12
~~~~~~~~

* B012 and B025 now also handle try/except* (#500)
* Skip B028 if warnings.warn is called with ``*args`` or ``**kwargs`` (#501)
* Add B911: itertools.batched without strict= (#502)
* Readme has anchors per check (they do not seem to render on GitHub tho)

24.10.31
~~~~~~~~

* B041: New dictionary same key AND value check (#496)
* B037: Fix typo in error message
* B024: No longer treats assigned class variables as abstract (#471)
* Bump required attrs version to 22.2.0

24.8.19
~~~~~~~

* B910: implement to suggest using Counter() instead of defaultdict(int) (#489)
* B901: Do not trigger with explicit Generator return type (#481)
* B008: add some comments, rename b008_extend_immutable_calls (#476)
* B040: exception with note added not reraised or used (#477)
* B039, Add ``ContextVar`` with mutable literal or function call as default
* B040: Add Exception with added note not reraised. (#474)
* Run tests in Python 3.13
* Type annotated code (#481 + #483)
* Replace hash with unsafe_hash (#486)

24.4.26
~~~~~~~

* B909: Fix false positive affecting containers of mutables (#469)

24.4.21
~~~~~~~

* B950: Add pragma comment to line length ignores (#463)
* B909: Add more cases to detect + more container mutating functions (#460)

24.2.6
~~~~~~

* B902: Remove decorators named validator and root_validator from B902 checks (#459)
* B038: Change B038 to B909 and make it optional (#456)

24.1.17
~~~~~~~

* B038: Restrict rule to mutation functions only (#453)

24.1.16
~~~~~~~

* B036: Fix crash on ``raise`` statements raising something other than
  a bare name (#450)

24.1.15
~~~~~~~

* B038: Add check for mutations of loop iterator (#446)
* B037: Add check for yielding or returning values in __init__() (#442)
* B017: make B017 also apply to BaseException (#439)
* B036: Add check for except BaseException without re-raising (#438)

23.12.2
~~~~~~~

* B018: to detect useless-statements at all levels (#434)
* B018: Add classname to b018 useless-expression output (#433)
* B018: Include tuples in b018 useless-statement check (#432)

23.11.28
~~~~~~~~

* B035: Fix false positive when named expressions are used (#430)

23.11.26
~~~~~~~~

* B035: add check for static keys in dict-comprehension (#426)
* B902: Add exceptions for standard library metaclasses (#415)
* B017: Modify to no longer have a false negative when raises() is imported
  directly from pytest (#424)
* B026: Fix bug where the check was not triggered for calls where the caller
  is an attribute (#420)

23.9.16
~~~~~~~

* add --classmethod-decorators (#405)
* fix name collision for node_stack on python 3.12 (#406)
* Use pypa/build to build the package (#404)

23.7.10
~~~~~~~

* Add B034: re.sub/subn/split must pass flags/count/maxsplit as keyword arguments.
* Fix a crash and several test failures on Python 3.12, all relating to the B907
  check.
* Declare support for Python 3.12.

23.6.5
~~~~~~

* Include tox.ini in MANIFEST.in for sdist. (#389)
* Improve B033 (duplicate set items) (#385)

23.5.9
~~~~~~

* Add B033: Detect duplicate items in sets
* Add B908: Detect assertRauses like contexts only has top level statements that could throw
* Add B028: Allow stacklevel to be explicitly assigned as a positional argument
* Remove more < 3.8 checks / assertions

23.3.23
~~~~~~~~~~

* flake8-bugbear is now >= 3.8.1 project like flake8>=6.0.0
  * This has allowed some more modern AST usage cleanup and less CI running etc.
* B030: Fix crash on certain unusual except handlers (e.g. ``except a[0].b:``)
* Add B033: Check for duplicate items in sets.

23.3.12
~~~~~~~~

* B950: now ignores 'noqa' and 'type: ignore' comments.
* B005: Do not flag when using the ``strip()`` method on an imported module.
* B030: Allow calls and starred expressions in except handlers.

23.2.13
~~~~~~~~

* B906: Add ``visit_Bytes``, ``visit_Num`` and ``visit_Str`` to the list of ``visit_*``
  functions that are ignored by the B906 check. The ``ast.Bytes``, ``ast.Num`` and
  ``ast.Str`` nodes are all deprecated, but may still be used by some codebases in
  order to maintain backwards compatibility with Python 3.7.
* B016: Warn when raising f-strings.
* Add B028: Check for an explicit stacklevel keyword argument on the warn method from the warnings module.
* Add B029: Check when trying to use ``except`` with an empty tuple i.e. ``except ():``.
* Add B030: Check that except handlers only use exception classes or tuples of exception classes.
  Fixes crash on some rare except handlers.
* Add B031: Check that ``itertools.groupby()`` is not used multiple times.
* Add B032: Check for possible unintentional type annotations instead of assignments.

23.1.20
~~~~~~~~~

* B024: now ignores classes without any methods. (#336)
* B017: Don't warn when ``pytest.raises()`` has a ``match`` argument. (#334)
* B906: Ignore ``visit_`` functions with a ``_fields`` attribute that can't contain ast.AST subnodes. (#330)

23.1.17
~~~~~~~~~

* Rename B028 to B907, making it optional/opinionated.

23.1.14
~~~~~~~~~

* Add B906: ``visit_`` function with no further calls to a ``visit`` function. (#313)
* Add B028: Suggest ``!r`` when formatted value in f-string is surrounded by quotes. (#319)

22.12.6
~~~~~~~~~

* Add B905: `zip()` without an explicit `strict=` parameter. (#314)
* B027: ignore @overload when typing is imported with other names (#309)

22.10.27
~~~~~~~~~

* B027: Ignore @overload decorator (#306)
* B023: Also fix map (#305)
* B023: Avoid false alarms with filter, reduce, key= and return. Added tests for functools (#303)

22.10.25
~~~~~~~~~

* Make B015 and B018 messages slightly more polite (#298)
* Add B027: Empty method in abstract base class with no abstract decorator
* Multiple B024 false positive fixes
* Move CI to use `tox` (#294)
* Move to using PEP621 / `pyproject.toml` package (#291)
* Tested in 3.11

22.9.23
~~~~~~~~~~

* Add B026: find argument unpacking after keyword argument (#287)
* Move to setup.cfg like flake8 (#288)

22.9.11
~~~~~~~~~~

* Add B025: find duplicate except clauses (#284)

22.8.23
~~~~~~~~~~

* Add B024 error code to message for B024 (#276)

22.8.22
~~~~~~~~~~

* Add B024: abstract base class with no abstract methods (#273)


22.7.1
~~~~~~~~~~

* Implement late-binding loop check (#265)

  * `late-binding closures are a classic gotcha <https://docs.python-guide.org/writing/gotchas/#late-binding-closures>`__.

22.6.22
~~~~~~~~~~

* Don't crash when select / extend_select are None (#261)
* Ignore lambda arguments for B020 (#259)
* Fix missing space typos in B021, B022 error messages (#257)


22.4.25
~~~~~~~~~~

* Ignore black formatting for b013 test case (#251)
* B010 Fix lambda flase positive (#246)
* B008 Fix edge case with lambda functions (#243)

22.3.23
~~~~~~~~~~

* B006 and B008: Detect function calls at any level of the default expression (#239)
* B020: Fix comprehension false postives (#238)
* Tweak B019 desc (#237)

22.3.20
~~~~~~~~~~

* B022: No arguments passed to contextlib.suppress (#231)
* B021: f-string used as docstring. (#230)
* B020: ensure loop control variable doesn't overrides iterable it iterates (#220)
* B019: check to find cache decorators on class methods (#218)
* Fix crash on long empty string (#223)

22.1.11
~~~~~~~~~~

* B018: Ignore JoinedStr (#216)
* Build universal Python 3 wheels (#214)
* B950: Add same special cases as E501 (#213)

21.11.29
~~~~~~~~~~

* B018: Disable strings from check for now (#209)

21.11.28
~~~~~~~~~~

* B904: ensure the raise is in the same context with the except (#191)
* Add Option to extend the list of immutable calls (#204)
* Update B014: ``binascii.Error`` is now treated as a subclass of ``ValueError`` (#206)
* add simple pre-commit config (#205)
* Test with 3.10 official
* Add B018 check to find useless declarations (#196, #202)

21.9.2
~~~~~~~~~~

* Fix crash on call in except statement in _to_name_str (#187)
* Update B006: list, dictionary, and set comprehensions are now also disallowed (#186)

21.9.1
~~~~~~

* Update B008: Whitelist more immutable function calls (#173)
* Remove Python Compatibility Warnings (#182)
* Add B904: check for ``raise`` without ``from`` in an ``except`` clause (#181)
* Add Python 3.10 tests to ensure we pass (#183)

21.4.3
~~~~~~

* Verify the element in item_context.args is of type ast.Name for b017

21.4.2
~~~~~~

* Add another hasattr() check to b017 visit for .func

21.4.1
~~~~~~

* Add B017: check for gotta-catch-em-all assertRaises(Exception)

21.3.2
~~~~~~

* Fix crash on tuple expansion in try/except block (#161)

21.3.1
~~~~~~

* Fix grammar in B015 (#150)
* Make sure float infinity/NaN does not trigger B008 (#155)
* Handle positional-only args in class methods (#158)

20.11.1
~~~~~~~~~~~~

* Support exception aliases properly in B014 (#129)
* Add B015: Pointless comparison (#130)
* Remove check for # noqa comments (#134)
* Ignore exception classes which are not types (#135)
* Introduce B016 to check for raising a literal. (#141)
* Exclude types.MappingProxyType() from B008. (#144)

20.1.4
~~~~~~

* Ignore keywords for B009/B010

20.1.3
~~~~~~

* Silence B009/B010 for non-identifiers
* State an ignore might be needed for optional B9x checks

20.1.2
~~~~~~

* Fix error on attributes-of-attributes in `except (...):` clauses

20.1.1
~~~~~~

* Allow continue/break within loops in finally clauses for B012
* For B001, also check for ``except ():``
* Introduce B013 and B014 to check tuples in ``except (..., ):`` statements

20.1.0
~~~~~~

* Warn about continue/return/break in finally block (#100)
* Removed a colon from the descriptive message in B008. (#96)

19.8.0
~~~~~~

* Fix .travis.yml syntax + add Python 3.8 + nightly tests
* Fix `black` formatting + enforce via CI
* Make B901 not apply to __await__ methods

19.3.0
~~~~~~

* allow 'mcs' for metaclass classmethod first arg (PyCharm default)
* Introduce B011
* Introduce B009 and B010
* Exclude immutable calls like tuple() and frozenset() from B008
* For B902, the first argument for metaclass class methods can be
  "mcs", matching the name preferred by PyCharm.

18.8.0
~~~~~~

* black format all .py files
* Examine kw-only args for mutable defaults
* Test for Python 3.7

18.2.0
~~~~~~

* packaging fixes


17.12.0
~~~~~~~

* graduated to Production/Stable in trove classifiers

* introduced B008

17.4.0
~~~~~~

* bugfix: Also check async functions for B006 + B902

17.3.0
~~~~~~

* introduced B903 (patch contributed by Martijn Pieters)

* bugfix: B902 now enforces `cls` for instance methods on metaclasses
  and `metacls` for class methods on metaclasses

17.2.0
~~~~~~

* introduced B902

* bugfix: opinionated warnings no longer invisible in Syntastic

* bugfix: opinionated warnings stay visible when --select on the
  command-line is used with full three-digit error codes

16.12.2
~~~~~~~

* bugfix: opinionated warnings no longer get enabled when user specifies
  ``ignore =`` in the configuration.  Now they require explicit
  selection as documented above also in this case.

16.12.1
~~~~~~~

* bugfix: B007 no longer crashes on tuple unpacking in for-loops

16.12.0
~~~~~~~

* introduced B007

* bugfix: remove an extra colon in error formatting that was making Bugbear
  errors invisible in Syntastic

* marked as "Beta" in trove classifiers, it's been used in production
  for 8+ months

16.11.1
~~~~~~~

* introduced B005

* introduced B006

* introduced B950

16.11.0
~~~~~~~

* bugfix: don't raise false positives in B901 on closures within
  generators

* gracefully fail on Python 2 in setup.py

16.10.0
~~~~~~~

* introduced B004

* introduced B901, thanks Markus!

* update ``flake8`` constraint to at least 3.0.0

16.9.0
~~~~~~

* introduced B003

16.7.1
~~~~~~

* bugfix: don't omit message code in B306's warning

* change dependency on ``pep8`` to dependency on ``pycodestyle``, update
  ``flake8`` constraint to at least 2.6.2

16.7.0
~~~~~~

* introduced B306

16.6.1
~~~~~~

* bugfix: don't crash on files with tuple unpacking in class bodies

16.6.0
~~~~~~

* introduced B002, B301, B302, B303, B304, and B305

16.4.2
~~~~~~

* packaging herp derp

16.4.1
~~~~~~

* bugfix: include tests in the source package (to make ``setup.py test``
  work for everyone)

* bugfix: explicitly open README.rst in UTF-8 in setup.py for systems
  with other default encodings

16.4.0
~~~~~~

* first published version

* date-versioned


Authors
-------

Glued together by `Łukasz Langa <mailto:lukasz@langa.pl>`_. Multiple
improvements by `Markus Unterwaditzer <mailto:markus@unterwaditzer.net>`_,
`Martijn Pieters <mailto:github.com@zopatista.com>`_,
`Cooper Lees <mailto:me@cooperlees.com>`_, and `Ryan May <mailto:rmay31@gmail.com>`_.
