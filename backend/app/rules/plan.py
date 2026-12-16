"""The scratch table the rules engine works on while compiling one intent."""

from __future__ import annotations

import functools
import pickle
import secrets
from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import BaseModel, Field

from app.game import actions as A
from app.game.control import controller_of
from app.game.errors import ActionError
from app.game.ops import down_public, seen_move, zone_name
from app.game.rules_state import (
    AutomationOptions,
    Decision,
    DecisionOption,
    ObjectRef,
    ObjectSnapshot,
    PlayerPrefs,
    RulesState,
    TurnLog,
    capture,
    track,
    wither_put_by,
)
from app.game.state import CardInstance, GameState
from app.game.visibility import publicly_visible
from app.rules import characteristics as chars
from app.rules import read_pass
from app.rules.characteristics import CardInfo, Characteristics

READ_REUSE_FROM = 40  # objects in the game from which ``Plan.reading`` keeps its pass between checks
MARK_IGNORES = {"priority", "passed", "auto_pass", "stack_seen110m",  # rules fields no kept answer depends on (``Plan._mark``)
                # -- big boards (perf) -- and: the triggered abilities waiting to be put on the stack (read only by the trigger machinery,
                # the SBA checks of a Siege's or a Saga's waiting ability, state triggers, dungeon completion and settle: answers worked
                # out afresh in each check, never kept in a pass), and the two stamps ``_do`` writes on every step for ``emit`` (its only
                # reader, inside a step). Each trigger of a big batch added one and every following scan derived the board again.
                "pending_triggers", "cause110g", "craft110b"}
# -- big boards round 3 -- the rules fields a kept read pass compares only if it read them (read_pass.WATCHED), read through a descriptor
read_pass.watch(RulesState, TurnLog)
MARK_EXCLUDES: dict[str, Any] = {**dict.fromkeys(MARK_IGNORES, True), **read_pass.MARK_EXCLUDE}
_RULES_JSON = RulesState.__pydantic_serializer__  # (``to_json`` with warnings off: the same JSON as ``model_dump_json``, without the checks)
# -- big boards (perf) -- table actions that don't count as a change of the table for a kept read pass (``Plan.writes``, ``_mark``): a
# rules log line. Its handler (handlers/rules.rules_log) only appends to ``state.log`` and folds earlier log entries; no kept answer
# reads the log (characteristics, the statics table, ``read_pass.once`` answers, ``read_pass.card_fact``: the log is read only by
# coin_outcomes._seen and engine.settle, which are steps, not kept answers), the plan's steps don't change ``state.seq`` (only
# engine.apply does), and whatever the step changes in the rules state or the players (``track`` and the rest of ``_do``) is still
# compared by ``_mark``. A note between two scans of a big board made the second one derive every permanent again.
UNREAD_STEPS = frozenset({"rules_log"})
MAX_STEPS = 400  # a safety valve: no single intent may expand into more table actions
ARROW_TARGETS = 20  # the most objects one arrow points at (A.CreateArrow.targets)
LOG_CARDS, LOG_TEXT = 20, 500  # the most cards and characters one rules log line holds (A.RulesLog)
ENGINE_ARROWS = 190  # the engine's target arrows stop here (the table takes 200: handlers/marks.py; the rest is the players')


class DepartureBefore(BaseModel):
    """Server-produced look-back facts for departures in one simultaneous event."""

    snapshots: dict[str, ObjectSnapshot] = Field(default_factory=dict)
    types: dict[str, list[str]] = Field(default_factory=dict)



def scratch_copy(state: GameState) -> GameState:
    """An independent copy of the table for an intent to work on (what ``model_copy(deep=True)`` makes). -- big boards (playtest B3/B4) --
    a pickle round trip makes the same copy (every field, the private attributes, shared references kept shared) in about half the time
    of a deep copy, which every intent paid in full: a table of 200 tokens holds a megabyte of rules state.

    -- gaps G2 (playtest 3a) -- the copy shares the log's entries (its own list, the same LogEntry objects): an intent only appends to the
    log, and the one table action that changes an earlier entry (handlers/rules.rules_log, folding the lines a summary replaces) puts a
    changed copy in its place instead of changing it. Pickling every entry of a long log (2,000 lines and their parts) was most of the
    cost of an action late in a game or a long loop. The table itself is never changed: the copy is pickled from a shallow copy of it
    whose log is empty."""
    shell = state.model_copy()  # (its own field dict; the private attributes and every field value are the table's, pickled below)
    shell.__dict__["log"] = []  # (through the field dict: the fields set are left as they were, as in the table)
    try:
        copy = pickle.loads(pickle.dumps(shell, protocol=pickle.HIGHEST_PROTOCOL))
    except Exception:  # (anything a pickle can't carry: the deep copy, as before)
        return state.model_copy(deep=True)
    copy.__dict__["log"] = list(state.log)
    return copy

class Plan:
    """A scratch copy of the table plus the table actions carried out on it so far."""

    x_choice: int | None = None  # the X announced for the spell being cast, while its targets are chosen (selectors read it)
    # -- cost changers (wave 4I) -- 601.2f: the total cost locked in before the player was asked to pay it; a cast or
    # activation resumed after that payment prompt pays exactly this (casting._rerun), whatever the table says now
    locked_cost: str | None = None
    locked_zero_modes: str | None = None  # Exact original OID; only a trusted native choose-zero mode answer issues this.
    locked_x_payment: dict[str, Any] | None = None
    locked_payment_context: dict[str, Any] | None = None
    locked_cast_timing: str | None = None  # Server-only original object whose legal announcement reached mana payment.
    locked_cast_greatest_power: int | None = None  # Preserved through manual mana payment; never client supplied.
    # -- review 22B -- a cost paid as a spell or ability resolves (118.12: "unless …", "you may …"), not one to cast or activate: "Players can't
    # pay life or sacrifice creatures to cast spells or activate abilities" doesn't reach it (Angel of Jubilation ruling 2012-05-01)
    resolution_cost: bool = False
    peace_exempt110f: bool = False  # -- wave 110F -- True while a triggered ability's targets are chosen or a chosen target is rechecked (Peace Talks bars only choosing targets for spells and activated abilities)
    # -- life payments (wave 29C) -- 119.4: the life a spell's additional costs ("pay X life") will also pay: Phyrexian mana can be paid with
    # life only up to what is left of the life total after it (casting.find_payment ``reserve``)
    reserved_life: int = 0
    # -- cost reductions paid with objects (wave 47C) -- "for each counter, … sacrifices a nonland permanent … or discards a card": what a player's earlier choices of one resolution already
    # take (paid together at the end), so none is chosen twice (optional_payment._taken)
    excluded: frozenset[str] = frozenset()
    # -- optional payments (wave 110C) -- the attacking creature of the trigger being resolved: a cost's "other than that creature" (selector not_event) excludes it
    cost_attacker: str | None = None
    # -- engine token stacks (docs/TOKEN_STACKS.md) -- inside code that treats a stack as its N members; the audit watches new objects;
    # this intent runs with every stack spread (compile_intent's retry)
    stack_whole: int = 0
    stack_watch: bool = False
    force_spread: bool = False
    trigger_headroom: bool = False  # the step budget was raised once in this action for a big trigger batch (triggers.headroom)
    # -- gaps F (review I1) -- this intent runs again because the whole answer of a paged question was refused once its last page was in
    # (answer_pages.Refused): the refusal, said as the question is asked again from its first page
    pages_refused: str | None = None
    pages_whole: list[str] | None = None  # -- gaps G1 (review 4 M1) -- and the whole answer refused (kept with the question asked again)
    # -- gaps J (review 7 m1) -- the seat that sent this intent, before 723.5 made ``actor`` the player it answers for (answer_pages._automatic
    # judges who answers: a person making the target dummy's choices is not the server); None: ``actor`` itself
    client: str | None = None
    delegated110d: str | dict[int, str] | None = None  # the target an opponent picked for a spell (wave 110D, delegated_target_announcements)

    def __init__(self, state: GameState, actor: str, info: CardInfo, rng: Any) -> None:
        self.state = scratch_copy(state)
        self.actor = actor
        self.info = info
        self.rng = rng
        self.steps: list[dict[str, Any]] = []
        self.max_steps = MAX_STEPS
        from app.rules import read_pass

        read_pass.own(self.state, self)
        self.hold: str | None = None  # a player keeping priority right now (HOLD PRIORITY, a cancelled cast)
        self.probe_903: list[tuple[str, str]] | None = None  # a look ahead for 903.9b (replacements.ask_903_9b_first)
        # -- review (face-down ids) -- whether each card is face down in view (as the intent began, then after each of its moves)
        self.began: dict[str, bool] | None = {cid: down_public(c) for cid, c in self.state.cards.items()}
        self.cards_at_start: frozenset[str] = frozenset(self.began)  # -- gaps G1 -- what was on the table as the intent began (engine.remember_intent)
        self.discarding = False  # -- optional replacements (wave 110C) -- an effect's discard move is being made
        self.cycling_card: str | None = None  # CR 702.29c: the card being discarded to pay cycling
        self.put_via: str | None = None  # -- trigger other (wave 51E) -- the object whose effect is putting cards onto the battlefield now (Entry.via)
        self.craft110b = False  # -- wave 110B -- a craft ability's cost is being paid (stamps zone changes)
        self.cause110g: str | None = None  # -- wave 110G -- controller of the spell or ability being resolved (stamps zone changes)
        self.moved: dict[str, bool] = {}  # card -> did one of its moves this intent make it a card others have seen (ops.seen_move)

    probe_stickers101: list[tuple[str, str, list[str]]] | None = None
    effect_source: str | None = None  # -- loss sources -- the source card of the spell or ability whose effects are being carried out (effects._run_body)
    world_depth80: int = 0
    world_candidates80: tuple[tuple, tuple[str, ...]] | None = None

    shuffle_after: list[str] | None = None  # An instruction completes all selected moves before shuffling.
    shuffle_retained: tuple[ObjectRef, ...] = ()  # Same look instruction only; never a general shuffle immunity.

    began: dict[str, bool] | None = None
    chain: Any = None  # -- runaway chains -- the objects this action resolved (engine._Chain, engine.loop_pause)

    def renumber_face_down(self) -> bool:
        """406.3, 708.5: at the end of the intent (so nothing that is still working with the old ids breaks), the cards that became face
        down where others see them get new ids: one recorded step, then the rules state is re-dumped by the caller."""
        if self.began is None:
            return False
        fresh = [cid for cid, seen in self.moved.items() if seen and (c := self.state.cards.get(cid)) is not None and down_public(c)]
        if fresh:
            self.do({"type": "renumber", "card_ids": fresh})
        return bool(fresh)

    @classmethod
    def view(cls, state: GameState, actor: str, info: CardInfo) -> Plan:
        """A read-only plan over ``state`` itself (not a copy), for hints that need selectors and
        derived characteristics. It can't carry out anything: ``do`` always refuses."""
        plan = cls.__new__(cls)
        plan.state, plan.actor, plan.info, plan.rng = state, actor, info, None
        plan.steps, plan.max_steps, plan.hold = [], 0, None
        plan.probe_903 = None
        return plan

    @property
    def rules(self) -> RulesState:
        assert self.state.rules is not None
        return self.state.rules

    def do(self, payload: dict[str, Any], *, actor: str | None = None, departure_before: DepartureBefore | None = None) -> A.Action:
        """Resolve and apply one table action on the scratch copy, and record it."""
        if payload.get("type") in UNREAD_STEPS:  # (big boards: a log line changes nothing a kept read pass read)
            return self._do(payload, actor=actor, departure_before=departure_before)
        self.writes = getattr(self, "writes", 0) + 1  # (a kept read pass is for the table as it was: ``reading``)
        try:
            return self._do(payload, actor=actor, departure_before=departure_before)
        finally:
            self.writes += 1

    def _do(self, payload: dict[str, Any], *, actor: str | None = None, departure_before: DepartureBefore | None = None) -> A.Action:
        from app.game.engine import HANDLERS  # the game engine imports resolve → this module
        from app.game.resolve import resolve
        from app.rules import (
            graveyard_order,  # (-- graveyard order (wave 40C) -- 404.3: graveyard_order → plan)
        )

        if len(self.steps) >= self.max_steps:
            raise ActionError("The rules engine stopped: too many steps for one action")
        if payload.get("type") == "rules_mana" and payload.get("sacrifice") and "sacrifice_moved" not in payload:
            return self._sacrifice_for_mana(payload, actor)
        from app.rules import (
            token_stacks,  # -- engine token stacks -- a stack changes only as N identical members (docs/TOKEN_STACKS.md)
        )

        token_stacks.guard(self, payload)
        if payload.get("type") in ("tap", "rules_mana") and self.state.rules is not None and self.state.rules.planar_more3_f2.get("ood"):
            from app.rules import (
                planar_more3,  # -- planechase more 3 (wave F2) -- Ood Sphere: "can't become tapped unless they're being declared as attackers"
            )

            payload = planar_more3.tap_guard(self, payload)
        if payload.get("type") in ("tap", "rules_mana") and (payload.get("tapped") is not False or payload.get("type") == "rules_mana"):  # -- cards (wave 110I) -- Illusionary Mask: a creature it cast face down is turned face up instead of becoming tapped
            from app.rules import wave110i_cards

            wave110i_cards.mask_flip(self, payload.get("tap") or () if payload["type"] == "rules_mana" else [c for c in payload.get("card_ids") or () if c in self.state.cards and not self.state.cards[c].tapped])
        if payload.get("type") in ("life", "rules_damage"):  # -- life total replacement (wave 110J) -- Enduring Angel (614.1a)
            from app.rules import wave110j_angel

            payload, after = wave110j_angel.rewrite(self, payload, actor)
            if after:
                done = self.do(payload, actor=actor, departure_before=departure_before)
                wave110j_angel.run_after(self, after, actor)
                return done
        if payload.get("type") in ("move", "mill"):
            # Zone-change replacement effects (614): unearth's "exile it instead", "If ~ would die,
            # exile it instead", Rest in Peace-like statics, madness, 903.9b — app/rules/replacements.py
            from app.rules.replacements import (
                kept_counters,  # (-- counters (wave 51E) -- Skullbriar)
                replace_move,  # (replacements → plan for type hints only)
            )

            payload = kept_counters(self, graveyard_order.unordered(self, replace_move(self, payload, actor)))
        if payload.get("type") in ("move", "mill", "put_top_face_down"):
            payload = {**payload, "keep_ids": True}  # (renumber_face_down)
        if payload.get("type") == "move":  # (the log: a creature put into a graveyard from the battlefield "dies", 700.4)
            died = [cid for cid in payload.get("card_ids") or [] if (c := self.state.cards.get(cid)) is not None
                    and c.zone.endswith(":battlefield") and self.ch(c).is_creature]
            payload = {**payload, "died": died} if died else payload
        if payload.get("type") == "rules_sync" and self.renumber_face_down():
            payload = {**payload, "rules": self.rules.model_dump(mode="json")}  # (the ids changed)
        from app.rules import payment_card_facts, stickers101

        payload = stickers101.prepare_move(self, payload)
        payment_card_facts.freeze_departures(self, payload)
        action = A.parse_action(payload, engine=True, objects=len(self.state.cards))  # (-- engine-sized steps -- bounded by the table)
        resolved = resolve(self.state, action, actor=actor or self.actor, cards=self.info, rng=self.rng, trusted=True, shuffle_retained=self.shuffle_retained)
        leaving = self._battlefield_lki(payload)
        # -- last cards (wave 110J) -- Titania's Song: the set its effect continues for
        from app.rules import wave110j_song

        songs110j = wave110j_song.before(self, payload) if payload.get("type") == "move" else []
        before = capture(self.state) if resolved.type != "renumber" else None
        if before is not None:  # (the turn log: what a permanent was as it left, layers applied)
            before.types = self._battlefield_types(payload)
            from app.rules import graveyard_return57

            graveyard_return57.freeze_attachments(self, before)
            if departure_before is not None:
                for cid in payload.get('card_ids') or []:
                    frozen = departure_before.snapshots.get(cid)
                    current = self.state.cards.get(cid)
                    if frozen is None or current is None or self.oid(current) != frozen.object_id or current.zone != frozen.zone:
                        raise ActionError('A prepared simultaneous departure lost its original object')
                    before.types[cid] = departure_before.types[cid]
        entered_before = (self.state.turn.number, len(self.rules.turn_log.entered)) if self.state.rules else None
        gy_seen = graveyard_order.before(self, payload)
        from app.rules import world_durations80

        world_before80 = world_durations80.before(self) if resolved.type != 'rules_sync' else None
        from app.rules import loss_sources

        harmed = loss_sources.before(self) if resolved.type in loss_sources.HARM_STEPS and self.state.rules is not None else None
        HANDLERS[resolved.type](self.state, resolved)
        if harmed is not None:  # -- loss sources -- who lowered a life total or gave poison counters
            loss_sources.after(self, resolved, harmed)
        if self.state.planechase is not None:  # -- planechase automation -- the face-up card's object follows the planar controller (311.5)
            from app.game.handlers import planechase

            planechase.sync(self.state)
        if resolved.type in token_stacks.NEW_OBJECT_STEPS and getattr(self, "stack_watch", False):
            token_stacks.check_new(self)  # -- engine token stacks -- an object that may see a stack appeared, or control changed
        if resolved.type not in UNREAD_STEPS:
            self.writes += 1
        if before is not None and self.began is not None:
            for cid, zone in before.zones.items():
                if (c := self.state.cards.get(cid)) is not None and zone_name(zone) != zone_name(c.zone):
                    was, self.began[cid] = self.began.get(cid, False), down_public(c)
                    self.moved[cid] = self.moved.get(cid, False) or seen_move(zone, c.zone, was)
        self.rules.cause110g = self.cause110g
        self.rules.craft110b = self.craft110b
        track(self.state, before, actor=resolved.actor or None, group=getattr(resolved, "group", 0),
              put_by=wither_put_by(resolved), declared=getattr(resolved, "declared", False),
              non_discard=bool(getattr(resolved, "non_discard", False)))  # (5H, 7C, 17D; 45C: the attack declaration's tap)
        if departure_before is not None:
            for cid in payload.get('card_ids') or []:
                frozen = departure_before.snapshots[cid]
                if frozen.object_id in self.rules.lki:
                    self.rules.lki[frozen.object_id] = frozen.model_copy(deep=True, update={'turn': self.state.turn.number})
                leaving.pop(frozen.object_id, None)
        if songs110j:
            wave110j_song.after(self, songs110j)
        if world_before80 is not None:
            world_durations80.after(self, world_before80)
        if self.rules.madness_declined:
            from app.rules import discarded_references

            discarded_references.observe(self, payload)
        if gy_seen is not None:  # (wave 40C) two or more cards into one graveyard at once: its owner may arrange them (404.3)
            graveyard_order.after(self, gy_seen)
        if entered_before is not None:  # -- refused modal/conditional (wave 3R1) -- what entered was, as it entered (608.2i)
            log = self.rules.turn_log
            for entry in log.entered[entered_before[1] if log.turn == entered_before[0] else 0:]:
                card = self.state.cards.get(entry.card)
                entry.via = self.put_via
                if entry.types is None and card is not None and self.oid(card) == entry.object_id:
                    now = self.ch(card)
                    entry.types, entry.subtypes = sorted(now.types), sorted(now.subtypes)
                    entry.colors = sorted(now.colors)
                    entry.keywords83 = sorted(now.keywords)
        for oid, (pt, abilities, keywords, traits, base, goaded) in leaving.items():  # last known information (608.2h)
            snap = self.rules.lki.get(oid)
            if snap is not None:
                if pt is not None:  # power / toughness
                    snap.power, snap.toughness = pt
                if base is not None:  # (wave 30J) and the base ones, 208.4b
                    snap.base_power, snap.base_toughness = base
                # -- quoted grants (wave 2D) -- its abilities, keywords and types as they last existed (603.10a)
                snap.abilities, snap.keywords, snap.traits = abilities, keywords, traits
                snap.goaded = sorted(goaded)  # (-- goad (wave 48D) -- 701.15b)
        self.state.renames().clear()
        self.steps.append(resolved.model_dump(mode="json"))
        if payload.get("type") == "rules_mana" and self.rules.kept_mana:  # -- refused copy/mana (wave 3R3) --
            from app.rules.kept_mana import clamp  # (never more kept than the pool holds)

            clamp(self.state)
        return resolved

    def _sacrifice_for_mana(self, payload: dict[str, Any], actor: str | None) -> A.Action:
        """-- rakdos loops (finding 3) -- a card sacrificed to pay a mana ability's cost (605.3b, 602.2b → 601.2h) is put into its owner's
        graveyard like any other: the zone-change replacements apply (614.1a: Yawgmoth's Will's "If a card would be put into your
        graveyard from anywhere this turn, exile that card instead", Rest in Peace, unearth). The ``rules_mana`` step sacrifices it (the
        sacrifice event, 701.21a) and the move step after it carries it, through replacements.replace_move as every move does. A token
        (111.7) and a card no replacement applies to go on as before, in the one step."""
        from app.rules import replacements

        moved = [cid for cid in payload["sacrifice"] if (c := self.state.cards.get(cid)) is not None and not c.is_token
                 and c.zone.endswith(":battlefield") and replacements.zone_candidates(self, c)]
        done = self._do({**payload, "sacrifice_moved": moved}, actor=actor)
        for owner in dict.fromkeys(self.state.cards[cid].owner for cid in moved):
            self.do({"type": "move", "card_ids": [cid for cid in moved if self.state.cards[cid].owner == owner],
                     "to": {"player": owner, "zone": "graveyard"}}, actor=actor)
        return done

    def freeze_departures(self, card_ids: list[str]) -> DepartureBefore:
        """Capture native physical and layered facts before a simultaneous packet starts.

        Only departures consume these facts; resource tracking and replacement actions
        continue using their own immediate before-state. No client action accepts this receipt.
        """
        from app.game.rules_state import copy_recipe_of
        from app.rules import graveyard_return57

        before = capture(self.state)
        assert before is not None
        payload = {'card_ids': card_ids}
        before.types = self._battlefield_types(payload)
        graveyard_return57.freeze_attachments(self, before)
        layered = self._battlefield_lki(payload)
        result = DepartureBefore(types=before.types)
        for cid in card_ids:
            snap = before.snaps[cid]
            snap.copy_recipe = copy_recipe_of(self.rules, snap.object_id)
            snap.attached = [c for c, s in before.fields() if s.attached_to == cid]
            snap.attached_objects = {c: s.object_id for c, s in before.fields() if s.attached_to == cid}
            snap.attached_objects_known = True
            if (facts := layered.get(snap.object_id)) is not None:
                pt, abilities, keywords, traits, base, goaded = facts
                if pt is not None:
                    snap.power, snap.toughness = pt
                if base is not None:
                    snap.base_power, snap.base_toughness = base
                snap.abilities, snap.keywords, snap.traits = abilities, keywords, traits
                snap.goaded = sorted(goaded)
            result.snapshots[cid] = snap
        return result

    def target_arrows(self, source: str, ids: Any, *, actor: str | None = None) -> None:
        """-- target limits (wave 29C) -- the arrows from a spell or ability to its targets: one arrow points at up to 20 objects
        (``CreateArrow``), so a spell with more targets ("up to X target …", "any number of target …") gets several. (review 29C: arrows only
        show the targets: past ``ENGINE_ARROWS`` on the table none are added, as the table refuses more than 200 and that would refuse the
        cast or the resolution itself)"""
        # (-- cast keywords (wave 43D) -- a target paid as a cost, "Kicker—Sacrifice an artifact or Goblin." with the Goblin chosen as the target (Goblin
        # Barrage's ruling), is a token that ceased to exist (111.7): no arrow to a thing that isn't on the table)
        ids = [i for i in dict.fromkeys(ids) if i in self.state.cards or i in self.state.players]
        for i in range(0, len(ids), ARROW_TARGETS):
            if len(self.state.arrows) >= ENGINE_ARROWS:
                return
            self.do({"type": "create_arrow", "source": source, "targets": ids[i:i + ARROW_TARGETS], "kind": "target"}, actor=actor)

    def _battlefield_types(self, payload: dict[str, Any]) -> dict[str, list[str]]:
        """Card types (layers applied) of the permanents a step may move off the battlefield: "a
        creature died this turn" asks what it was as it last existed there (608.2i, 700.4) — an
        animated land or a crewed Vehicle was a creature, whatever its printed types."""
        out: dict[str, list[str]] = {}
        with self.reading():  # (big boards: one read pass for a step of many cards, not the statics table's key once per card)
            for cid in payload.get("card_ids") or []:
                card = self.state.cards.get(cid) if isinstance(cid, str) else None
                if card is not None and card.zone.endswith((":battlefield", ":graveyard")):  # (-- wave 110O -- a graveyard card's printed types: "a creature card left your graveyard")
                    out[cid] = sorted(self.ch(card).types)
        return out

    def _battlefield_lki(self, payload: dict[str, Any]) -> dict[str, tuple[Any, Any, Any, Any, Any, Any]]:
        """What a step may move off the battlefield or real spell stack looks like right now: the current power /
        toughness of the creatures (608.2h) and — quoted grants, wave 2D — the abilities, keywords
        and types of any permanent when they differ from the printed ones (603.10a: abilities that
        trigger as it leaves look back at the abilities it had; 700.4: an animated land dies as a
        creature)."""
        from app.rules import granted  # (granted → plan for type hints only)

        out: dict[str, tuple[Any, Any, Any, Any, Any, Any]] = {}
        with self.reading():  # (big boards: one read pass for a step of many cards)
            for cid in payload.get("card_ids") or []:
                card = self.state.cards.get(cid) if isinstance(cid, str) else None
                if card is not None and (card.zone.endswith(":battlefield") or (card.zone == 'stack' and card.ability is None)):
                    now = self.ch(card)
                    abilities, keywords, traits = granted.last_existed(chars.of(card, self.info), now)
                    goaded = {r[7:] for r in now.imposed if r.startswith("goaded:")}  # -- goad (wave 48D) -- (keyword_actions.GOADED, not imported: it would be a cycle for mypy) 701.15b, 608.2h: a goaded creature that dies was goaded as it last existed
                    if now.pt is not None or abilities is not None or keywords is not None or traits is not None or goaded:
                        out[self.oid(card)] = (now.pt, abilities, keywords, traits, now.base_pt, goaded)
        return out

    def note(self, message: str, card_ids: list[str] | tuple[str, ...] = (), *, actor: str | None = None) -> None:
        from app.game.ops import shown  # (review 18F: a granter is read as its name, never its object id)

        text, ids = shown(self.state, message), list(card_ids)
        if len(ids) > LOG_CARDS or len(text) > LOG_TEXT:
            # -- long log lines (soak gaps4) -- a log line names at most 20 cards in 500 characters (A.RulesLog): Brand taking back 25
            # permanents named them all and failed the whole cast. The line keeps its first 20 cards and is cut short; its face-down names
            # are masked first against every card it is about (708.5), as the full line would have been.
            from app.game.visibility import mask_face_down

            text, ids = mask_face_down(self.state, text, refs=ids), ids[:LOG_CARDS]
            text = text if len(text) <= LOG_TEXT else text[: LOG_TEXT - 1] + "…"
        self.do({"type": "rules_log", "text": text, "card_ids": ids}, actor=actor)

    def ch(self, card: CardInstance) -> Characteristics:
        """Current characteristics: printed, then continuous effects in layer order."""
        from app.rules.layers import derive  # layers → plan (type hints only)

        return derive(self.state, card, chars.of(card, self.info), self.info)

    def reading(self) -> Any:
        """A read pass over this table (``reads``) for a block that only reads it: ``with plan.reading(): ...``. On a big table the pass
        is kept and used again by the next block that finds the table exactly as it was (``_mark``), so a run of checks between two
        changes derives each permanent once, not once per check."""
        from app.rules import read_pass

        if (cur := read_pass.current(self.state, self.info)) is not None:  # (already inside one: nothing to compare)
            return read_pass.enter(cur)
        mark = self._mark()
        kept = getattr(self, "_kept", None)
        if mark is not None and kept is not None and kept[0] == mark and kept[1].state is self.state and kept[1].info is self.info \
                and read_pass.unchanged(kept[1]):  # (big boards round 3: and the WATCHED rules fields the pass read)
            return read_pass.enter(kept[1])
        sc = read_pass.ReadPass(self.state, self.info)
        if mark is not None:
            sc.seen = {}  # (big boards round 3: it notes the WATCHED rules fields it reads)
            self._kept = (mark, sc)
        return read_pass.enter(sc)

    def _mark(self) -> tuple[Any, ...] | None:
        """What a kept read pass is good for: this table object, the number of table actions carried out on it (every change to the
        cards, zones, players and turn goes through ``do``), and the rules state, compared whole (it is changed in place throughout the
        engine; only who has priority, who passed and Grip of Chaos's look at the stack are left out: no characteristic and no question a
        pass keeps reads them). None: a table too small for the comparison to pay. (-- big boards round 3 -- the WATCHED rules fields are
        compared apart, only those the kept pass read: read_pass.unchanged.)"""
        r = self.state.rules
        if r is None or len(self.state.cards) < READ_REUSE_FROM:
            return None
        return (id(self.state), getattr(self, "writes", None), _RULES_JSON.to_json(r, exclude=MARK_EXCLUDES, warnings=False),
                tuple(p.model_dump_json() for p in self.state.players.values()))

    def prefs(self, player: str) -> PlayerPrefs:
        """A player's preferences, created on first change (so they're saved with the rules state)."""
        prefs = self.rules.prefs.get(player)
        if prefs is None:
            prefs = self.rules.prefs[player] = PlayerPrefs()
        return prefs

    @property
    def options(self) -> AutomationOptions:
        return self.state.settings.automation_options

    def oid(self, card: CardInstance | str) -> str:
        """The rules object a physical card currently is (it changes on every zone change)."""
        return self.rules.object_id(card if isinstance(card, str) else card.id)

    def in_game(self, card: CardInstance) -> bool:
        """Not left behind by a player who left the game (their side of the table stays as a record)."""
        live = self.live()
        return card.owner in live and card.controller in live

    def manual(self, card: CardInstance) -> bool:
        """Is this card taken out of automation (right-click → Automation → Manual)?"""
        return self.rules.card_mode(card.id) == "manual"

    # -- table helpers ---------------------------------------------------------------
    def name(self, player: str) -> str:
        return self.state.players[player].name

    @property
    def active(self) -> str:
        return self.state.turn.active_player

    @property
    def turn_player(self) -> str:
        """Who makes the active player's choices: the active player, or — when they have left the
        game and their turn goes on without them (800.4j) — the next player in turn order (800.4h)."""
        return self.active if self.active in self.live() else self.after(self.active)

    def has_active_player(self) -> bool:
        """False while a turn goes on without its active player, who left the game (800.4j)."""
        return self.active in self.live()

    def live(self) -> list[str]:
        return live_players(self.state)

    def apnap(self) -> list[str]:
        """Live players in APNAP order (101.4): the active player, then the others in turn order."""
        order = self.state.turn_order()
        live = set(self.live())
        start = order.index(self.active) if self.active in order else 0
        return [p for i in range(len(order)) if (p := order[(start + i) % len(order)]) in live]

    def after(self, player: str) -> str:
        """The next live player after ``player`` in turn order."""
        order = self.state.turn_order()
        live = set(self.live())
        start = order.index(player) if player in order else -1
        for i in range(1, len(order) + 1):
            p = order[(start + i) % len(order)]
            if p in live:
                return p
        return player

    def left(self, player: str) -> str:
        """-- planechase more (wave E1) -- The next live player seated to ``player``'s left: the default turn order proceeds clockwise
        (103.1, 101.4: "usually the player seated to the active player's left"), so the seats in order — a reversed turn order (Aeon Engine,
        Time Distortion) doesn't move anyone's seat."""
        order = list(self.state.seat_order)
        live = set(self.live())
        start = order.index(player) if player in order else -1
        for i in range(1, len(order) + 1):
            p = order[(start + i) % len(order)]
            if p in live:
                return p
        return player


_R = TypeVar("_R")


def reads(fn: Callable[..., _R]) -> Callable[..., _R]:
    """-- read passes (repeat speed) -- for a function of a Plan that only reads the table: one read pass for the whole call
    (read_pass.scope), so each permanent is derived once and the statics table is read once, not once per permanent. Without it, a
    scan over the battlefield costs the square of its size, which made REPEAT of a token maker slow as the tokens piled up."""
    @functools.wraps(fn)
    def run(plan: Plan, *args: Any, **kw: Any) -> _R:
        with plan.reading():
            return fn(plan, *args, **kw)
    return run


def live_players(state: GameState) -> list[str]:
    out = set(state.rules.conceded) | set(state.rules.lost) if state.rules else set()
    return [p for p in state.seat_order if not state.players[p].left and p not in out]


def require_no_decision(plan: Plan) -> None:
    d = plan.rules.decision
    if d is not None and d.player == plan.actor:
        raise ActionError(f"Answer your question first: {d.prompt}")
    if d is not None:
        raise ActionError(f"Waiting for {plan.name(d.player)}: {d.prompt}")


def require_priority(plan: Plan) -> None:
    if plan.rules.draw_reason is not None:
        raise ActionError("The game is over: draw")
    if plan.rules.winner is not None:
        raise ActionError(f"The game is over: {plan.name(plan.rules.winner)} won")
    holder = plan.rules.priority
    if holder != plan.actor:
        raise ActionError("You don't have priority" + (f" ({plan.name(holder)} does)" if holder else ""))


def decide(plan: Plan, *, player: str, kind: str, prompt: str, options: list[DecisionOption], resume: dict[str, Any],
           min_choices: int = 1, max_choices: int = 1, source: CardInstance | None = None,
           memory_key: str | None = None, memory_context: str = "", display: dict[str, Any] | None = None, decider: str | None = None,
           blind: bool = False) -> None:
    from app.game.ops import shown  # (review 18F: a granter is read as its name)

    if min_choices > A.MAX_OPTION_IDS:  # -- answerable decisions -- an answer names at most this many options: no answer could ever be accepted
        # (no prompt text: the refusal reaches whoever acted, who may not be the decision's player)
        raise ActionError(f"A choice this needs would take {min_choices} picks, more than one answer can name "
                          f"({A.MAX_OPTION_IDS}). Pause automation and do it by hand with the table tools.")
    from app.rules import answer_pages

    if answer_pages.needs_pages(kind, options, max_choices):
        # -- gaps E -- an "up to" question whose answer may need more than one answer can name: only answer_pages.choose may ask it
        # (a page at a time); asked here, every pick past MAX_OPTION_IDS would be silently out of reach
        raise ActionError(f"A choice this needs could take up to {max_choices} picks, more than one answer can name "
                          f"({A.MAX_OPTION_IDS}). Pause automation and do it by hand with the table tools.")
    if source is None and isinstance(ctx := resume.get("ctx"), dict) and isinstance(sid := ctx.get("stack_id"), str):
        # -- second pass S5 -- a choice made while a spell or ability resolves (Delirium Skeins: "Discard three cards") is about that object,
        # still on the stack (608.2): the decision names it, so the prompt can show its card (display only)
        held = plan.state.cards.get(sid)
        source = held if held is not None and held.zone == "stack" else None
    source_id = source.id if source is not None and publicly_visible(plan.state, source) else None
    options = [o.model_copy(update={"label": shown(plan.state, o.label)}) if "‹" in o.label else o for o in options]
    plan.rules.decision = Decision(
        id=secrets.token_hex(6), player=player, kind=kind, prompt=shown(plan.state, prompt)[:300], options=options,  # type: ignore[arg-type]
        min_choices=min_choices, max_choices=max_choices, source_id=source_id,
        resume={**resume, **({"zero_modes_object": plan.locked_zero_modes} if plan.locked_zero_modes else {})},
        memory_key=memory_key, memory_context=memory_context, display=display,
        # -- controlling another player (wave 18H) -- 723.5: who makes this choice for ``player`` (None: they do)
        decider=(by if (by := decider or controller_of(plan.state, player)) != player else None), blind=blind,
    )
    plan.rules.priority = None
