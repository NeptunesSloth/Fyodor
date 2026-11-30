"""Version stamps: process-wide write counters that move on every write to the game state.

A cached answer kept with ``stamp(...)`` still holds while the stamp is the same. Three kinds of write:

- ``LOUD``: any write not listed below;
- ``WATCHED``: writes to the rules fields a kept read pass compares only if it read them (``read_pass.WATCHED``, ``WATCHED_LOG``);
- ``IGNORED``: writes no kept answer depends on (``plan.MARK_IGNORES``, ``GameState.log``).

Every bump draws the next number of one ``itertools.count``, so a stamp never comes back: a copy, a rebuilt table or another game
in the same process can only make a cached answer miss, never hit stale.

The state reports its own writes: models subclass ``Tracked`` (assigning a field bumps) and their list/dict/set values are
``TList``/``TDict``/``TSet`` (every mutating method bumps). They compare, serialise and dump as plain lists/dicts/sets.

Kinds by place: a field registered with ``quiet`` bumps its kind, and so does everything held in it (containers, and the models in
them, which take the kind of their place for their own writes). A container or model held in several places takes the loudest of
them (lower value wins) and never gets quieter again, with one exception: a model built outside any table (fresh, never placed) bumps
``LOUD`` until its first place, which then sets its kind and that of what it holds (``via``: what a fresh model's place decides). A
copy (``copy``, ``model_copy``, pickle) keeps the kinds of what it copies. Building or copying never bumps; putting the result into
a table does.
"""
from __future__ import annotations

import itertools
import os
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


# -- the containers --

_list_append, _list_extend, _list_insert, _list_setitem = list.append, list.extend, list.insert, list.__setitem__
_dict_setitem, _dict_update = dict.__setitem__, dict.update


def _make(cls: type[Any], data: Any, kind: int, via: int = 0) -> Any:
    """A tracking container of ``cls`` holding ``data`` as is, without a bump.
    (The containers have no ``__init__`` of their own: building one is C-level. One built directly, not through here or ``track``,
    has no ``kind`` and fails on its first change.)"""
    t = cls(data)
    t.kind = kind
    t.via = via
    return t


# pickle, copy and deepcopy rebuild a container as ``cls(plain copy)`` (C-level) and set its slots from one of these shared
# states (C-level when unpickling; pickled once per dump, the memo refers back to it): no Python call per element or container.
_STATES = tuple((None, {"kind": k, "via": 0}) for k in (LOUD, WATCHED, IGNORED))


class TList(list[Any]):
    """A list that bumps ``kind`` on every change and tracks what it stores. Build with ``track``."""
    __slots__ = ("kind", "via")
    kind: int  # the kind its changes bump
    via: int  # (see ``_claim``)

    def __reduce_ex__(self, protocol: SupportsIndex) -> Any:
        return TList, (list(self),), _STATES[self.kind]

    def append(self, x: Any) -> None:
        _now[self.kind] = _next()
        if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
            x = _claim(x, self.kind, self.via)
        _list_append(self, x)

    def extend(self, values: Iterable[Any]) -> None:
        _now[self.kind] = _next()
        _list_extend(self, _items(values, self.kind, self.via))

    def __iadd__(self, values: Iterable[Any]) -> TList:  # type: ignore[misc]
        self.extend(values)
        return self

    def __imul__(self, n: SupportsIndex) -> TList:
        _now[self.kind] = _next()
        list.__imul__(self, n)
        return self

    def insert(self, index: SupportsIndex, x: Any) -> None:
        _now[self.kind] = _next()
        if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
            x = _claim(x, self.kind, self.via)
        _list_insert(self, index, x)

    def __setitem__(self, index: Any, x: Any) -> None:
        _now[self.kind] = _next()
        if type(index) is slice:
            x = _items(x, self.kind, self.via)
        elif x.__class__ not in _LEAVES and isinstance(x, _DEEP):
            x = _claim(x, self.kind, self.via)
        _list_setitem(self, index, x)

    def __delitem__(self, index: Any) -> None:
        _now[self.kind] = _next()
        list.__delitem__(self, index)

    def pop(self, index: SupportsIndex = -1) -> Any:
        x = list.pop(self, index)
        _now[self.kind] = _next()
        return x

    def remove(self, x: Any) -> None:
        list.remove(self, x)
        _now[self.kind] = _next()

    def clear(self) -> None:
        if self:
            _now[self.kind] = _next()
            list.clear(self)

    def sort(self, *, key: Any = None, reverse: bool = False) -> None:
        _now[self.kind] = _next()
        list.sort(self, key=key, reverse=reverse)

    def reverse(self) -> None:
        _now[self.kind] = _next()
        list.reverse(self)


class TDict(dict[Any, Any]):
    """A dict that bumps ``kind`` on every change and tracks the values it stores. Build with ``track``."""
    __slots__ = ("kind", "via")
    kind: int  # the kind its changes bump
    via: int  # (see ``_claim``)

    def __reduce_ex__(self, protocol: SupportsIndex) -> Any:
        return TDict, (dict(self),), _STATES[self.kind]

    def __setitem__(self, key: Any, x: Any) -> None:
        _now[self.kind] = _next()
        if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
            x = _claim(x, self.kind, self.via)
        _dict_setitem(self, key, x)

    def __delitem__(self, key: Any) -> None:
        _now[self.kind] = _next()
        dict.__delitem__(self, key)

    def update(self, *args: Any, **kwargs: Any) -> None:
        _now[self.kind] = _next()
        new = dict(*args, **kwargs)
        if _needs(new.values()):
            k, via = self.kind, self.via
            for key, x in new.items():
                if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
                    _dict_setitem(new, key, _claim(x, k, via))
        _dict_update(self, new)

    def __ior__(self, other: Any) -> TDict:  # type: ignore[misc]
        self.update(other)
        return self

    def setdefault(self, key: Any, default: Any = None) -> Any:
        """A read when ``key`` is there (no bump); else stores the tracked ``default`` and returns it."""
        if key in self:
            return dict.__getitem__(self, key)
        _now[self.kind] = _next()
        if default.__class__ not in _LEAVES and isinstance(default, _DEEP):
            default = _claim(default, self.kind, self.via)
        _dict_setitem(self, key, default)
        return default

    def pop(self, key: Any, *default: Any) -> Any:
        if key in self:
            _now[self.kind] = _next()
        return dict.pop(self, key, *default)

    def popitem(self) -> tuple[Any, Any]:
        item = dict.popitem(self)
        _now[self.kind] = _next()
        return item

    def clear(self) -> None:
        if self:
            _now[self.kind] = _next()
            dict.clear(self)


class TSet(set[Any]):
    """A set that bumps ``kind`` on every change (its elements are hashable: nothing in it to track). Build with ``track``."""
    __slots__ = ("kind", "via")
    kind: int  # the kind its changes bump
    via: int  # (see ``_claim``)

    def __reduce_ex__(self, protocol: SupportsIndex) -> Any:
        return TSet, (set(self),), _STATES[self.kind]

    def add(self, x: Any) -> None:
        _now[self.kind] = _next()
        set.add(self, x)

    def discard(self, x: Any) -> None:
        if x in self:
            _now[self.kind] = _next()
            set.discard(self, x)

    def remove(self, x: Any) -> None:
        set.remove(self, x)
        _now[self.kind] = _next()

    def pop(self) -> Any:
        x = set.pop(self)
        _now[self.kind] = _next()
        return x

    def clear(self) -> None:
        if self:
            _now[self.kind] = _next()
            set.clear(self)

    def update(self, *others: Iterable[Any]) -> None:
        _now[self.kind] = _next()
        set.update(self, *others)

    def difference_update(self, *others: Iterable[Any]) -> None:
        _now[self.kind] = _next()
        set.difference_update(self, *others)

    def intersection_update(self, *others: Iterable[Any]) -> None:
        _now[self.kind] = _next()
        set.intersection_update(self, *others)

    def symmetric_difference_update(self, other: Iterable[Any]) -> None:
        _now[self.kind] = _next()
        set.symmetric_difference_update(self, other)

    def __ior__(self, other: Any) -> Any:  # type: ignore[misc]
        _now[self.kind] = _next()
        return set.__ior__(self, other)

    def __iand__(self, other: Any) -> Any:  # type: ignore[misc]
        _now[self.kind] = _next()
        return set.__iand__(self, other)

    def __isub__(self, other: Any) -> Any:  # type: ignore[misc]
        _now[self.kind] = _next()
        return set.__isub__(self, other)

    def __ixor__(self, other: Any) -> Any:  # type: ignore[misc]
        _now[self.kind] = _next()
        return set.__ixor__(self, other)


# -- models --

_base_setattr = BaseModel.__setattr__


class Tracked(BaseModel):
    """A game-state model: assigning a field bumps its kind (``quiet``, else LOUD, or its own place's kind if quieter) and stores
    the value tracked; building it (``__init__``, ``model_validate``, ``model_construct``) or copying it bumps nothing.
    Private attributes (``_name``) never bump."""
    __slots__ = ("_vk", "_vvia")  # its place's kind (_ROOT: never placed) and ``via`` (see ``_claim``); never saved, never compared
    _vquiet: ClassVar[dict[str, int]] = {}  # field -> WATCHED/IGNORED (``quiet``)
    if TYPE_CHECKING:  # (the slots: not pydantic private attributes)
        _vk: int
        _vvia: int

    def model_post_init(self, context: Any, /) -> None:
        object.__setattr__(self, "_vk", _ROOT)
        object.__setattr__(self, "_vvia", 0)
        quiet, me, fields = type(self)._vquiet, id(self), self.__dict__
        for name, x in fields.items():
            if x.__class__ not in _LEAVES and isinstance(x, _DEEP):
                fields[name] = _claim(x, quiet.get(name, LOUD), me)

    def __setattr__(self, name: str, value: Any) -> None:
        if name[0] != "_":
            kind = type(self)._vquiet.get(name, LOUD)
            try:
                place = self._vk
            except AttributeError:  # (as ``_place``)
                place = _ROOT
            if place > kind:
                kind = place
            _now[kind] = _next()
            if value.__class__ not in _LEAVES and isinstance(value, _DEEP):
                value = _claim(value, kind, id(self) if place < 0 else self._vvia)
        _base_setattr(self, name, value)

    def __delattr__(self, name: str) -> None:
        if name[0] != "_":
            _now[LOUD] = _next()
        BaseModel.__delattr__(self, name)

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
    except AttributeError:  # (built without ``model_post_init``: treated as never placed)
        return _ROOT


def quiet(cls: type[Tracked], names: Iterable[str], kind: int) -> None:
    """Writes to these fields of ``cls`` (and its subclasses declared after this call) bump ``kind`` (WATCHED or IGNORED)."""
    names = list(names)
    unknown = [n for n in names if n not in cls.model_fields]
    if unknown:
        raise ValueError(f"{cls.__name__} has no fields {unknown}")
    table = dict(cls._vquiet)
    table.update(dict.fromkeys(names, kind))
    type.__setattr__(cls, "_vquiet", table)


# -- tracking --

_DEEP = (list, dict, set, Tracked)  # the values to track (anything else is stored as is: tuples' contents are left alone)
_TRACKING = (TList, TDict, TSet)
_LEAVES: set[type] = {int, str, bool, float, type(None), tuple, frozenset, bytes}  # known types with nothing to track


def _needs(values: Any) -> bool:
    """Some of ``values`` (a list or a dict's values) must be tracked: a scan of their types only, at C speed for long lists."""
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
    return [_claim(x, kind, via) if isinstance(x, _DEEP) else x for x in values]


def track(value: Any, kind: int) -> Any:
    """``value`` tracked as held in a place of ``kind``, without a bump. A plain list/dict/set can't change type in place: the
    result is a tracking *copy* (recursively, through dict values and list items; tuples' contents are left alone) that the caller
    stores instead. A tracking container or a ``Tracked`` model is returned as is, made louder if ``kind`` is louder (with what it
    holds). Anything else is returned as is."""
    if isinstance(value, _DEEP):
        return _claim(value, kind, 0)
    return value


def _claim(x: Any, kind: int, via: int, old: int = 0) -> Any:
    """``x`` (a list/dict/set or a Tracked model) now held in a place of ``kind``: the tracking value to store.

    ``via``: the id of the fresh model (never placed) the place belongs to, through which the place's kind is still provisional;
    0: settled. When that model gets its first place (``old`` = its id), whatever is held only through it (``via == old``) takes
    its kind from the new place, even if quieter. Held anywhere else as well: ``via`` settles to 0 and kinds only ever get louder.
    (An id, not a reference: nothing is kept alive or pickled. Copies and unpickled values start settled.)
    """
    cls = x.__class__
    if cls is list:  # the common case: a fresh plain list (validation, an assignment)
        t = TList(x)
        t.kind, t.via = kind, via
        if t and _needs(t):
            _down(t, 0)
        return t
    if cls is dict:
        d = TDict(x)
        d.kind, d.via = kind, via
        if d and _needs(d.values()):
            _down(d, 0)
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
    if isinstance(x, list):  # (any other list/dict/set: a subclass, a set)
        t = _make(TList, x, kind, via)
    elif isinstance(x, dict):
        t = _make(TDict, x, kind, via)
    else:
        return _make(TSet, x, kind, via)
    if t:
        _down(t, 0)
    return t


def _down(x: Any, old: int) -> None:
    """Claims what ``x`` holds with ``x``'s kind (a model: per field) and ``via``; ``old`` as in ``_claim``."""
    if isinstance(x, TList):
        if _needs(x):
            kind, via = x.kind, x.via
            for i, e in enumerate(x):
                if isinstance(e, _DEEP):
                    t = _claim(e, kind, via, old)
                    if t is not e:
                        _list_setitem(x, i, t)
    elif isinstance(x, TDict):
        if _needs(x.values()):
            kind, via = x.kind, x.via
            for key, e in x.items():
                if isinstance(e, _DEEP):
                    t = _claim(e, kind, via, old)
                    if t is not e:
                        _dict_setitem(x, key, t)
    elif isinstance(x, Tracked):
        place, via, quiet, fields = x._vk, x._vvia, type(x)._vquiet, x.__dict__
        for name, e in fields.items():
            if isinstance(e, _DEEP):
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
    else:
        return
    for e in values:
        if isinstance(e, (_TRACKING, Tracked)) and (e._vvia if isinstance(e, Tracked) else e.via) == via:
            _settle(e, via)
