"""Version stamps: process-wide write counters that move on every write to the game state.

A cached answer kept with ``stamp(...)`` still holds while the stamp is the same. Three kinds of write:

- ``LOUD``: any write not listed below;
- ``WATCHED``: writes to the rules fields a kept read pass compares only if it read them (``read_pass.WATCHED``, ``WATCHED_LOG``);
- ``IGNORED``: writes no kept answer depends on (``plan.MARK_IGNORES``, ``GameState.log``).

Every bump draws the next number of one ``itertools.count``, so a stamp never comes back: a copy, a rebuilt table or another game
in the same process can only make a cached answer miss, never hit stale. A bump comes after the change it reports (a reader never
pairs the new stamp with the old contents).

The state reports its own writes: models subclass ``Tracked`` (assigning a field bumps) and their list/dict/set values are
``TList``/``TDict``/``TSet`` (every mutating method bumps). They compare, print, serialise and dump as plain lists/dicts/sets.
Storing a plain list/dict/set stores a tracking *copy* (``track``): a write to the original afterwards is lost; shadow mode
(``SHADOW``) remembers the originals and ``check_originals`` reports such a write.

Kinds by place: a field registered with ``quiet`` bumps its kind, and so does everything held in it (containers, tuples' members,
and the models in them, which take the kind of their place for their own writes). A container or model held in several places
takes the loudest of them (lower value wins) and never gets quieter again, with one exception: a model built outside any table
(fresh, never placed) bumps ``LOUD`` until its first place, which then sets its kind and that of what it holds (``via``: what a
fresh model's place decides). A ``root`` class (the table) is always LOUD, wherever it is put. A copy (``copy``, ``model_copy``,
pickle) keeps the kinds of what it copies. Building or copying never bumps; putting the result into a table does.
"""
from __future__ import annotations

import itertools
import os
from collections import deque
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, ClassVar, SupportsIndex

from pydantic import BaseModel

LOUD: int = 0
WATCHED: int = 1
IGNORED: int = 2
_ROOT = -1  # a Tracked model's place before its first one (it bumps as if LOUD)

SHADOW: bool = os.environ.get("FYODOR_VERSION_SHADOW") == "1"  # run the old content checks beside the stamps (Task 3)


class Missed(AssertionError):
    """A shadow check found a change the stamp did not see."""


_next = itertools.count(1).__next__
_now: list[int] = [0, 0, 0]  # the current value of each kind


def bump(kind: int = LOUD) -> None:
    """A write of ``kind``: its stamp moves to a number never used before."""
    _now[kind] = _next()


def stamp(*kinds: int) -> tuple[int, ...]:
    """The current values of ``kinds``."""
    return tuple(_now[k] for k in kinds)


# -- shadow mode: writes to an original after its tracking copy was stored --

_ORIGINALS_MAX = 4096
_originals: deque[tuple[Any, Any]] = deque()  # (original, its contents when copied: a shallow copy); filled only in SHADOW


def _remember(original: Any) -> None:
    if len(_originals) >= _ORIGINALS_MAX:
        _check(_originals.popleft())
    _originals.append((original, original.copy()))


def _check(pair: tuple[Any, Any]) -> None:
    original, then = pair
    if original != then:
        raise Missed(f"a {type(original).__name__} was changed after a tracking copy of it was stored (the change is lost): "
                     f"copied {repr(then)[:200]}, now {repr(original)[:200]}")


def check_originals() -> None:
    """Shadow mode: raise ``Missed`` if a plain list/dict/set copied into the state (the last ``_ORIGINALS_MAX``) was changed
    since (a write that went to the original, not to the state: ``lst = []; m.xs = lst; lst.append(1)``)."""
    for pair in _originals:
        _check(pair)


def forget_originals() -> None:
    _originals.clear()


# -- the containers --

_list_new, _list_init, _list_append, _list_extend, _list_insert, _list_setitem = (
    list.__new__, list.__init__, list.append, list.extend, list.insert, list.__setitem__)
_dict_new, _dict_init, _dict_setitem, _dict_update = dict.__new__, dict.__init__, dict.__setitem__, dict.update
_set_new, _set_init = set.__new__, set.__init__


def _restore_list(data: list[Any], kind: int) -> TList:
    """Unpickling and copies: the container as it was (``data`` already tracks), no bump, one call per container."""
    t = _list_new(TList)
    t.kind, t.via = kind, 0
    _list_init(t, data)
    return t


def _restore_dict(data: dict[Any, Any], kind: int) -> TDict:
    t = _dict_new(TDict)
    t.kind, t.via = kind, 0
    _dict_init(t, data)
    return t


def _restore_set(data: set[Any], kind: int) -> TSet:
    t = _set_new(TSet)
    t.kind, t.via = kind, 0
    _set_init(t, data)
    return t


class TList(list[Any]):
    """A list that bumps ``kind`` after every change and tracks what it stores. Built directly (``TList(...)``): LOUD, its
    contents tracked; ``track`` gives it the kind of its place."""
    __slots__ = ("kind", "via")
    kind: int  # the kind its changes bump
    via: int  # (see ``_claim``)

    def __init__(self, data: Iterable[Any] = (), /) -> None:
        try:
            kind = self.kind
        except AttributeError:  # a new one
            self.kind, self.via = LOUD, 0
            _list_init(self, _items(data, LOUD, 0))
            return
        try:  # (``t.__init__(...)`` on one in use: a change like any other)
            _list_init(self, _items(data, kind, self.via))
        finally:
            _now[kind] = _next()

    def __reduce_ex__(self, protocol: SupportsIndex) -> Any:
        return _restore_list, (list(self), self.kind)

    def append(self, x: Any) -> None:
        if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
            x = _claim(x, self.kind, self.via)
        _list_append(self, x)
        _now[self.kind] = _next()

    def extend(self, values: Iterable[Any]) -> None:
        _list_extend(self, _items(values, self.kind, self.via))
        _now[self.kind] = _next()

    def __iadd__(self, values: Iterable[Any]) -> TList:  # type: ignore[misc]
        self.extend(values)
        return self

    def __imul__(self, n: SupportsIndex) -> TList:
        list.__imul__(self, n)
        _now[self.kind] = _next()
        return self

    def insert(self, index: SupportsIndex, x: Any) -> None:
        if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
            x = _claim(x, self.kind, self.via)
        _list_insert(self, index, x)
        _now[self.kind] = _next()

    def __setitem__(self, index: Any, x: Any) -> None:
        if type(index) is slice:
            x = _items(x, self.kind, self.via)
        elif x.__class__ not in _LEAVES and isinstance(x, _DEEP):
            x = _claim(x, self.kind, self.via)
        _list_setitem(self, index, x)
        _now[self.kind] = _next()

    def __delitem__(self, index: Any) -> None:
        list.__delitem__(self, index)
        _now[self.kind] = _next()

    def pop(self, index: SupportsIndex = -1) -> Any:
        x = list.pop(self, index)
        _now[self.kind] = _next()
        return x

    def remove(self, x: Any) -> None:
        list.remove(self, x)
        _now[self.kind] = _next()

    def clear(self) -> None:
        if self:
            list.clear(self)
            _now[self.kind] = _next()

    def sort(self, *, key: Any = None, reverse: bool = False) -> None:
        try:  # (a key or a comparison that raises leaves the list part sorted)
            list.sort(self, key=key, reverse=reverse)
        finally:
            _now[self.kind] = _next()

    def reverse(self) -> None:
        list.reverse(self)
        _now[self.kind] = _next()


class TDict(dict[Any, Any]):
    """A dict that bumps ``kind`` after every change and tracks the values it stores. Built directly: LOUD, values tracked."""
    __slots__ = ("kind", "via")
    kind: int  # the kind its changes bump
    via: int  # (see ``_claim``)

    def __init__(self, data: Any = (), /, **kwargs: Any) -> None:
        try:
            kind = self.kind
        except AttributeError:  # a new one
            self.kind, self.via = LOUD, 0
            _dict_init(self, _values(dict(data, **kwargs), LOUD, 0))
            return
        try:  # (dict.__init__ on one in use adds to it, like ``update``)
            _dict_update(self, _values(dict(data, **kwargs), kind, self.via))
        finally:
            _now[kind] = _next()

    @classmethod
    def fromkeys(cls, keys: Iterable[Any], value: Any = None, /) -> TDict:
        """Built like ``TDict(...)``: LOUD, no bump (each key gets its own tracking copy of a list/dict/set ``value``)."""
        return cls(dict.fromkeys(keys, value))

    def __reduce_ex__(self, protocol: SupportsIndex) -> Any:
        return _restore_dict, (dict(self), self.kind)

    def __setitem__(self, key: Any, x: Any) -> None:
        if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
            x = _claim(x, self.kind, self.via)
        _dict_setitem(self, key, x)
        _now[self.kind] = _next()

    def __delitem__(self, key: Any) -> None:
        dict.__delitem__(self, key)
        _now[self.kind] = _next()

    def update(self, *args: Any, **kwargs: Any) -> None:
        _dict_update(self, _values(dict(*args, **kwargs), self.kind, self.via))
        _now[self.kind] = _next()

    def __ior__(self, other: Any) -> TDict:  # type: ignore[misc]
        self.update(other)
        return self

    def setdefault(self, key: Any, default: Any = None) -> Any:
        """A read when ``key`` is there (no bump); else stores the tracked ``default`` and returns it."""
        if key in self:
            return dict.__getitem__(self, key)
        if default.__class__ not in _LEAVES and isinstance(default, _DEEP):
            default = _claim(default, self.kind, self.via)
        _dict_setitem(self, key, default)
        _now[self.kind] = _next()
        return default

    def pop(self, key: Any, *default: Any) -> Any:
        if key in self:
            x = dict.pop(self, key)
            _now[self.kind] = _next()
            return x
        return dict.pop(self, key, *default)

    def popitem(self) -> tuple[Any, Any]:
        item = dict.popitem(self)
        _now[self.kind] = _next()
        return item

    def clear(self) -> None:
        if self:
            dict.clear(self)
            _now[self.kind] = _next()


class TSet(set[Any]):
    """A set that bumps ``kind`` after every change (its elements are hashable: nothing in it to track). Built directly: LOUD."""
    __slots__ = ("kind", "via")
    kind: int  # the kind its changes bump
    via: int  # (see ``_claim``)

    def __init__(self, data: Iterable[Any] = (), /) -> None:
        try:
            kind = self.kind
        except AttributeError:  # a new one
            self.kind, self.via = LOUD, 0
            _set_init(self, data)
            return
        try:
            _set_init(self, data)
        finally:
            _now[kind] = _next()

    def __repr__(self) -> str:  # a plain set's text: ``{1, 2}``, ``set()``
        return "{" + ", ".join(map(repr, self)) + "}" if self else "set()"

    def __reduce_ex__(self, protocol: SupportsIndex) -> Any:
        return _restore_set, (set(self), self.kind)

    def add(self, x: Any) -> None:
        set.add(self, x)
        _now[self.kind] = _next()

    def discard(self, x: Any) -> None:
        if x in self:
            set.discard(self, x)
            _now[self.kind] = _next()

    def remove(self, x: Any) -> None:
        set.remove(self, x)
        _now[self.kind] = _next()

    def pop(self) -> Any:
        x = set.pop(self)
        _now[self.kind] = _next()
        return x

    def clear(self) -> None:
        if self:
            set.clear(self)
            _now[self.kind] = _next()

    # (the bulk changes read iterables, hash and compare: they can raise midway, after part of the change)
    def update(self, *others: Iterable[Any]) -> None:
        try:
            set.update(self, *others)
        finally:
            _now[self.kind] = _next()

    def difference_update(self, *others: Iterable[Any]) -> None:
        try:
            set.difference_update(self, *others)
        finally:
            _now[self.kind] = _next()

    def intersection_update(self, *others: Iterable[Any]) -> None:
        try:
            set.intersection_update(self, *others)
        finally:
            _now[self.kind] = _next()

    def symmetric_difference_update(self, other: Iterable[Any]) -> None:
        try:
            set.symmetric_difference_update(self, other)
        finally:
            _now[self.kind] = _next()

    def __ior__(self, other: Any) -> Any:  # type: ignore[misc]
        try:
            return set.__ior__(self, other)
        finally:
            _now[self.kind] = _next()

    def __iand__(self, other: Any) -> Any:  # type: ignore[misc]
        try:
            return set.__iand__(self, other)
        finally:
            _now[self.kind] = _next()

    def __isub__(self, other: Any) -> Any:  # type: ignore[misc]
        try:
            return set.__isub__(self, other)
        finally:
            _now[self.kind] = _next()

    def __ixor__(self, other: Any) -> Any:  # type: ignore[misc]
        try:
            return set.__ixor__(self, other)
        finally:
            _now[self.kind] = _next()


# -- models --

_base_setattr = BaseModel.__setattr__


class Tracked(BaseModel):
    """A game-state model: assigning (or deleting) a field bumps its kind (``quiet``, else LOUD, or its own place's kind if
    quieter) after the write and stores the value tracked; building it (``__init__``, ``model_validate``, ``model_construct``) or
    copying it bumps nothing. Private attributes (``_name``) never bump. A subclass that defines ``model_post_init`` calls
    ``super().model_post_init(context)``."""
    __slots__ = ("_vk", "_vvia")  # its place's kind (_ROOT: never placed) and ``via`` (see ``_claim``); never saved, never compared
    _vquiet: ClassVar[dict[str, int]] = {}  # field -> WATCHED/IGNORED (``quiet``)
    _vroot: ClassVar[bool] = False  # (``root``)
    if TYPE_CHECKING:  # (the slots: not pydantic private attributes)
        _vk: int
        _vvia: int

    def model_post_init(self, context: Any, /) -> None:
        cls = type(self)
        names = cls.__dict__.get("_vnames")
        if names is None:
            names = _container_fields(cls)
        if cls._vroot:
            object.__setattr__(self, "_vk", LOUD)
            object.__setattr__(self, "_vvia", 0)
            me = 0
        else:
            object.__setattr__(self, "_vk", _ROOT)
            object.__setattr__(self, "_vvia", 0)
            me = id(self)
        if names:
            quiet, fields = cls._vquiet, self.__dict__
            for name in names:
                x = fields.get(name)
                if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
                    fields[name] = _claim(x, quiet.get(name, LOUD), me)

    def __setattr__(self, name: str, value: Any) -> None:
        if name[0] == "_":
            _base_setattr(self, name, value)
            return
        kind = type(self)._vquiet.get(name, LOUD)
        try:
            place = self._vk
        except AttributeError:  # (as ``_place``)
            place = _place(self)
        if place > kind:
            kind = place
        if value.__class__ not in _LEAVES and isinstance(value, _DEEP):
            value = _claim(value, kind, id(self) if place < 0 else self._vvia)
        _base_setattr(self, name, value)
        _now[kind] = _next()

    def __delattr__(self, name: str) -> None:
        BaseModel.__delattr__(self, name)
        if name[0] != "_":
            kind = type(self)._vquiet.get(name, LOUD)
            place = _place(self)
            _now[place if place > kind else kind] = _next()

    def __copy__(self) -> Any:
        return _copied(self, BaseModel.__copy__(self))

    def __deepcopy__(self, memo: dict[int, Any] | None = None) -> Any:
        return _copied(self, BaseModel.__deepcopy__(self, memo))

    def __getstate__(self) -> dict[Any, Any]:
        state = BaseModel.__getstate__(self)
        state["_vk"] = _place(self)
        return state

    def __setstate__(self, state: dict[Any, Any]) -> None:
        BaseModel.__setstate__(self, state)
        object.__setattr__(self, "_vk", state.get("_vk", _ROOT))
        object.__setattr__(self, "_vvia", 0)

    def model_copy(self, *, update: dict[str, Any] | None = None, deep: bool = False) -> Any:  # type: ignore[override]
        """Pydantic's, with the ``update`` values tracked (pydantic writes them straight into ``__dict__``)."""
        copied = BaseModel.model_copy(self, update=update, deep=deep)
        if update:
            quiet, place, fields = type(self)._vquiet, _place(copied), copied.__dict__
            for name in update:
                x = fields.get(name)
                if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
                    kind = quiet.get(name, LOUD)
                    fields[name] = _claim(x, place if place > kind else kind, id(copied) if place < 0 else 0)
        return copied


def _copied(src: Tracked, copied: Any) -> Any:
    """A copy keeps its source's place (and its containers their kinds: ``__reduce_ex__``); it settles (``via`` 0)."""
    object.__setattr__(copied, "_vk", _place(src))
    object.__setattr__(copied, "_vvia", 0)
    return copied


def _place(m: Tracked) -> int:
    try:
        return m._vk
    except AttributeError:  # (built without ``model_post_init``: treated as never placed, a root as LOUD)
        return LOUD if type(m)._vroot else _ROOT


def quiet(cls: type[Tracked], names: Iterable[str], kind: int) -> None:
    """Writes to these fields of ``cls`` bump ``kind`` (WATCHED or IGNORED). A subclass follows its parent's table until
    ``quiet`` is called on the subclass itself, which copies the table as it is then."""
    names = list(names)
    unknown = [n for n in names if n not in cls.model_fields]
    if unknown:
        raise ValueError(f"{cls.__name__} has no fields {unknown}")
    table = dict(cls._vquiet)
    table.update(dict.fromkeys(names, kind))
    type.__setattr__(cls, "_vquiet", table)


def root(cls: type[Tracked]) -> type[Tracked]:
    """Instances of ``cls`` (the table) are LOUD and settled from birth: putting one anywhere, even in a quiet place, makes
    nothing in it quieter (what it holds through its LOUD fields stays LOUD)."""
    type.__setattr__(cls, "_vroot", True)
    return cls


_LEAF_ANNOTATIONS = {int, str, bool, float, bytes, type(None)}


def _container_fields(cls: type[Tracked]) -> tuple[str, ...]:
    """The fields of ``cls`` that may hold something to track: all but those annotated with plain values only (``int``,
    ``str | None``, a ``Literal``, an enum). Worked out once per class."""
    import enum
    import typing

    def leaf(annotation: Any) -> bool:
        if annotation in _LEAF_ANNOTATIONS or (isinstance(annotation, type) and issubclass(annotation, enum.Enum)):
            return True
        origin = typing.get_origin(annotation)
        if origin is typing.Literal:
            return True
        if origin is typing.Union or (origin is not None and origin.__class__.__name__ == "UnionType"):
            return all(leaf(a) for a in typing.get_args(annotation))
        return False

    names = tuple(name for name, field in cls.model_fields.items() if not leaf(field.annotation))
    type.__setattr__(cls, "_vnames", names)
    return names


# -- tracking --

_DEEP = (list, dict, set, tuple, Tracked)  # the values to track (anything else is stored as is)
_TRACKING = (TList, TDict, TSet)
_LEAVES: set[type] = {int, str, bool, float, type(None), frozenset, bytes}  # known types with nothing to track
_copying: set[int] = set()  # the plain containers being copied (one that holds itself is refused)


def _needs(values: Any) -> bool:
    """Some of ``values`` (a list, a tuple or a dict's values) must be tracked: a scan of their types, at C speed for long ones."""
    if len(values) < 8:
        for x in values:  # noqa: SIM110 (a plain loop: no generator for the short ones)
            if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
                return True
        return False
    for t in set(map(type, values)):
        if t not in _LEAVES:
            if issubclass(t, _DEEP):
                return True
            _LEAVES.add(t)
    return False


def _items(values: Iterable[Any], kind: int, via: int) -> list[Any]:
    values = values if type(values) is list else list(values)
    if not _needs(values):
        return values
    return [_claim(x, kind, via) if x.__class__ not in _LEAVES and isinstance(x, _DEEP) else x for x in values]


def _values(new: dict[Any, Any], kind: int, via: int) -> dict[Any, Any]:
    """``new`` (a fresh plain dict) with its values tracked."""
    if new and _needs(new.values()):
        for key, x in new.items():
            if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
                _dict_setitem(new, key, _claim(x, kind, via))
    return new


def track(value: Any, kind: int) -> Any:
    """``value`` tracked as held in a place of ``kind``, without a bump. A plain list/dict/set can't change type in place: the
    result is a tracking *copy* (recursively, through dict values, list items and tuples' members: a tuple holding something to
    track is rebuilt) that the caller stores instead. A tracking container or a ``Tracked`` model is returned as is, made louder if
    ``kind`` is louder (with what it holds). Other list/dict/set types (``defaultdict``, ``Counter``, ...) raise TypeError; a
    container that holds itself raises ValueError. Anything else is returned as is."""
    if value.__class__ not in _LEAVES and isinstance(value, _DEEP):
        return _claim(value, kind, 0)
    return value


def _claim(x: Any, kind: int, via: int, old: int = 0) -> Any:
    """``x`` (a list/dict/set/tuple or a Tracked model) now held in a place of ``kind``: the tracking value to store.

    ``via``: the id of the fresh model (never placed) the place belongs to, through which the place's kind is still provisional;
    0: settled. When that model gets its first place (``old`` = its id), whatever is held only through it (``via == old``) takes
    its kind from the new place, even if quieter. Held anywhere else as well: ``via`` settles to 0 and kinds only ever get louder.
    (An id, not a reference: nothing is kept alive or pickled. Copies and unpickled values start settled.)
    """
    cls = x.__class__
    if cls is list:  # the common case: a fresh plain list (validation, an assignment)
        t = _list_new(TList)
        t.kind, t.via = kind, via
        _list_init(t, x)
        if SHADOW:
            _remember(x)
        if t and _needs(t):
            _copy_down(x, t)
        return t
    if cls is dict:
        d = _dict_new(TDict)
        d.kind, d.via = kind, via
        _dict_init(d, x)
        if SHADOW:
            _remember(x)
        if d and _needs(d.values()):
            _copy_down(x, d)
        return d
    if cls is TList or cls is TDict or cls is TSet:
        if old and x.via == old:
            x.kind, x.via = kind, via
            _down(x, old)
            return x
        if x.via and x.via != via:
            _settle(x, x.via)
        if kind < x.kind:
            x.kind = kind
            _down(x, 0)
        return x
    if cls is tuple:
        if not _needs(x):
            return x
        members = [_claim(e, kind, via, old) if e.__class__ not in _LEAVES and isinstance(e, _DEEP) else e for e in x]
        return x if all(a is b for a, b in zip(members, x, strict=True)) else tuple(members)
    if cls is set:
        s = _set_new(TSet)
        s.kind, s.via = kind, via
        _set_init(s, x)
        if SHADOW:
            _remember(x)
        return s
    if isinstance(x, Tracked):
        place = _place(x)
        if place < 0 or (old and x._vvia == old):  # its first place (or the first of the fresh model holding it)
            object.__setattr__(x, "_vk", kind)
            object.__setattr__(x, "_vvia", via)
            _down(x, id(x) if place < 0 else old)
            return x
        if x._vvia and x._vvia != via:
            _settle(x, x._vvia)
        if kind < place:
            object.__setattr__(x, "_vk", kind)
            _down(x, 0)
        return x
    if isinstance(x, tuple) and not _needs(x):  # (a named tuple of plain values)
        return x
    raise TypeError(f"a {cls.__name__} can't be tracked: store a plain list, dict, set or tuple")


def _copy_down(original: Any, t: Any) -> None:
    key = id(original)
    if key in _copying:
        raise ValueError(f"a {type(original).__name__} that holds itself can't be tracked")
    _copying.add(key)
    try:
        _down(t, 0)
    finally:
        _copying.discard(key)


def _down(x: Any, old: int) -> None:
    """Claims what ``x`` holds with ``x``'s kind (a model: per field) and ``via``; ``old`` as in ``_claim``."""
    if isinstance(x, TList):
        if _needs(x):
            kind, via = x.kind, x.via
            for i, e in enumerate(x):
                if e.__class__ is list:  # (``_claim``'s first case, inline: the many short lists of a validated table)
                    t = _list_new(TList)
                    t.kind, t.via = kind, via
                    _list_init(t, e)
                    if SHADOW:
                        _remember(e)
                    if t and _needs(t):
                        _copy_down(e, t)
                    _list_setitem(x, i, t)
                elif e.__class__ not in _LEAVES and isinstance(e, _DEEP):
                    t = _claim(e, kind, via, old)
                    if t is not e:
                        _list_setitem(x, i, t)
    elif isinstance(x, TDict):
        if _needs(x.values()):
            kind, via = x.kind, x.via
            for key, e in x.items():
                if e.__class__ is list:  # (as above)
                    t = _list_new(TList)
                    t.kind, t.via = kind, via
                    _list_init(t, e)
                    if SHADOW:
                        _remember(e)
                    if t and _needs(t):
                        _copy_down(e, t)
                    _dict_setitem(x, key, t)
                elif e.__class__ not in _LEAVES and isinstance(e, _DEEP):
                    t = _claim(e, kind, via, old)
                    if t is not e:
                        _dict_setitem(x, key, t)
    elif isinstance(x, Tracked):
        place, via, quiet, fields = x._vk, x._vvia, type(x)._vquiet, x.__dict__
        for name, e in fields.items():
            if e.__class__ not in _LEAVES and isinstance(e, _DEEP):
                kind = quiet.get(name, LOUD)
                t = _claim(e, place if place > kind else kind, via, old)
                if t is not e:
                    fields[name] = t


def _settle(x: Any, via: int) -> None:
    """``x`` is held somewhere besides the fresh model ``via``: it, and what it holds only through it, stop following that model."""
    if isinstance(x, _TRACKING):
        x.via = 0
        values: Iterable[Any] = x.values() if isinstance(x, TDict) else x
    elif isinstance(x, Tracked):
        object.__setattr__(x, "_vvia", 0)
        values = x.__dict__.values()
    elif isinstance(x, tuple):
        values = x
    else:
        return
    for e in values:
        if isinstance(e, tuple) or (isinstance(e, (_TRACKING, Tracked)) and
                                    (e._vvia if isinstance(e, Tracked) else e.via) == via):
            _settle(e, via)
