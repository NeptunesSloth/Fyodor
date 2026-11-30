"""The version counter and the tracking containers (app/game/version.py): every write moves a stamp, nothing else does."""
import copy
import pickle
from typing import Any

import pytest
from pydantic import BaseModel

from app.game import version as v


class M(v.Tracked):
    xs: list[int] = []
    d: dict[str, list[str]] = {}
    s: set[str] = set()
    n: int = 0
    q: list[int] = []


v.quiet(M, ["q"], v.IGNORED)


class Plain(BaseModel):  # M's fields on a plain model: what the tracked one must serialise as
    xs: list[int] = []
    d: dict[str, list[str]] = {}
    s: set[str] = set()
    n: int = 0
    q: list[int] = []


class Item(v.Tracked):
    flag: bool = False
    tags: list[str] = []


class Holder(v.Tracked):
    loud: list[Item] = []
    hush: list[Item] = []
    seen: Item | None = None
    rows: dict[str, list[list[int]]] = {}


v.quiet(Holder, ["hush"], v.IGNORED)
v.quiet(Holder, ["seen"], v.WATCHED)


def moved(fn: Any, kind: int = v.LOUD) -> bool:
    before = v.stamp(kind)
    fn()
    return v.stamp(kind) != before


def still(fn: Any) -> bool:
    """``fn`` moved no kind at all."""
    before = v.stamp(v.LOUD, v.WATCHED, v.IGNORED)
    fn()
    return v.stamp(v.LOUD, v.WATCHED, v.IGNORED) == before


def plain_only(value: Any) -> bool:
    """Every container in ``value`` is an exact list/dict/set."""
    if isinstance(value, (list, dict, set)) and type(value) not in (list, dict, set):
        return False
    if isinstance(value, (list, set)):
        return all(plain_only(x) for x in value)
    if isinstance(value, dict):
        return all(plain_only(x) for x in value.values())
    return True


def all_tracking(value: Any) -> bool:
    """Every container in ``value`` (and in the models inside it) is a tracking one."""
    if isinstance(value, v.Tracked):
        return all(all_tracking(x) for x in value.__dict__.values())
    if isinstance(value, (list, dict, set)) and type(value) not in (v.TList, v.TDict, v.TSet):
        return False
    if isinstance(value, (list, set)):
        return all(all_tracking(x) for x in value)
    if isinstance(value, dict):
        return all(all_tracking(x) for x in value.values())
    return True


# -- the counter --

def test_bump_moves_only_its_kind():
    before = v.stamp(v.LOUD, v.WATCHED, v.IGNORED)
    v.bump(v.WATCHED)
    after = v.stamp(v.LOUD, v.WATCHED, v.IGNORED)
    assert after[0] == before[0] and after[2] == before[2] and after[1] != before[1]
    assert moved(v.bump) and v.LOUD == 0 and v.WATCHED == 1 and v.IGNORED == 2


def test_missed_is_an_assertion_error():
    assert issubclass(v.Missed, AssertionError) and isinstance(v.SHADOW, bool)


# -- the plan's tests --

def test_construction_does_not_bump():
    assert not moved(lambda: M(xs=[1], d={"a": ["b"]}))
    assert still(lambda: M(xs=[1], d={"a": ["b"]}, s={"x"}, q=[2]))


def test_every_write_bumps():
    m = M()
    assert moved(lambda: setattr(m, "n", 1))
    assert moved(lambda: m.xs.append(1))
    assert moved(lambda: m.xs.__setitem__(0, 2))
    assert moved(lambda: m.xs.pop())
    assert moved(lambda: m.d.__setitem__("a", []))
    assert moved(lambda: m.d["a"].append("x"))       # the stored value was wrapped
    assert moved(lambda: m.s.add("x"))
    assert moved(lambda: m.d.pop("a"))


def test_setdefault_value_is_tracked():
    m = M()
    lst = m.d.setdefault("k", [])
    assert isinstance(lst, v.TList) and moved(lambda: lst.append("y"))


def test_alias_writes_bump():
    m = M(d={"a": ["b"]})
    alias = m.d["a"]
    assert moved(lambda: alias.append("c"))


def test_quiet_field_bumps_its_own_kind():
    m = M()
    assert not moved(lambda: m.q.append(1), v.LOUD)
    assert moved(lambda: m.q.append(1), v.IGNORED)
    assert not moved(lambda: setattr(m, "q", [3]), v.LOUD)
    assert moved(lambda: setattr(m, "q", [4]), v.IGNORED)
    assert m.q.kind == v.IGNORED and not moved(lambda: m.q.append(5), v.LOUD)


def test_assigned_plain_list_becomes_tracked():
    m = M()
    m.xs = [1, [2]]  # type: ignore[list-item]
    assert isinstance(m.xs, v.TList) and isinstance(m.xs[1], v.TList)


def test_tracked_containers_serialise_and_compare_as_plain():
    m = M(xs=[1, 2], d={"a": ["b"]}, s={"x"})
    assert m.model_dump() == {"xs": [1, 2], "d": {"a": ["b"]}, "s": {"x"}, "n": 0, "q": []}
    assert m.model_dump_json() == M.model_construct(**{"xs": [1, 2], "d": {"a": ["b"]}, "s": {"x"}, "n": 0, "q": []}).model_dump_json()
    assert m.xs == [1, 2] and type(m.model_dump()["xs"]) is list


def test_pickle_round_trip_keeps_kind_and_tracking():
    m = pickle.loads(pickle.dumps(M(q=[1], d={"a": ["b"]})))
    assert type(m.q) is v.TList and m.q.kind == v.IGNORED
    assert type(m.d["a"]) is v.TList and moved(lambda: m.d["a"].append("c"))


# -- serialising: exact plain types, the same JSON as a plain model --

def test_dump_is_plain_and_json_identical_to_a_plain_model():
    data = {"xs": [3, 1], "d": {"a": ["b", "c"], "e": []}, "s": {"x", "y"}, "n": 7, "q": [9]}
    m = M(**data)
    dumped = m.model_dump()
    assert plain_only(dumped) and type(dumped["d"]) is dict and type(dumped["s"]) is set and type(dumped["d"]["a"]) is list
    assert m.model_dump_json() == Plain(**data).model_dump_json()
    assert m.model_dump(mode="json") == Plain(**data).model_dump(mode="json")
    assert m == M(**data) and m.xs == [3, 1] and m.d == {"a": ["b", "c"], "e": []} and m.s == {"x", "y"}


def test_dump_of_models_nested_in_containers_is_plain():
    h = Holder(loud=[Item(tags=["a"])], rows={"r": [[1], [2]]})
    h.hush.append(Item(tags=["b"]))
    assert plain_only(h.model_dump())
    assert h.model_dump() == {"loud": [{"flag": False, "tags": ["a"]}], "hush": [{"flag": False, "tags": ["b"]}],
                              "seen": None, "rows": {"r": [[1], [2]]}}


# -- every construction and copy path: tracking containers, the right kinds, no bump --

def _check_copy(make: Any) -> Any:
    src = M(xs=[1], d={"a": ["b"]}, s={"x"}, q=[2])
    out: list[Any] = []
    assert still(lambda: out.append(make(src)))
    m = out[0]
    assert all_tracking(m) and m.q.kind == v.IGNORED and m.xs.kind == v.LOUD and m.d["a"].kind == v.LOUD
    assert m == src
    assert moved(lambda: m.d["a"].append("z")) and moved(lambda: m.q.append(3), v.IGNORED)
    assert not moved(lambda: m.q.append(4), v.LOUD)
    return m


def test_validate_paths_track_without_bumping():
    _check_copy(lambda src: M.model_validate(src.model_dump()))
    _check_copy(lambda src: M.model_validate_json(src.model_dump_json()))
    _check_copy(lambda src: M.model_construct(**src.model_dump()))
    _check_copy(lambda src: M.model_validate(src))  # an instance passes through as is


def test_copy_paths_track_without_bumping():
    shallow = _check_copy(lambda src: src.model_copy())
    deep = _check_copy(lambda src: src.model_copy(deep=True))
    _check_copy(copy.copy)
    _check_copy(copy.deepcopy)
    _check_copy(lambda src: pickle.loads(pickle.dumps(src)))
    assert shallow.xs is not deep.xs


def test_model_copy_update_values_are_tracked():
    src = M()
    out: list[Any] = []
    assert still(lambda: out.append(src.model_copy(update={"xs": [1, [2]], "q": [5], "d": {"k": ["v"]}})))
    m = out[0]
    assert type(m.xs) is v.TList and type(m.xs[1]) is v.TList and type(m.d["k"]) is v.TList
    assert m.q.kind == v.IGNORED and not moved(lambda: m.q.append(1), v.LOUD)
    assert moved(lambda: m.xs[1].append(3))
    deep = src.model_copy(update={"xs": [7]}, deep=True)
    assert type(deep.xs) is v.TList and deep.xs == [7]


def test_deep_copies_keep_model_kinds():
    h = Holder()
    h.hush.append(Item(tags=["a"]))
    for c in (copy.deepcopy(h), pickle.loads(pickle.dumps(h)), h.model_copy(deep=True)):
        assert all_tracking(c)
        _quiet_item(c.hush[0])


def _quiet_item(it: Item) -> None:
    assert not moved(lambda: setattr(it, "flag", True), v.LOUD)
    assert not moved(lambda: it.tags.append("x"), v.LOUD)
    assert moved(lambda: it.tags.append("y"), v.IGNORED)


# -- track: copies of plain containers, already tracking ones as they are --

def test_track_copies_a_plain_container_and_recurses():
    raw: list[Any] = [1, [2, {"a": [3]}], (4, [5]), {"s"}]
    out: list[Any] = []
    assert still(lambda: out.append(v.track(raw, v.WATCHED)))
    t = out[0]
    assert t is not raw and type(raw) is list and type(raw[1]) is list  # the plain one is left alone
    assert type(t) is v.TList and t.kind == v.WATCHED and t == raw
    assert type(t[1]) is v.TList and type(t[1][1]) is v.TDict and type(t[1][1]["a"]) is v.TList and t[1][1]["a"].kind == v.WATCHED
    assert type(t[2]) is tuple and type(t[2][1]) is v.TList and t[2][1].kind == v.WATCHED  # a tuple is rebuilt with its members
    assert raw[2][1] is not t[2][1] and type(raw[2][1]) is list
    assert type(t[3]) is v.TSet
    assert v.track(5, v.LOUD) == 5 and v.track("x", v.LOUD) == "x" and v.track(None, v.LOUD) is None


def test_track_returns_a_tracking_container_as_is_and_only_makes_it_louder():
    t = v.track([[1]], v.IGNORED)
    assert v.track(t, v.WATCHED) is t and t.kind == v.WATCHED and t[0].kind == v.WATCHED
    assert v.track(t, v.IGNORED) is t and t.kind == v.WATCHED and t[0].kind == v.WATCHED
    assert v.track(t, v.LOUD) is t and t.kind == v.LOUD and t[0].kind == v.LOUD


# -- the containers: every mutating method bumps and wraps what it stores --

def test_list_methods():
    t = v.track([], v.LOUD)
    assert moved(lambda: t.extend([[1], 2]))
    assert type(t[0]) is v.TList and moved(lambda: t[0].append(1))
    assert moved(lambda: t.insert(0, {"a": [1]})) and type(t[0]) is v.TDict and type(t[0]["a"]) is v.TList
    assert moved(lambda: t.__setitem__(slice(0, 1), [[9]])) and type(t[0]) is v.TList
    assert moved(lambda: t.__delitem__(0))
    assert moved(lambda: t.remove(2))
    assert moved(lambda: t.reverse()) and moved(lambda: t.append(0)) and moved(lambda: t.sort(key=str))
    u = t
    u += [[3]]
    assert u is t and type(t[-1]) is v.TList
    assert moved(lambda: t.__iadd__([4])) and moved(lambda: t.__imul__(2)) and moved(t.clear) and t == []


def test_dict_methods():
    d = v.track({}, v.LOUD)
    assert moved(lambda: d.update({"a": [1]}, b=[2])) and type(d["a"]) is v.TList and type(d["b"]) is v.TList
    assert moved(lambda: d.update([("c", [3])])) and type(d["c"]) is v.TList
    assert moved(lambda: d.__ior__({"e": {"f": [1]}})) and type(d["e"]) is v.TDict and type(d["e"]["f"]) is v.TList
    assert moved(lambda: d.popitem()) and moved(lambda: d.__delitem__("a"))
    assert moved(d.clear) and d == {}


def test_setdefault_bumps_only_when_it_inserts():
    d = v.track({"k": [1]}, v.LOUD)
    assert still(lambda: d.setdefault("k", []))
    assert d.setdefault("k", []) == [1]
    assert moved(lambda: d.setdefault("new", None)) and "new" in d


def test_set_methods():
    s = v.track(set(), v.WATCHED)
    loud = v.stamp(v.LOUD)
    for fn in (lambda: s.add(1), lambda: s.update({2, 3}, [4]), lambda: s.discard(4), lambda: s.remove(3),
               lambda: s.difference_update({2}), lambda: s.intersection_update({1, 5}),
               lambda: s.symmetric_difference_update({7}), lambda: s.__ior__({8}), lambda: s.__iand__({1, 7, 8}),
               lambda: s.__isub__({8}), lambda: s.__ixor__({9}), lambda: s.pop(), s.clear):
        assert moved(fn, v.WATCHED)
    assert v.stamp(v.LOUD) == loud and s == set()
    t = v.track({1}, v.LOUD)
    u = t
    u |= {2}
    assert u is t and type(t) is v.TSet and t == {1, 2}


def test_reads_do_not_bump():
    t = v.track([3, [1]], v.LOUD)
    d = v.track({"a": [1]}, v.LOUD)
    s = v.track({1}, v.LOUD)
    assert still(lambda: (t[0], t[1:], t + [1], t * 2, t.copy(), t.index(3), t.count(3), len(t), list(t), t == [3, [1]],
                          d["a"], d.get("a"), d.copy(), d | {}, list(d.items()), "a" in d,
                          s | {2}, s & {1}, s - {1}, s ^ {1}, s.union({2}), s.copy(), 1 in s))
    assert type(t.copy()) is list and type(t[1:]) is list and type(d.copy()) is dict and type(s | {2}) is set


def test_failed_removal_from_empty_needs_no_bump():
    t = v.track([], v.LOUD)
    d = v.track({}, v.LOUD)
    s = v.track(set(), v.LOUD)
    assert still(lambda: (d.pop("x", None), s.discard(1), t.clear(), d.clear(), s.clear()))


LIST_MUTATING = {"__init__", "append", "extend", "insert", "pop", "remove", "clear", "sort", "reverse", "__setitem__", "__delitem__",
                 "__iadd__", "__imul__"}
LIST_READS = {"__add__", "__class__", "__class_getitem__", "__contains__", "__delattr__", "__dir__", "__doc__", "__eq__",
              "__format__", "__ge__", "__getattribute__", "__getitem__", "__getstate__", "__gt__", "__hash__",
              "__init_subclass__", "__iter__", "__le__", "__len__", "__lt__", "__mul__", "__ne__", "__new__", "__reduce__",
              "__reduce_ex__", "__repr__", "__reversed__", "__rmul__", "__setattr__", "__sizeof__", "__str__",
              "__subclasshook__", "copy", "count", "index"}
DICT_MUTATING = {"__init__", "__setitem__", "__delitem__", "pop", "popitem", "clear", "update", "setdefault", "__ior__"}
DICT_READS = {"__class__", "__class_getitem__", "__contains__", "__delattr__", "__dir__", "__doc__", "__eq__", "__format__",
              "__ge__", "__getattribute__", "__getitem__", "__getstate__", "__gt__", "__hash__", "__init_subclass__",
              "__iter__", "__le__", "__len__", "__lt__", "__ne__", "__new__", "__or__", "__reduce__", "__reduce_ex__",
              "__repr__", "__reversed__", "__ror__", "__setattr__", "__sizeof__", "__str__", "__subclasshook__", "copy",
              "fromkeys", "get", "items", "keys", "values"}
SET_MUTATING = {"__init__", "add", "clear", "discard", "pop", "remove", "update", "difference_update", "intersection_update",
                "symmetric_difference_update", "__ior__", "__iand__", "__isub__", "__ixor__"}
SET_READS = {"__and__", "__class__", "__class_getitem__", "__contains__", "__delattr__", "__dir__", "__doc__", "__eq__",
             "__format__", "__ge__", "__getattribute__", "__getstate__", "__gt__", "__hash__", "__init_subclass__",
             "__iter__", "__le__", "__len__", "__lt__", "__ne__", "__new__", "__or__", "__rand__", "__reduce__",
             "__reduce_ex__", "__repr__", "__ror__", "__rsub__", "__rxor__", "__setattr__", "__sizeof__", "__str__", "__sub__",
             "__subclasshook__", "__xor__", "copy", "difference", "intersection", "isdisjoint", "issubset", "issuperset",
             "symmetric_difference", "union"}


def test_every_mutating_method_is_overridden():
    for base, sub, mutating, reads in ((list, v.TList, LIST_MUTATING, LIST_READS), (dict, v.TDict, DICT_MUTATING, DICT_READS),
                                       (set, v.TSet, SET_MUTATING, SET_READS)):
        unknown = set(dir(base)) - mutating - reads
        assert not unknown, f"{base.__name__}: classify {sorted(unknown)} as mutating or read-only"
        missing = {name for name in mutating if name not in sub.__dict__}
        assert not missing, f"{sub.__name__} must override {sorted(missing)}"


# -- models: kinds by place --

def test_private_attributes_do_not_bump():
    class P(v.Tracked):
        n: int = 0
        _cache: dict[str, int] = {}

    p = P()
    assert still(lambda: setattr(p, "_cache", {"a": 1}))
    assert p._cache == {"a": 1}


def test_a_model_in_a_quiet_place_bumps_that_kind_until_placed_somewhere_louder():
    h = Holder()
    item = Item()
    assert moved(lambda: h.hush.append(item), v.IGNORED)
    assert not moved(lambda: setattr(item, "flag", True), v.LOUD)
    assert moved(lambda: setattr(item, "flag", False), v.IGNORED)
    assert not moved(lambda: item.tags.append("a"), v.LOUD)    # its containers follow it
    h.loud.append(item)
    assert moved(lambda: setattr(item, "flag", True), v.LOUD)
    assert moved(lambda: item.tags.append("b"), v.LOUD)
    h.hush.append(Item())                                       # a later quiet place doesn't make it quieter again
    h.hush.append(item)
    assert moved(lambda: setattr(item, "flag", False), v.LOUD)


def test_a_model_assigned_to_a_watched_field():
    h = Holder()
    item = Item(tags=["a"])
    h.seen = item
    assert moved(lambda: setattr(item, "flag", True), v.WATCHED) and not moved(lambda: setattr(item, "flag", False), v.LOUD)
    assert not moved(lambda: item.tags.append("b"), v.LOUD)


def test_a_fresh_model_bumps_loud():
    item = Item()
    assert moved(lambda: setattr(item, "flag", True), v.LOUD)
    assert moved(lambda: item.tags.append("x"), v.LOUD)


def test_validated_nesting_gets_the_quiet_kinds():
    h = Holder.model_validate({"hush": [{"tags": ["a"]}], "loud": [{"tags": ["b"]}], "seen": {"tags": ["c"]}})
    assert all_tracking(h)
    assert not moved(lambda: h.hush[0].tags.append("x"), v.LOUD) and not moved(lambda: setattr(h.hush[0], "flag", True), v.LOUD)
    assert moved(lambda: h.hush[0].tags.append("y"), v.IGNORED)
    assert h.seen is not None and h.seen.tags.kind == v.WATCHED
    assert moved(lambda: h.loud[0].tags.append("z"), v.LOUD)
    outer = Holder.model_validate({"hush": [{"tags": ["a"]}]})
    assert outer.hush.kind == v.IGNORED and outer.hush[0].tags.kind == v.IGNORED


def test_a_shared_container_never_gets_quieter():
    h = Holder(loud=[Item(tags=["a"])])
    shared = h.loud[0].tags
    fresh = Item()
    fresh.tags = shared                 # the same list now sits in a fresh model too
    assert fresh.tags is shared
    h.hush.append(fresh)                # ... which goes somewhere quiet
    assert moved(lambda: shared.append("b"), v.LOUD)
    other = h.loud[0]
    h.hush.append(other)                # and an item of a loud list put in a quiet one stays loud
    assert moved(lambda: setattr(other, "flag", True), v.LOUD) and moved(lambda: other.tags.append("c"), v.LOUD)


def test_a_model_inside_a_dict_of_lists_follows_its_place():
    h = Holder()
    assert moved(lambda: h.rows.setdefault("r", []).append([1]))
    assert type(h.rows["r"][0]) is v.TList and moved(lambda: h.rows["r"][0].append(2))


# -- review fixes --

def test_text_is_the_plain_containers_text():
    for raw in ({"x"}, set(), [1, [2]], [], {"a": [1]}, {}):
        t = v.track(raw, v.LOUD)
        assert repr(t) == repr(raw) and str(t) == str(raw) and f"{t}" == f"{raw}"


def test_init_on_a_tracking_container_bumps_and_wraps():
    t = v.track([1], v.IGNORED)
    assert moved(lambda: t.__init__([[2]]), v.IGNORED) and t == [[2]]  # type: ignore[misc]
    assert type(t[0]) is v.TList and t[0].kind == v.IGNORED
    d = v.track({}, v.LOUD)
    assert moved(lambda: d.__init__({"a": [1]})) and type(d["a"]) is v.TList  # type: ignore[misc]
    s = v.track({1}, v.LOUD)
    assert moved(lambda: s.__init__({2})) and s == {2}  # type: ignore[misc]


def test_direct_construction_gives_a_loud_tracking_container():
    """Built directly (``TList(...)``, ``type(x)(...)``, ``TDict.fromkeys``): LOUD, contents tracked, no bump; never silent."""
    out: list[Any] = []
    assert still(lambda: out.extend([v.TList([[1]]), v.TDict({"a": [1]}, b=[2]), v.TSet({1}),
                                     type(v.track([], v.IGNORED))([3]), v.TDict.fromkeys("ab", [])]))
    lst, d, s, other, keys = out
    for t in out:
        assert t.kind == v.LOUD and moved(lambda t=t: t.clear())  # type: ignore[misc]
    assert type(lst) is v.TList and lst == [] and type(d) is v.TDict and type(keys) is v.TDict
    lst2 = v.TList([[1]])
    assert type(lst2[0]) is v.TList and moved(lambda: lst2[0].append(2))
    d2 = v.TDict({"a": [1]}, b=[2])
    assert type(d2["a"]) is v.TList and type(d2["b"]) is v.TList


def test_bump_comes_after_the_change():
    t = v.track([], v.LOUD)
    seen: list[Any] = []
    real = v._next

    def spy() -> int:
        seen.append(list(t))
        return real()

    v._next = spy
    try:
        t.append(1)
        t.extend([2])
        t.sort(key=lambda x: -x)
    finally:
        v._next = real
    assert seen == [[1], [1, 2], [2, 1]]


def test_a_failing_sort_still_bumps():
    t = v.track([3, 1, "x", 2], v.LOUD)
    before = v.stamp(v.LOUD)
    with pytest.raises(TypeError):
        t.sort()
    assert v.stamp(v.LOUD) != before


def test_a_set_update_failing_midway_still_bumps():
    s = v.track(set(), v.LOUD)

    def items() -> Any:
        yield 1
        raise RuntimeError

    before = v.stamp(v.LOUD)
    with pytest.raises(RuntimeError):
        s.update(items())
    assert 1 in s and v.stamp(v.LOUD) != before


class Table(v.Tracked):
    cards: list[int] = []


v.root(Table)


def test_a_root_is_never_made_quieter():
    table = Table()
    h = Holder()
    h.hush.append(table)  # type: ignore[arg-type]
    assert moved(lambda: table.cards.append(1), v.LOUD) and moved(lambda: setattr(table, "cards", [2]), v.LOUD)
    assert moved(lambda: table.cards.append(3), v.LOUD)
    copied = pickle.loads(pickle.dumps(table))
    h.hush.append(copied)
    assert moved(lambda: copied.cards.append(1), v.LOUD)


def test_tuples_are_claimed_through():
    h = Holder()
    item = Item()
    h.rows = {"r": [[1]]}
    m = M()
    t = v.track((item, [1], (2, [3]), "s"), v.IGNORED)
    assert type(t) is tuple and t[0] is item and type(t[1]) is v.TList and type(t[2][1]) is v.TList
    assert t[1].kind == v.IGNORED and not moved(lambda: setattr(item, "flag", True), v.LOUD)
    plain = (1, "a")
    assert v.track(plain, v.LOUD) is plain
    m.xs = [(1, [2])]  # type: ignore[list-item]
    inner = m.xs[0][1]  # type: ignore[index]
    assert type(inner) is v.TList and moved(lambda: inner.append(3))


def test_other_container_types_are_refused():
    import collections
    for bad in (collections.defaultdict(list), collections.Counter("ab"), collections.OrderedDict(), collections.deque()):
        try:
            v.track(bad, v.LOUD)
        except TypeError:
            continue
        if isinstance(bad, collections.deque):  # (not a list/dict/set: stored as is)
            continue
        raise AssertionError(f"{type(bad).__name__} was tracked")
    m = M()
    try:
        m.d = collections.defaultdict(list)  # type: ignore[assignment]
    except TypeError:
        pass
    else:
        raise AssertionError("a defaultdict was stored")


def test_a_list_holding_itself_is_refused():
    a: list[Any] = [1]
    a.append(a)
    try:
        v.track(a, v.LOUD)
    except ValueError:
        pass
    else:
        raise AssertionError("tracked a list that holds itself")
    b: dict[str, Any] = {}
    b["me"] = [b]
    try:
        v.track(b, v.LOUD)
    except ValueError:
        pass
    else:
        raise AssertionError("tracked a dict that holds itself")


def test_shadow_catches_a_write_to_the_stored_original(monkeypatch: Any):
    monkeypatch.setattr(v, "SHADOW", True)
    v.forget_originals()
    m = M()
    lst: list[int] = []
    m.xs = lst
    v.check_originals()  # a normal store
    lst.append(1)  # ... lost: m.xs is a copy
    try:
        v.check_originals()
    except v.Missed as e:
        assert "[1]" in str(e) and "[]" in str(e)
    else:
        raise AssertionError("the write to the original was not seen")
    v.forget_originals()
    d: dict[str, list[str]] = {"a": []}
    m.d = d
    d["a"].append("x")  # the inner list was copied as well
    try:
        v.check_originals()
    except v.Missed:
        pass
    else:
        raise AssertionError("the write to the inner original was not seen")
    v.forget_originals()


def test_shadow_checks_a_pair_when_it_falls_off(monkeypatch: Any):
    monkeypatch.setattr(v, "SHADOW", True)
    monkeypatch.setattr(v, "_ORIGINALS_MAX", 2)
    v.forget_originals()
    first: list[int] = []
    v.track(first, v.LOUD)
    first.append(1)
    v.track([], v.LOUD)
    try:
        v.track([], v.LOUD)
    except v.Missed:
        pass
    else:
        raise AssertionError("the oldest pair fell off unchecked")
    v.forget_originals()


def test_shadow_off_records_nothing(monkeypatch: Any):
    monkeypatch.setattr(v, "SHADOW", False)
    v.forget_originals()
    lst: list[int] = []
    M().xs = lst
    lst.append(1)
    v.check_originals()
    assert len(v._originals) == 0


def test_alias_taken_before_placement():
    h = Holder()
    item = Item()
    alias = item.tags
    h.hush.append(item)
    assert alias.kind == v.IGNORED
    other = Item()
    h.loud.append(other)
    other.tags = alias
    assert other.tags is alias and moved(lambda: alias.append("x"), v.LOUD)


def test_one_list_in_a_quiet_and_a_loud_field_is_loud():
    for first, second in (("q", "xs"), ("xs", "q")):
        m = v.track(M(), v.LOUD)
        setattr(m, first, [1])
        shared = getattr(m, first)
        setattr(m, second, shared)
        assert m.q is m.xs and shared.kind == v.LOUD and moved(lambda shared=shared: shared.append(2), v.LOUD)


def test_delattr_bumps_the_fields_kind():
    m = M()
    assert moved(lambda: delattr(m, "n"), v.LOUD)
    assert not moved(lambda: delattr(m, "q"), v.LOUD)
    m2 = M()
    assert moved(lambda: delattr(m2, "q"), v.IGNORED)
