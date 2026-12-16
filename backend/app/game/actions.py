"""Game actions (the only way game state changes).

Every action is a pydantic model discriminated by ``type``. Clients send *intents*: the
server fills ``actor`` from the connection and computes ``r`` (the resolved, deterministic
data such as shuffle orders, dice results and new object ids) in ``resolve.py``. Any
client-supplied ``actor``/``r`` is discarded. Applying a resolved action is deterministic, so
replaying the action list reproduces the game exactly (the basis of undo/redo).
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.game.macros import MacroDef
from app.game.rules_state import EntryCharacteristics, ObjectSnapshot
from app.game.state import (
    PHASES,
    PLAYER_ZONES,
    STACK,
    AttackTarget,
    BattlefieldRow,
    PlanarCard,
    Playmat,
    TokenDef,
)
from app.textutil import clean_text

Id = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9:_\-]+$")]
# -- engine-sized steps -- a list limit that bounds what a client may send. A step the rules engine builds itself (Plan.do) and its replay
# (handlers.rules.replay_steps) validate with ENGINE as the context and aren't bound by it: the engine's own move of 317 face-down cards
# (Doomsday Excruciator at a four-player table, then one renumber step: 406.3, 708.5) must never fail its own size check.
ENGINE: dict[str, bool] = {"engine": True}
# -- engine-sized steps -- an engine step has no client limit, but it is bounded by the table it names: at most the larger of ENGINE_CAP
# and the number of objects on the table (``objects``: the cards and tokens there, ``engine_context``). A step the engine builds lists
# the table's own objects, so a live table is never refused, however many tokens it made (many creations of up to 256 separate tokens
# each, then one wipe); a save or a package from outside replays its recorded steps against the table they rebuild, so a crafted step
# can't run a list longer than the table it is replayed on (it fails to validate, and a save drops its undo history and loads the table
# from its saved state, app/storage/saves.py). 20,000 is far past any table's seated cards (6 seats, app/game/handlers/dummy.py
# MAX_SEATS, of 600-card decks, app/multiplayer/lobby.py: 3,600), so a small table is never near the bound. (Every client cap is
# below it: 5,000 at most.)
ENGINE_CAP = 20_000


def engine_context(objects: int = 0) -> dict[str, Any]:
    """The validation context of an engine step (``ENGINE``) on a table of ``objects`` objects: its lists may name up to the larger of
    ENGINE_CAP and ``objects`` items."""
    return {**ENGINE, "objects": objects}


def client_cap(limit: int) -> BeforeValidator:
    """At most ``limit`` items in what a client sends (checked before the items are validated); in a step the engine built, the larger of
    that, ENGINE_CAP and the table's objects (``engine_context``)."""

    def check(value: Any, info: ValidationInfo) -> Any:
        context = info.context or {}
        most = max(limit, ENGINE_CAP, int(context.get("objects") or 0)) if context.get("engine") else limit
        if isinstance(value, (list, tuple)) and len(value) > most:
            raise PydanticCustomError("too_long", "List should have at most {max_length} items, not {actual_length}",
                                      {"field_type": "List", "max_length": most, "actual_length": len(value)})
        return value

    return BeforeValidator(check)


def client_range(low: int, high: int) -> BeforeValidator:
    """A whole number a client sends lies in ``low``..``high``; a step the engine built isn't bound by it (an instruction's amount is
    whatever the rules made it: Mossborn Hydra doubling 400,000 counters puts 400,000 more, as one event, 122.6)."""

    def check(value: Any, info: ValidationInfo) -> Any:
        if not (info.context or {}).get("engine") and isinstance(value, int) and not low <= value <= high:
            raise PydanticCustomError("out_of_range", "Input should be between {low} and {high}", {"low": low, "high": high})
        return value

    return BeforeValidator(check)


# -- engine-sized recorded fields -- an action read back from a save or a journal (``parse_recorded``): what the client sent is checked
# as it was when sent (client limits), and only the server-filled resolution (``r`` of cascade, reveal until, fetch, discard at random:
# resolve() wipes whatever a client put there, so a recorded one is always the server's own) is engine-sized.
RECORDED: dict[str, bool] = {"recorded": True}


def server_filled(model: str) -> BeforeValidator:
    """A server-filled field holding a ``model``: engine-sized when a recorded action is read back (RECORDED), client-sized otherwise."""

    def check(value: Any, info: ValidationInfo) -> Any:
        if isinstance(value, dict) and (info.context or {}).get("recorded"):
            return globals()[model].model_validate(value, context=engine_context(int((info.context or {}).get("objects") or 0)))
        return value

    return BeforeValidator(check)


IdList = Annotated[list[Id], Field(min_length=1), client_cap(250)]
Ids250 = Annotated[list[Id], client_cap(250)]
ZoneName = Literal[
    "library", "hand", "battlefield", "graveyard", "exile", "command", "sideboard", "companion", "foretell", "setaside", "phased",
    "attractions", "stack",
]
Coord = Annotated[float, Field(ge=-100000, le=100000)]
MAX_AMOUNT = 2**31 - 1  # an amount to divide (damage, counters): a power can double far past any table limit
# Target groups (601.2c): how many of ``targets`` belong to each group, in printed order; and the
# division (601.2d) of each divided group with two or more targets, amount per target in order.
# -- target limits (wave 29C) -- the most targets one target group takes: the limit of the Choose action's options (a group's targets are
# chosen with one), so "up to X target …" / "any number of target …" aren't cut at 20 for casts and activations. (review 29C) An intent
# carries every group's targets: up to MAX_TARGETS for each of its MAX_GROUPS groups ("Target creature you control … each of X target
# creatures": X + 1 in all)
MAX_TARGETS = 250
# -- answerable decisions -- the most options one answer names (Choose.option_ids): a decision never needs more picks (rules.plan.decide)
MAX_OPTION_IDS = 250
MAX_GROUPS = 10
TargetCounts = Annotated[list[Annotated[int, Field(ge=0, le=MAX_TARGETS)]], Field(max_length=MAX_GROUPS)]
Division = Annotated[list[Annotated[int, Field(ge=1, le=MAX_AMOUNT)]], Field(max_length=MAX_TARGETS * MAX_GROUPS)]
FaceDownKind = Literal["generic", "morph", "disguise", "manifest", "cloak", "exile"]
assert set(PLAYER_ZONES) | {STACK} == set(ZoneName.__args__)  # type: ignore[attr-defined]


class ZoneRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    player: Id | None = None  # defaults to the card owner / actor where sensible
    zone: ZoneName


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: str = ""  # set by the server
    ts: float = 0.0  # set by the server
    # -- quick undo request -- set by the server as it records the action: hidden information or a random outcome it showed
    # (a category, never a card), so taking it back asks the table first (app/game/undo_requests.py)
    shown: Literal["draw", "search", "look", "reveal", "library", "random"] | None = Field(default=None, exclude_if=lambda v: v is None)


# --- resolved payloads --------------------------------------------------------------
class ShuffleData(BaseModel):
    perm: list[int]  # new_order[i] = old_order[perm[i]]
    new_ids: list[str]  # fresh ids for the shuffled cards, in new order
    retained_indices: list[int] = Field(default_factory=list, exclude_if=lambda value: not value)  # Server-owned same-instruction library placements (701.24g).


class NewIds(BaseModel):
    ids: list[str]


class MoveData(BaseModel):
    positions: dict[str, tuple[float, float]] = Field(default_factory=dict)  # card id -> battlefield x, y
    destinations: dict[str, str] = Field(default_factory=dict)  # card id -> zone key or "delete" (resolve_top)


class DiceData(BaseModel):
    results: list[int]


# --- zone / library actions --------------------------------------------------------
class Draw(Base):
    type: Literal["draw"] = "draw"
    player: Id | None = None
    count: int = Field(default=1, ge=1, le=100)
    from_bottom: bool = False  # -- (wave 110B) -- River Song: "You draw cards from the bottom of your library rather than the top." (121.1: the bottom card first)


class Move(Base):
    type: Literal["move"] = "move"
    sticker_recipients101: dict[str, str] | None = None  # Original merged component retaining stickers (123.5c).
    non_discard: bool = False  # Explicit non-discard hand moves (zone exchanges), retained by replay.
    card_ids: IdList
    to: ZoneRef
    position: Literal["top", "bottom"] | None = None  # for ordered zones; default: top (library: top)
    library_positions: dict[Id, Literal["top", "bottom"]] | None = None  # simultaneous mixed library destinations
    library_order: list[Id] | None = None  # private physical-card order, including merged components
    index: int | None = Field(default=None, ge=0, le=10000)  # explicit position (library: from top)
    x: Coord | None = None
    y: Coord | None = None
    face_down: bool | None = None
    blind: bool = False  # face-down exile without permission for anyone to look (406.3a)
    face_down_kind: FaceDownKind | None = None  # morph / disguise / manifest / cloak …
    face_down_as: str | None = Field(default=None, max_length=80)  # -- hidden exile (wave 18A) -- 708.2a: see FaceDown
    tapped: bool = False  # enters the battlefield tapped (a replacement effect, not a tap afterwards)
    # Permanents entering the battlefield at once (one event, 603.6a / 614.12) whose replacements
    # differ: the ones among them that enter tapped, and whose battlefield each enters (default: ``to``)
    # Prepared simultaneous zone changes whose individual destinations differ.
    routes: dict[Id, ZoneRef] | None = None
    tapped_ids: Ids250 | None = None
    controllers: dict[Id, Id] | None = None
    entry_characteristics: dict[Id, EntryCharacteristics] | None = None
    # -- transform (wave 11A) -- 712.14a: the double-faced cards among them that enter the battlefield transformed (back face up)
    back_ids: Ids250 | None = None
    flipped_ids: Ids250 | None = None  # -- flip (wave 110I) -- 710: the flip cards among them that enter the battlefield flipped
    # -- merged permanents (wave 18D) -- 903.9c: a merged or melded commander put into the command zone instead of its owner's hand or
    # library: the zone ("hand" / "library") every card of it that isn't a commander goes to
    rest_zone: Literal["hand", "library"] | None = None
    # -- counters (wave 51E) -- the cards among them whose counters stay on as they move (Skullbriar: server-built by the rules engine, 122.2)
    keep_counters: Ids250 | None = None
    r: MoveData | None = None
    keep_ids: bool = False  # server-built: the rules engine renumbers the face-down cards when its intent is complete (Renumber)
    died: Ids250 | None = None  # server-built by the rules engine: the creatures among them (the log says "dies", 700.4)


class SetPosition(Base):
    type: Literal["set_position"] = "set_position"
    moves: Annotated[list[tuple[Id, Coord, Coord]], Field(min_length=1), client_cap(250)]
    with_attachments: bool = True  # attached cards follow their host (hold a modifier to move only the host)
    # -- saved rows -- server-filled: card name -> the row its owner just moved it into (None: back to its type's row)
    learned_rows: dict[str, BattlefieldRow | None] | None = None


class Shuffle(Base):
    type: Literal["shuffle"] = "shuffle"
    player: Id | None = None
    zone: Literal["library", "hand", "graveyard", "exile"] = "library"
    # -- review (sys 18A) -- only these cards of the zone (a face-down pile, 406.3): they swap places among themselves, re-keyed
    card_ids: Ids250 | None = None
    r: ShuffleData | None = None


class Mill(Base):
    type: Literal["mill"] = "mill"
    player: Id | None = None
    count: int = Field(default=1, ge=1, le=500)
    to: Literal["graveyard", "exile"] = "graveyard"
    face_down: bool = False
    blind: bool = False  # -- hidden exile (wave 18A) -- an effect exiled it face down: nobody has looked at it (state.CardInstance.unseen)
    keep_ids: bool = False  # (see Move)


class Mulligan(Base):
    type: Literal["mulligan"] = "mulligan"
    player: Id | None = None
    draw: int = Field(default=7, ge=0, le=20)
    r: ShuffleData | None = None


class PutTopFaceDown(Base):
    """Manifest / cloak: the top N cards of a library onto the battlefield face down."""

    type: Literal["put_top_face_down"] = "put_top_face_down"
    player: Id | None = None  # whose library (default: yours); they enter under your control
    count: int = Field(default=1, ge=1, le=20)
    kind: Literal["manifest", "cloak", "generic"] = "manifest"
    r: MoveData | None = None
    keep_ids: bool = False  # (see Move)


class MulliganTake(Base):
    """Pregame: reject the current hand and draw a new one under the table's mulligan policy."""

    type: Literal["mulligan_take"] = "mulligan_take"
    player: Id | None = None
    card_ids: list[Id] | None = Field(default=None, max_length=20)  # partial mulligan (if the policy allows it)
    r: ShuffleData | None = None


class MulliganKeep(Base):
    type: Literal["mulligan_keep"] = "mulligan_keep"
    player: Id | None = None
    r: ShuffleData | None = None  # final shuffle of set-aside cards (if the policy asks for one)
    opening: list[dict[str, Any]] | None = None  # -- opening hand (wave 18C) -- 103.6: the compiled first opening-hand decision


class MulliganBottom(Base):
    """Put exactly the required number of cards from the kept hand on the bottom, in this order."""

    type: Literal["mulligan_bottom"] = "mulligan_bottom"
    player: Id | None = None
    card_ids: Annotated[list[Id], Field(min_length=1, max_length=20)]
    r: ShuffleData | None = None
    opening: list[dict[str, Any]] | None = None  # (wave 18C)


class MulliganPowder(Base):
    """Pregame: "Any time you could mulligan and Serum Powder is in your hand, you may exile all the cards from your hand, then draw that
    many cards." (103.5b; not a mulligan)."""

    type: Literal["mulligan_powder"] = "mulligan_powder"
    player: Id | None = None
    card_id: Id
    verified: bool = False  # set by the server: the card really has that ability


class MulliganFinish(Base):
    """Host override: end the opening-hand phase now (undecided players keep what they hold)."""

    type: Literal["mulligan_finish"] = "mulligan_finish"
    opening: list[dict[str, Any]] | None = None  # (wave 18C)


class Reveal(Base):
    type: Literal["reveal"] = "reveal"
    card_ids: IdList
    to: list[Id] | None = None  # None = everyone


class Hide(Base):
    type: Literal["hide"] = "hide"
    card_ids: IdList
    viewers: list[Id] | None = Field(default=None, exclude_if=lambda value: value is None)


class LookTop(Base):
    """Actor privately looks at the top N cards of a library."""

    type: Literal["look_top"] = "look_top"
    player: Id | None = None
    count: int = Field(default=1, ge=1, le=100)


class RevealTop(Base):
    type: Literal["reveal_top"] = "reveal_top"
    player: Id | None = None
    count: int = Field(default=1, ge=1, le=100)
    # -- public reveals -- the rules engine's words for the log and the table's reveal notice (701.20a): the spell or ability that
    # reveals ("Nissa, Resurgent Animist"), and for "reveal cards … until you reveal X" whether the last card revealed is the one found
    source: Annotated[str, Field(max_length=200)] | None = Field(default=None, exclude_if=lambda v: v is None)
    until: bool = Field(default=False, exclude_if=lambda v: not v)
    found: bool = Field(default=False, exclude_if=lambda v: not v)


class DigData(BaseModel):
    count: int  # cards turned over from the top
    hit: bool  # the last of them is the one asked for (False: the library ran out first)
    move: Move | None = None  # cascade: the exile move, resolved like any move


class RevealUntil(Base):
    """The scripted tables' "reveal until type": reveal cards from the top of a library until one of a card type
    (or subtype) turns up. They stay on top, revealed to everyone, for their owner to place (game/DigDialog)."""

    type: Literal["reveal_until"] = "reveal_until"
    player: Id | None = None
    card_type: Annotated[str, Field(min_length=1, max_length=40)]
    r: Annotated[DigData | None, server_filled("DigData")] = None


class Cascade(Base):
    """Cascade by hand (702.85a): exile cards from the top until a nonland card with mana value less than ``below``.
    They stay face up in exile, for their owner to cast the hit and put the rest on the bottom in a random order."""

    type: Literal["cascade"] = "cascade"
    player: Id | None = None
    below: int = Field(ge=1, le=30)
    r: Annotated[DigData | None, server_filled("DigData")] = None


class FetchData(BaseModel):
    move: Move
    shuffle: ShuffleData


class FetchCard(Base):
    """The scripted tables' "get basic land": take a card by name from a library (a basic land, usually), put it into
    the hand or onto the battlefield, then shuffle."""

    type: Literal["fetch_card"] = "fetch_card"
    player: Id | None = None
    name: Annotated[str, Field(min_length=1, max_length=80)]
    to: Literal["hand", "battlefield"] = "hand"
    r: Annotated[FetchData | None, server_filled("FetchData")] = None


class DiscardRandom(Base):
    """Discard at random (701.9b): the server picks the cards."""

    type: Literal["discard_random"] = "discard_random"
    player: Id | None = None
    count: int = Field(default=1, ge=1, le=20)
    r: Annotated[Move | None, server_filled("Move")] = None


class SearchStart(Base):
    type: Literal["search_start"] = "search_start"
    zone: ZoneRef


class EndView(Base):
    """Stop looking at privately viewed cards (e.g. after "look at the top N")."""

    type: Literal["end_view"] = "end_view"
    zone: Literal["library", "hand", "graveyard", "exile", "sideboard", "foretell"] | None = None


class SearchEnd(Base):
    type: Literal["search_end"] = "search_end"
    shuffle: bool = False
    r: ShuffleData | None = None


# --- card state ---------------------------------------------------------------------
class Tap(Base):
    type: Literal["tap"] = "tap"
    card_ids: IdList
    tapped: bool | None = None  # None = toggle each
    declared: bool = False  # -- tap events (wave 45C) -- 508.1f: tapped as attackers are declared (rules/combat.py)
    cost: bool = False  # -- planechase G2 -- tapped to pay a cost (601.2h, 602.2b; crew, enlist): a restriction refuses it, never skips it


class UntapAll(Base):
    type: Literal["untap_all"] = "untap_all"
    player: Id | None = None
    keep_tapped: Annotated[list[Id], client_cap(5000)] = Field(default_factory=list)  # see NextTurn


class PhaseShift(Base):
    """-- phasing (wave 13D) -- 702.26: permanents phase out (``out``) or in; attachments follow their host (702.26g)."""

    type: Literal["phase_shift"] = "phase_shift"
    card_ids: IdList
    out: bool = True


class Counter(Base):
    type: Literal["counter"] = "counter"
    card_ids: IdList
    kind: str = Field(min_length=1, max_length=40)
    delta: Annotated[int, client_range(-1000, 1000)] = 1
    group: int = Field(default=0, ge=0)  # -- counters (wave 7C) -- the steps of one instruction's counters (Event.group)

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str) -> str:
        return clean_text(v, 40)


class SetCounter(Base):
    type: Literal["set_counter"] = "set_counter"
    card_id: Id
    kind: str = Field(min_length=1, max_length=40)
    value: int = Field(ge=0, le=100000)
    rename_from: str | None = Field(default=None, max_length=40)  # change counter type

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str) -> str:
        return clean_text(v, 40)


class TokenSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    card_id: Id | None = None  # database token/card printing
    name: str = Field(default="Token", max_length=80)
    power: str | None = Field(default=None, max_length=8)
    toughness: str | None = Field(default=None, max_length=8)
    colors: list[Literal["W", "U", "B", "R", "G"]] = Field(default_factory=list)
    type_line: str = Field(default="Token Creature", max_length=120)
    text: str = Field(default="", max_length=1000)
    mana_cost: str = Field(default="", max_length=40, pattern=r"^(\{[0-9WUBRGCX]+\})*$")  # -- named tokens (wave 49D) -- 111.3
    back: TokenSpec | None = None  # -- wave 3F -- a double-faced token's back face (111.10i)
    # -- engine token art -- the rules engine's own token copy of a pictured token passes the copied picture on (TokenDef.art_id); only
    # the engine's steps keep it (resolve clears it from a client's create_token); it never changes the token's characteristics
    art_id: Id | None = Field(default=None, exclude_if=lambda v: v is None)
    art_face: int = Field(default=0, ge=0, le=3, exclude_if=lambda v: not v)

    @field_validator("name", "type_line")
    @classmethod
    def _clean(cls, v: str) -> str:
        return clean_text(v, 120)

    @field_validator("text")
    @classmethod
    def _clean_text(cls, v: str) -> str:
        return clean_text(v, 1000, multiline=True)


class CreateToken(Base):
    embalmed: bool = False  # Actual native embalm creation, never a copied characteristic.
    zone: Literal["exile"] | None = None  # entry replaced before the token reaches the battlefield
    type: Literal["create_token"] = "create_token"
    player: Id | None = None  # controller
    token: TokenSpec
    # -- big token counts -- up to MAX_SEPARATE separate objects; more only as one stack ("Goblin ×5,000"), made while automation is paused
    count: int = Field(default=1, ge=1, le=10 ** 15)
    x: Coord | None = None
    y: Coord | None = None
    tapped: bool = False
    source_id: Id | None = None  # optional provenance: the permanent that made these tokens
    source_object: str | None = None  # -- cards (wave 110H) -- 400.7: the rules object (not just the card) that made them
    stacked: bool | None = None  # one logical stack instead of N objects (default: when count > 3)
    # -- engine token stacks (docs/TOKEN_STACKS.md) -- the rules engine's one stack of this many identical tokens (``count`` is then 1)
    quantity: int | None = Field(default=None, ge=2, le=10 ** 15)
    r: NewIds | None = None
    # filled by resolve from the card DB when token.card_id is given:
    resolved_token: TokenDef | None = None


MAX_SEPARATE_TOKENS = 100  # -- big token counts -- the most tokens one action makes as separate objects
MAX_SEPARATE_COPIES = 50  # and the most separate copies of a card


class CopyCard(Base):
    type: Literal["copy_card"] = "copy_card"
    card_id: Id
    player: Id | None = None  # controller of the copy (default: actor)
    count: int = Field(default=1, ge=1, le=10 ** 15)  # (-- big token counts -- more than MAX_SEPARATE_COPIES only ``stacked``)
    # -- big token counts -- one card standing for ``count`` token copies ("Scute Swarm ×4,096"): the table's stack, made by hand while rules
    # automation is paused (the engine keeps each token copy of a card its own object: docs/TOKEN_STACKS.md)
    stacked: bool = False
    modifications: str = Field(default="", max_length=300)
    # the scripted tables' "exact copy": the copy also takes the original's counters, effect markers and choices
    # (a tabletop convenience; a rules copy, 707.2, copies none of them)
    exact: bool = False
    # -- cast a copy (wave 13C) -- 707.12: the copy is made in the card's own zone (exile / graveyard); 722.3c: a prepared
    # permanent's copy is made in exile with the face of its prepare spell
    zone: Literal["exile", "graveyard", "hand"] | None = None  # (wave 110M: "hand" — a revealed card copied where it is, Kefnet; wave 110N: a copy of a revealed card made to be cast, 707.12)
    face: int | None = None
    printing: str | None = Field(default=None, max_length=64)  # the copied card's printing when the source is itself a copy (722.2b)
    name: str | None = Field(default=None, max_length=200)  # -- wave 110J -- the copy's name when ``printing`` is another card's (Garth One-Eye: a copy of the card with a chosen name)
    # -- spell copies (wave 31D) -- 707.10, 608.2h: a copy of a spell that has left the stack is made from how it last existed there (the object id
    # it had): its name, printing and face are the snapshot's (public: it was a spell), whatever zone the card is in now
    last_known: str | None = Field(default=None, max_length=80)
    # Authoritative public spell values retained by a resolving effect (Epic, 702.50).
    saved_stack: ObjectSnapshot | None = None
    x: Coord | None = None
    y: Coord | None = None
    r: NewIds | None = None


class DeleteCard(Base):
    """Remove tokens, copies and ability objects from the game."""

    type: Literal["delete_card"] = "delete_card"
    card_ids: IdList
    force: bool = False  # required for protected objects


class Merge(Base):
    """-- merged permanents (wave 18D) -- 702.140c / 730.2: a mutating creature spell on the stack merges with its target (over or under)."""

    type: Literal["merge"] = "merge"
    card_id: Id  # the permanent (it stays the object)
    spell_id: Id  # the spell's card (it becomes part of the permanent)
    over: bool = True
    r: NewIds | None = None  # the id of the permanent's own card as a component, if it wasn't merged yet


class Meld(Base):
    """-- merged permanents (wave 18D) -- 701.42a / 712.4a: two cards of a meld pair, in exile, are put onto the battlefield combined:
    ``card_id`` is the first (the permanent), ``other_id`` the second, ``result_id`` the printing of the combined back face."""

    type: Literal["meld"] = "meld"
    card_id: Id
    other_id: Id
    result_id: Id
    result_name: str = Field(max_length=200)
    row: Literal["land", "creature", "other"] = "creature"  # where it lands on the battlefield (its combined face's type)
    r: NewIds | None = None
    tapped: bool = False  # (wave 110D) "It enters tapped" (Mishra, Claimed by Gix): it enters the battlefield tapped, never "becomes tapped"


class SetFace(Base):
    type: Literal["set_face"] = "set_face"
    card_id: Id
    face: int | None = Field(default=None, ge=0, le=3)  # None = next face
    faces: int = Field(default=2, ge=1, le=4)  # number of faces (from the card DB, set by resolve)


class Flip(Base):
    """Rotate 180° (Kamigawa flip cards)."""

    type: Literal["flip"] = "flip"
    card_id: Id


class FaceDown(Base):
    type: Literal["face_down"] = "face_down"
    card_ids: IdList
    face_down: bool | None = None  # None = toggle
    kind: FaceDownKind | None = None  # when turning face down
    face_down_as: str | None = Field(default=None, max_length=80)  # -- hidden exile (wave 18A) -- 708.2a: the characteristics the effect gives it


class Note(Base):
    type: Literal["note"] = "note"
    card_id: Id
    text: str = Field(default="", max_length=500)

    @field_validator("text")
    @classmethod
    def _clean(cls, v: str) -> str:
        return clean_text(v, 500, multiline=True)


class SetController(Base):
    type: Literal["set_controller"] = "set_controller"
    card_ids: IdList
    player: Id


Label = Annotated[str, Field(min_length=1, max_length=60)]
Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


class _Clean(Base):
    """Sanitises every free-text field (and lists of text) after validation."""

    @model_validator(mode="after")
    def _clean_strings(self) -> _Clean:
        for name in type(self).model_fields:
            if name in ("type", "actor", "card_id", "card_ids", "source", "targets", "source_id"):
                continue
            v = getattr(self, name)
            if isinstance(v, str):
                object.__setattr__(self, name, clean_text(v, 300))
            elif isinstance(v, list) and all(isinstance(x, str) for x in v):
                object.__setattr__(self, name, [clean_text(x, 120) for x in v])
        return self


class AddEffect(_Clean):
    """A temporary effect marker (+3/+3, Flying, Protection from red, or anything custom)."""

    type: Literal["add_effect"] = "add_effect"
    card_ids: IdList
    name: Label
    value: str | None = Field(default=None, max_length=20)
    text: str | None = Field(default=None, max_length=200)
    color: Color | None = None
    r: NewIds | None = None


class RemoveEffect(Base):
    type: Literal["remove_effect"] = "remove_effect"
    card_ids: IdList
    effect_id: Id | None = None  # None = all effects on these cards


class SetDamage(Base):
    type: Literal["set_damage"] = "set_damage"
    card_ids: IdList
    delta: int | None = Field(default=None, ge=-1000, le=1000)
    value: int | None = Field(default=None, ge=0, le=10000)


class SetChoice(_Clean):
    """Structured choice metadata: Chosen color, Chosen creature type, Named card, …"""

    type: Literal["set_choice"] = "set_choice"
    card_id: Id
    key: Label
    value: str | None = Field(default=None, max_length=120)  # None removes it


class SetStackInfo(_Clean):
    """Annotate a spell/ability on the stack: X, chosen modes, cast labels. Tracking only."""

    type: Literal["set_stack_info"] = "set_stack_info"
    card_id: Id
    x: int | None = Field(default=None, ge=0, le=100000)
    clear_x: bool = False
    modes: list[str] | None = Field(default=None, max_length=20)
    tags: list[str] | None = Field(default=None, max_length=20)


class SetExileGroup(_Clean):
    type: Literal["set_exile_group"] = "set_exile_group"
    card_ids: IdList
    group: str | None = Field(default=None, max_length=60)


class CreateArrow(_Clean):
    type: Literal["create_arrow"] = "create_arrow"
    source: Id
    targets: Annotated[list[Id], Field(min_length=1, max_length=20)]
    kind: Literal["target", "attack", "block", "custom"] = "target"
    label: str = Field(default="", max_length=60)
    r: NewIds | None = None


class RemoveArrow(Base):
    type: Literal["remove_arrow"] = "remove_arrow"
    arrow_id: Id


class SetCopySource(Base):
    """Change what a copy is copying (Change Copy Target)."""

    type: Literal["set_copy_source"] = "set_copy_source"
    card_id: Id
    source_id: Id


CleanupWhat = Literal["combat", "damage", "effects", "arrows", "mana", "tokens", "response", "exile_groups"]


class Cleanup(Base):
    """Manual table cleanup. Nothing here runs on its own."""

    type: Literal["cleanup"] = "cleanup"
    what: Annotated[list[CleanupWhat], Field(min_length=1, max_length=8)]
    card_ids: Ids250 | None = None  # limit to these cards (effects/damage)


class SetAppearance(Base):
    """Your sleeves (card back) and playmat. Visual only; asset ids are checked by the API."""

    type: Literal["set_appearance"] = "set_appearance"
    sleeve: Annotated[str, Field(pattern=r"^[0-9a-f]{8,32}$")] | None = None
    clear_sleeve: bool = False
    playmat: Playmat | None = None
    clear_playmat: bool = False


class SetTablePlaymat(Base):
    """One playmat under the whole table (host only on LAN; checked by the API)."""

    type: Literal["set_table_playmat"] = "set_table_playmat"
    playmat: Playmat | None = None


class RunMacro(Base):
    """Run a declarative macro (see game/macros.py) as one undoable action."""

    type: Literal["run_macro"] = "run_macro"
    macro: MacroDef
    card_id: Id | None = None  # "this"
    selected: list[Id] = Field(default_factory=list, max_length=100)
    r: list[dict[str, Any]] | None = None  # the resolved step actions (server-filled)


class SpawnCard(Base):
    """Solo / debug: put any card from the card database onto the table as a TEST OBJECT."""

    type: Literal["spawn_card"] = "spawn_card"
    card_id: Id  # printing id
    player: Id | None = None
    zone: Literal["battlefield", "hand", "library"] = "battlefield"
    x: Coord | None = None
    y: Coord | None = None
    r: NewIds | None = None
    resolved_name: str | None = None  # filled by resolve from the card database


class LoadDeckCard(BaseModel):
    section: str = Field(max_length=20)
    quantity: int = Field(ge=1, le=250)
    name: str = Field(max_length=200)
    printing_id: str | None = Field(default=None, max_length=64)


class LoadDeckData(BaseModel):
    ids: list[str]  # one per card, in the deck's order
    perm: list[int]  # the library's shuffle


class LoadDeck(Base):
    """The scripted tables' deck importer, at the table: put a new deck in a seat without leaving the game (its owner's
    old cards leave the table). Built by the server from a deck the player brought (POST /games/{id}/load-deck); a
    client can't send one directly."""

    type: Literal["load_deck"] = "load_deck"
    player: Id
    deck_name: str = Field(default="Deck", max_length=120)
    deck_id: str | None = Field(default=None, max_length=64)
    cards: list[LoadDeckCard] = Field(max_length=600)
    draw: int = Field(default=7, ge=0, le=20)
    row_overrides: dict[str, BattlefieldRow] = Field(default_factory=dict, max_length=1000)  # -- saved rows -- the deck's
    r: LoadDeckData | None = None


class ResetDeck(Base):
    """Gather a player's own cards back into their deck (library, command zone, sideboard …),
    remove their tokens, copies and test objects, shuffle, and optionally reset life and draw."""

    type: Literal["reset_deck"] = "reset_deck"
    player: Id | None = None
    reset_life: bool = True
    draw: int = Field(default=0, ge=0, le=20)
    r: ShuffleData | None = None


class AddDummy(Base):
    """-- target dummy -- Sandbox: seat a "Target Dummy" opponent with no deck (app/game/dummy.py)."""

    type: Literal["add_dummy"] = "add_dummy"
    blocks: Literal["never", "chump", "all"] = "never"  # how it blocks with automation on (state.DummyBlocks)
    name: str | None = Field(default=None, max_length=40)  # (None: "Target Dummy", "Target Dummy 2" …)
    life: int | None = Field(default=None, ge=1, le=10000)  # its starting life (None: the table's)


class AddBot(Base):
    """-- test opponent -- Sandbox: seat an opponent that plays a deck, the server playing for it (app/game/bot.py). Built by the server
    from a saved deck (POST /games/{id}/bot), like ``LoadDeck``: a client can't send one directly."""

    type: Literal["add_bot"] = "add_bot"
    name: str | None = Field(default=None, max_length=40)
    policy: Literal["simple"] = "simple"
    level: Literal["simple", "intermediate", "advanced"] = "intermediate"  # -- bot levels -- (state.PlayerState.bot_level)
    deck_name: str = Field(default="Deck", max_length=120)
    deck_id: str | None = Field(default=None, max_length=64)
    cards: list[LoadDeckCard] = Field(max_length=600)
    r: LoadDeckData | None = None


class SetBotLevel(Base):
    """-- bot levels -- how well a test opponent plays from now on: Simple, Intermediate or Advanced (app/game/bot.py)."""

    type: Literal["set_bot_level"] = "set_bot_level"
    level: Literal["simple", "intermediate", "advanced"]
    player: Id | None = None  # which opponent (None: the first)


class ResetDummy(Base):
    """-- target dummy -- its life back to the start, its poison, counters and commander damage cleared, its permanents gone (a
    card it was given goes back to its owner), and back in the game if it lost."""

    type: Literal["reset_dummy"] = "reset_dummy"
    player: Id | None = None  # which dummy (None: the first)


class SetDummy(Base):
    """-- target dummy -- how it blocks with automation on: never, chump the biggest attacker, or block with everything it can."""

    type: Literal["set_dummy"] = "set_dummy"
    blocks: Literal["never", "chump", "all"]
    player: Id | None = None  # which dummy (None: the first)


class RestartGame(Base):
    """Everyone resets their deck (as above) and play goes back to turn 1 (host on LAN)."""

    type: Literal["restart_game"] = "restart_game"
    draw: int = Field(default=7, ge=0, le=20)
    r: dict[str, ShuffleData] | None = None
    # -- wave 110A -- 727: Karn Liberated restarts the game through the rules engine. ``first`` is the starting player (727.1a); only the players
    # still in the game take part; ``keep`` are cards left in exile (727.5), put onto the battlefield when the pregame is over.
    first: Id | None = None
    keep: list[Id] = Field(default_factory=list)
    # -- test-table ending -- "Start over": a new game at the same table (every seat, the dummies too, back in it; the rules
    # started afresh with nothing of the old game; the opening hands again), the first player not a dummy going first
    fresh: bool = False
    # -- first turn (S7) -- with the rules on and no mulligans: the compiled steps that carry the new game past its untap step (502.4:
    # no priority there), like ``MulliganKeep.opening`` after the mulligans. Server-filled (app/game/resolve.py), never a client's.
    opening: list[dict[str, Any]] | None = None


class RestoreState(Base):
    """Put the whole table back to an earlier state (a named snapshot or a point in history).

    Built by the server only (the state comes from its own records, never from a client);
    applying it is an ordinary action, so it can be undone and replays exactly.
    """

    type: Literal["restore_state"] = "restore_state"
    label: str = Field(max_length=120)
    state: dict[str, Any]


class ReturnToOwner(Base):
    """Give cards back to their owner: stolen permanents to the owner's battlefield, cards in
    another player's zone to the owner's zone of the same kind."""

    type: Literal["return_to_owner"] = "return_to_owner"
    card_ids: IdList


class RemovePlayer(Base):
    """Host tool: someone left the table. Their cards leave the game; permanents they controlled
    but don't own go back to their owners."""

    type: Literal["remove_player"] = "remove_player"
    player: Id


class SetCommander(Base):
    type: Literal["set_commander"] = "set_commander"
    card_id: Id
    value: bool = True


# --- players / table -------------------------------------------------------------------
class Life(Base):
    type: Literal["life"] = "life"
    player: Id | None = None
    delta: int = Field(ge=-10 ** 15, le=10 ** 15)
    group: int = Field(default=0, ge=0)  # Native simultaneous life-loss operation receipt.
    paid: bool = False  # the loss is a payment of life (119.4): "whenever you pay life" (wave 110D)
    cause110m: Id | None = None  # (wave 110M) a life gain: the spell (card id) whose resolution caused it


class SetLife(Base):
    type: Literal["set_life"] = "set_life"
    player: Id | None = None
    value: int = Field(ge=-10 ** 15, le=10 ** 15)


class Resource(Base):
    type: Literal["resource"] = "resource"
    player: Id | None = None
    key: str = Field(min_length=1, max_length=30)
    delta: int = Field(default=1, ge=-100000, le=100000)

    group: int = Field(default=0, ge=0)  # CR 122.6: counter kinds put by one instruction.

    @field_validator("key")
    @classmethod
    def _key(cls, v: str) -> str:
        return clean_text(v, 30).lower()


class SetResource(Base):
    type: Literal["set_resource"] = "set_resource"
    player: Id | None = None
    key: str = Field(min_length=1, max_length=30)
    value: int | None = Field(default=None, ge=-100000, le=100000)  # None removes a custom resource

    @field_validator("key")
    @classmethod
    def _key(cls, v: str) -> str:
        return clean_text(v, 30).lower()


class CommanderDamage(Base):
    type: Literal["commander_damage"] = "commander_damage"
    player: Id  # player taking the damage
    commander: Id  # commander_key
    delta: int = Field(ge=-1000, le=1000)
    affect_life: bool = True


class CommanderTax(Base):
    type: Literal["commander_tax"] = "commander_tax"
    commander: Id  # commander_key
    delta: int | None = Field(default=None, ge=-100, le=100)
    value: int | None = Field(default=None, ge=0, le=1000)


class SetMonarch(Base):
    type: Literal["set_monarch"] = "set_monarch"
    player: Id | None = None


class SetInitiative(Base):
    type: Literal["set_initiative"] = "set_initiative"
    player: Id | None = None


class SetDayNight(Base):
    type: Literal["set_day_night"] = "set_day_night"
    value: Literal["day", "night"] | None = None


class CityBlessing(Base):
    type: Literal["city_blessing"] = "city_blessing"
    player: Id | None = None
    value: bool = True


class RenamePlayer(Base):
    type: Literal["rename_player"] = "rename_player"
    player: Id | None = None
    name: str = Field(min_length=1, max_length=40)

    @field_validator("name")
    @classmethod
    def _clean(cls, v: str) -> str:
        cleaned = clean_text(v, 40)
        if not cleaned:
            raise ValueError("name must not be blank")
        return cleaned


class Roll(Base):
    type: Literal["roll"] = "roll"
    sides: int = Field(default=20, ge=2, le=1000)
    count: int = Field(default=1, ge=1, le=100)
    # the rules engine only (resolve drops them from a player's roll): 706.6, "roll that many dice plus one and ignore the lowest roll"
    # (Barbarian Class, Pixie Guide): how many of the lowest rolls are ignored, and what made the extra dice
    ignore_lowest: int = Field(default=0, ge=0, le=99)
    because: str | None = Field(default=None, max_length=120)
    r: DiceData | None = None


class Coin(Base):
    type: Literal["coin"] = "coin"
    count: int = Field(default=1, ge=1, le=100)
    r: DiceData | None = None


# -- table toys (docs/3D_DIRECTION.md §7) -- the dice cannon and the draw bag: table toys like the dice (never the rules engine's),
# every outcome decided here on the server (resolve.py) and recorded, the cannon's flight and the bag's pull cosmetic on each table.
class CannonData(BaseModel):
    results: list[int]
    players: list[str]  # per die: the player it is fired at (lands in front of)
    rounds: list[int]  # per die: 0 for the first volley, then each re-fire of a tie


class Cannon(Base):
    """The dice cannon: a volley of ``count`` d``sides`` at the firer's mat, or "first": one d20 at each player still in the game,
    the tied highest re-fired among themselves until one is highest (that player goes first)."""

    type: Literal["cannon"] = "cannon"
    mode: Literal["volley", "first"] = "volley"
    sides: int = Field(default=6, ge=2, le=1000)
    count: int = Field(default=1, ge=1, le=12)  # (the tables show twelve dice a throw: game/dice.ts DICE_SHOWN)
    r: CannonData | None = None


class BagFill(Base):
    """Put chits (numbers, names, words) in the table's draw bag; ``replace`` empties it first (drawn chits included)."""

    type: Literal["bag_fill"] = "bag_fill"
    chits: list[str] = Field(min_length=1, max_length=100)
    replace: bool = False

    @field_validator("chits")
    @classmethod
    def _clean(cls, v: list[str]) -> list[str]:
        cleaned = [c for c in (clean_text(x, 40) for x in v) if c]
        if not cleaned:
            raise ValueError("a chit needs a name")
        return cleaned


class BagDrawData(BaseModel):
    index: int = Field(ge=0)  # which chit in the bag (the server's random pick)


class BagDraw(Base):
    """Draw one chit at random from the draw bag; ``reveal`` False keeps it to the drawer (until they show it)."""

    type: Literal["bag_draw"] = "bag_draw"
    reveal: bool = True
    r: BagDrawData | None = None


class BagShow(Base):
    """Show everyone the chits you drew hidden."""

    type: Literal["bag_show"] = "bag_show"


class BagReturn(Base):
    """Put every drawn chit back in the bag."""

    type: Literal["bag_return"] = "bag_return"


class BagEmpty(Base):
    """Empty the bag (its chits and the drawn ones)."""

    type: Literal["bag_empty"] = "bag_empty"


# -- planechase (901, Commander's single planar deck) -- the planar die, its cost and planeswalking are the table's; what a plane or
# phenomenon does is applied by the players (app/game/handlers/planechase.py).
class PlanarDeckData(BaseModel):
    cards: list[PlanarCard]  # the dealt deck in order, top (face up) first


class PlanarStart(Base):
    """Deal a new planar deck (host): ``count`` distinct planes, with or without phenomena, shuffled on the server."""

    type: Literal["planar_start"] = "planar_start"
    count: int = Field(default=10, ge=2, le=60)
    phenomena: bool = True
    r: PlanarDeckData | None = None


class PlanarEnd(Base):
    """Put the planar deck away (host): the table stops planechasing."""

    type: Literal["planar_end"] = "planar_end"


class PlanarRollData(BaseModel):
    face: Literal["planeswalker", "chaos", "blank"]


class PlanarRollAction(Base):
    """The active player rolls the planar die (901.9): planeswalker, chaos or blank, decided on the server."""

    type: Literal["planar_roll"] = "planar_roll"
    r: PlanarRollData | None = None
    # -- planechase automation -- rolled by the rules engine (``roll_planar_die``): the planeswalker symbol doesn't planeswalk at once,
    # the inherent "planeswalking ability" triggers instead (901.8, 901.9c; app/rules/planar.py). A table roll planeswalks at once.
    by_rules: bool = False


class Planeswalk(Base):
    """Planeswalk: the face-up plane goes to the bottom of the planar deck and the next card is turned face up."""

    type: Literal["planeswalk"] = "planeswalk"
    # -- planechase deck (wave D) -- with several face-up cards (901.11c), the order their owner puts them on the bottom in (printing ids,
    # top first; Spatial Merging's ruling: an order of their choice, not revealed). Empty: the order they were turned face up in.
    bottom: list[str] = Field(default_factory=list, max_length=60)


# -- planechase deck (wave D) -- the planar deck changed by a rules effect (app/rules/planar_deck.py): server-built only
class PlanarDeckOpData(BaseModel):
    perm: list[int] = Field(default_factory=list)  # the random order of ``random`` (or of the whole planar deck, for "shuffle")


class PlanarDeckOp(Base):
    """Server-built only (the rules engine's step): reveal cards from the top of the planar deck (``count`` cards, or until ``planes``
    plane cards are revealed), put revealed cards back (``top`` on top, then ``bottom`` and, below them, ``random`` in a random order:
    printing ids, top first), turn revealed cards face up (``to``: planeswalk to them, after planeswalking away from every face-up card
    when ``away``), or shuffle the planar deck. The random orders are decided on the server (``r``); no view or log holds the order."""

    type: Literal["planar_deck_op"] = "planar_deck_op"
    op: Literal["reveal", "arrange", "walk_to", "shuffle"]
    count: int = Field(default=0, ge=0, le=60)
    planes: int = Field(default=0, ge=0, le=60)
    top: list[str] = Field(default_factory=list, max_length=60)
    bottom: list[str] = Field(default_factory=list, max_length=60)
    random: list[str] = Field(default_factory=list, max_length=60)
    to: list[str] = Field(default_factory=list, max_length=60)
    away: bool = False
    away_bottom: list[str] = Field(default_factory=list, max_length=60)  # (``away``: as ``Planeswalk.bottom``)
    by: str = Field(default="", max_length=200)  # the effect's source name, for the log
    r: PlanarDeckOpData | None = None


class Chat(Base):
    type: Literal["chat"] = "chat"
    text: str = Field(min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def _clean(cls, v: str) -> str:
        return clean_text(v, 500)


# --- turn / combat / stack -----------------------------------------------------------
class Phase(Base):
    type: Literal["phase"] = "phase"
    to: Literal["next", "prev"] | str = "next"
    force: bool = False  # skip the response check (proceed anyway)

    @field_validator("to")
    @classmethod
    def _valid(cls, v: str) -> str:
        if v not in ("next", "prev") and v not in PHASES:
            raise ValueError(f"unknown phase {v!r}")
        return v


class NextTurn(Base):
    type: Literal["next_turn"] = "next_turn"
    player: Id | None = None  # explicit next active player (default: next in seat order)
    force: bool = False
    # Permanents that don't untap in this untap step (502.3: "doesn't untap during …"; set by the rules engine).
    keep_tapped: Annotated[list[Id], client_cap(5000)] = Field(default_factory=list)  # (wave 29C: all of them; 250 was cut silently by the engine)


class Attack(Base):
    type: Literal["attack"] = "attack"
    card_ids: IdList
    target: AttackTarget | None = None  # None normally stops attacking.
    attacking_without_target: Id | None = None  # 506.4c; former defender for blocking only.


class Block(Base):
    type: Literal["block"] = "block"
    card_id: Id
    attacker_id: Id | None = None  # None = stop blocking
    also: bool = False  # -- multiple blocks (wave 13B) -- 509.1a: block this attacker as well as the ones already blocked


class ClearCombat(Base):
    type: Literal["clear_combat"] = "clear_combat"


class CreateAbility(Base):
    type: Literal["create_ability"] = "create_ability"
    text: str = Field(min_length=1, max_length=500)
    source_id: Id | None = None
    kind: Literal["activated", "triggered", "other"] = "other"
    r: NewIds | None = None

    @field_validator("text")
    @classmethod
    def _clean(cls, v: str) -> str:
        return clean_text(v, 500, multiline=True)


class ResolveTop(Base):
    type: Literal["resolve_top"] = "resolve_top"
    r: MoveData | None = None
    force: bool = False
    tapped: bool = False  # a permanent spell that enters tapped
    # -- refused look/cast-free (wave 3R5) -- the resolving object when spells cast during its
    # resolution (608.2g) are above it on the stack; None: the topmost object
    card_id: Id | None = None
    # -- drag to cast -- where a permanent entering its controller's battlefield goes (None: the table's free spot)
    x: Coord | None = Field(default=None, exclude_if=lambda v: v is None)
    y: Coord | None = Field(default=None, exclude_if=lambda v: v is None)


# --- response helper -----------------------------------------------------------------
class ResponseOpen(Base):
    """Created by the server (never accepted from clients): ask the table before ``intent``."""

    type: Literal["response_open"] = "response_open"
    kind: Literal["resolve", "phase", "turn"]
    text: str = Field(max_length=300)
    intent: dict[str, Any]


class ResponsePass(Base):
    type: Literal["response_pass"] = "response_pass"


class ResponseRespond(Base):
    type: Literal["response_respond"] = "response_respond"


class ResponseAutoPass(Base):
    """Pass every response check until the end of this turn (or stop doing so)."""

    type: Literal["response_auto"] = "response_auto"
    on: bool = True


class ResponseClose(Base):
    """The opener proceeds anyway / withdraws, or the host forces the window shut (API-checked)."""

    type: Literal["response_close"] = "response_close"
    apply_intent: bool = True
    as_host: bool = False  # host override (the API only accepts this from the host)


# --- tabletop object behaviour ------------------------------------------------------
class Rotate(Base):
    type: Literal["rotate"] = "rotate"
    card_ids: IdList
    degrees: float | None = Field(default=None, ge=-3600, le=3600)  # absolute rotation
    delta: float | None = Field(default=None, ge=-3600, le=3600)  # relative rotation


class SetLock(Base):
    type: Literal["set_lock"] = "set_lock"
    card_ids: IdList
    value: bool | None = None  # None = toggle


class SetProtect(Base):
    type: Literal["set_protect"] = "set_protect"
    card_ids: IdList
    value: bool | None = None


class Attach(Base):
    """Attach cards (equipment, auras, tucked cards) to a host permanent."""

    type: Literal["attach"] = "attach"
    card_ids: IdList
    to: Id
    offset: tuple[Coord, Coord] | None = None  # relative position; default tucks under the host


class Detach(Base):
    type: Literal["detach"] = "detach"
    card_ids: IdList


class Group(Base):
    type: Literal["group"] = "group"
    card_ids: Annotated[list[Id], Field(min_length=2), client_cap(250)]
    r: NewIds | None = None


class Ungroup(Base):
    type: Literal["ungroup"] = "ungroup"
    card_ids: IdList


class StackAdjust(Base):
    """Change the size of a logical token stack (``Treasure ×17``)."""

    type: Literal["stack_adjust"] = "stack_adjust"
    card_id: Id
    delta: int = Field(ge=-1000, le=1000)


class SplitStack(Base):
    type: Literal["split_stack"] = "split_stack"
    card_id: Id
    count: int = Field(default=1, ge=1, le=10 ** 15)  # how many to take off into a new stack (engine token stacks: any size)
    r: NewIds | None = None


class ExpandStack(Base):
    """Turn a logical stack into individual objects."""

    type: Literal["expand_stack"] = "expand_stack"
    card_id: Id
    r: NewIds | None = None


class MergeTokens(Base):
    """Collapse identical tokens into one logical stack (explicit; never automatic)."""

    type: Literal["merge_tokens"] = "merge_tokens"
    card_ids: Annotated[list[Id], Field(min_length=2), client_cap(250)]


class AddMana(Base):
    type: Literal["add_mana"] = "add_mana"
    player: Id | None = None
    mana: dict[Literal["W", "U", "B", "R", "G", "C", "S"], Annotated[int, Field(ge=-100, le=100)]]


class ClearMana(Base):
    type: Literal["clear_mana"] = "clear_mana"
    player: Id | None = None


class Configure(Base):
    """Table settings (host-only in LAN games; enforced by the API layer)."""

    type: Literal["configure"] = "configure"
    undo_policy: Literal["everyone", "own", "host"] | None = None
    card_permissions: Literal["everyone", "owner"] | None = None  # -- table permissions -- (app/game/table_rights.py)
    clear_mana_on_step: bool | None = None
    auto_untap: bool | None = None
    auto_commander_tax: bool | None = None
    auto_clear_combat: bool | None = None
    allow_test_objects: bool | None = None
    # OFF / ASSISTED / FULL. Changing the level resets the options to its preset. Turning it off
    # keeps the rules bookkeeping (the table simply continues as a sandbox); turning it back on
    # or resuming reconciles it with the table (app/rules/reconcile.py).
    automation: Literal["off", "assisted", "full"] | None = None
    automation_options: AutomationOptionsPatch | None = None  # individual switches (→ CUSTOM)
    automation_paused: bool | None = None  # pause / resume automation (the sandbox keeps working)
    r: list[dict[str, Any]] | None = None  # server-filled: reconciliation steps (like an intent's)


class AutomationOptionsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    auto_mana_payment: bool | None = None
    auto_combat_damage: bool | None = None
    auto_sba: bool | None = None
    auto_priority_pass: bool | None = None
    auto_cleanup: bool | None = None
    auto_token_creation: bool | None = None
    auto_counters: bool | None = None
    auto_trigger_stacking: bool | None = None
    auto_shuffle: bool | None = None
    highlights: Literal["off", "subtle", "full"] | None = None


# --- rules intents --------------------------------------------------------------------
# A player's *decision*, compiled by the rules engine (app/rules) into ordinary table actions
# on a scratch copy and recorded in ``r``. Applying one replays those steps, so undo, replay and
# saves work exactly as for sandbox actions, and replay never re-runs rules code.
class _Intent(Base):
    r: list[dict[str, Any]] | None = None  # compiled primitive steps (server-filled)


class PlayLand(_Intent):
    type: Literal["play_land"] = "play_land"
    card_id: Id
    face: int | None = Field(default=None, ge=0, le=3)  # which face of a modal double-faced card
    x: Coord | None = None
    y: Coord | None = None
    pay_life: bool | None = None  # shock lands: the answer to "pay 2 life or enter tapped" (asked if missing)
    via: str | None = Field(default=None, max_length=64)  # -- cast permissions (wave 32D) -- the limited permission the play uses up (see CastSpell.via)


class Contribution(BaseModel):
    """Pay one mana symbol of the spell's total cost by tapping a creature (convoke, 702.51a),
    tapping an artifact (improvise, 702.126a) or exiling a card from your graveyard (delve, 702.66a)."""

    model_config = ConfigDict(extra="forbid")
    kind: Literal["convoke", "improvise", "delve"]
    card: Id


class CostChoice(BaseModel):
    """The objects chosen to pay one part of an activation cost (602.2b / 601.2h): e.g. the
    creature to sacrifice for "Sacrifice another creature". ``component`` is the part's index
    in the cost (app/rules/costs.py); the engine validates everything before paying anything."""

    model_config = ConfigDict(extra="forbid")
    component: int = Field(ge=0, le=20)
    cards: list[Id] = Field(default_factory=list, max_length=30)


class CastSpell(_Intent):
    mana_symbols: list[str] | None = Field(default=None, max_length=40)  # concrete hybrid/Phyrexian announcements, 601.2b
    # -- drag to cast -- the spot on the caster's own battlefield the card was dropped on: a permanent spell enters there as it resolves (if it
    # enters that battlefield); like PlayLand's x, y
    x: Coord | None = Field(default=None, exclude_if=lambda v: v is None)
    y: Coord | None = Field(default=None, exclude_if=lambda v: v is None)
    flashback_choice: int | None = Field(default=None, ge=0, le=1000)
    type: Literal["cast_spell"] = "cast_spell"
    card_id: Id
    face: int | None = Field(default=None, ge=0, le=3)
    # Optional answers given up front; anything missing is asked for as a decision.
    targets: list[Id] = Field(default_factory=list, max_length=MAX_TARGETS * MAX_GROUPS)
    target_counts: TargetCounts = Field(default_factory=list)  # for spells with target groups
    division: Division = Field(default_factory=list)
    x_value: int | None = Field(default=None, ge=0, le=1000)
    modes: list[int] = Field(default_factory=list, max_length=10)
    chooser110f: Id | None = None  # (wave 110F) 700.2e: the opponent who chooses the modes of "An opponent chooses one" (Fatal Lore)
    # MANUAL PAY: exactly these mana sources (plus your mana pool). None: the engine pays per
    # your payment preference (AUTO pays, ASK suggests a payment first, MANUAL asks for sources).
    sources: list[Id] | None = Field(default=None, max_length=60)
    face_down: bool = False  # morph / megamorph (702.37): cast face down as a 2/2 for {3}
    free: bool = False  # cast without paying its mana cost — only when the engine granted it (suspend)
    buyback: bool = False  # 702.27: pay the buyback cost too; it returns to your hand as it resolves
    evoke: bool = False  # 702.74: cast for its evoke cost (sacrificed when it enters)
    dash: bool = False  # 702.109: cast for its dash cost (haste; returns to hand at the next end step)
    awaken: bool = False  # 702.113: cast for its awaken cost (and put its counters on a land)
    splice: list[Id] = Field(default_factory=list, max_length=10)  # 702.47a: cards revealed from your hand to splice onto this spell, in order
    assist: str | None = None  # 702.132a: the player chosen to help pay generic mana ("" = no one; None = not asked yet)
    assist_amount: int | None = Field(default=None, ge=0, le=200)  # how much of it that player pays
    pick110e: str | None = None  # -- cast-time choice (wave 110E) -- the creature type chosen as an additional cost (rules/wave110e_opp.py)
    gift_to: str | None = None  # -- gift (wave 23D) -- 702.174a: the opponent a promised gift goes to (None: asked when there is a choice)
    prototype: bool = False  # 702.160a: cast it prototyped (its alternative mana cost, power and toughness, 718.3)
    fuse: bool = False  # 702.102a: cast both halves of a split card with fuse from your hand (one fused split spell)
    # Cost contributions that aren't mana (convoke / improvise / delve): validated and applied
    # only when the rest of the total cost is paid (601.2h: no partial payments).
    contributions: list[Contribution] = Field(default_factory=list, max_length=60)

    @field_validator("kicker")
    @classmethod
    def _kicker_range(cls, v: int) -> int:
        if v % 1024 > 1000:  # (-- wave 110G -- either one count, or two packed counts first + 1024 * second, each 0..1000)
            raise ValueError("kicker count out of the platform range 0..1000")
        return v
    # 702.33: pay the kicker cost this many times (1 for kicker; any number for multikicker)
    kicker: int = Field(default=0, ge=0, le=1000 * 1025)  # platform numeric range (0..1000), like x_value; not a rules maximum; two any-number costs pack first + 1024 * second (costs.PAIR_SHIFT)
    # -- Chorus of the Conclave (wave 110C) -- 601.2b: the {1} paid for its own additional cost (not a kicker: the spell isn't kicked); platform range
    chorus: int = Field(default=0, ge=0, le=1000)
    # -- granted replicate (wave 111R3) -- 702.56b: how many times each instance of replicate the spell is given as it is cast (Hugh, First of Many) is
    # paid, in the order the hints list them (``replicate111r3``: rules/wave111r3_replicate.py); each count in the platform range 0..1000
    replicate: list[Annotated[int, Field(ge=0, le=1000)]] = Field(default_factory=list, max_length=10)
    replicate_from: list[Id] = Field(default_factory=list, max_length=10)  # (set by the server as they are announced: each count's source; 601.2f)
    # (wave 3$) the objects chosen for the parts of an additional cost ("As an additional cost to cast this spell,
    # sacrifice a creature"); anything missing is asked for as a decision
    cost_choices: list[CostChoice] = Field(default_factory=list, max_length=10)
    # -- cost changers (wave 4I) -- 118.9: pay this alternative cost rather than the mana cost: "<card id>:<ability index>"
    # of the spell's own line (Force of Will) or of a permanent's static (Jodah); the hints list them (``alt_castable``)
    alt_cost: Id | None = None
    # "As an additional cost to cast green permanent spells, you may pay 2 life" (Defiler of Vigor): the permanents whose
    # optional additional cost is paid (601.2b); the hints list them (``optional_costs``)
    optional_costs: list[Id] = Field(default_factory=list, max_length=10)
    # -- cast permissions (wave 30Q) -- "each permanent type" (Muldrotha): the type of this card the cast uses up (asked when it has more than one unused)
    slot: str | None = Field(default=None, max_length=20)
    # -- cast permissions (wave 32D) -- 601.2: the limited permission the cast uses up when several fit (a once-a-turn permission, one of Muldrotha's types:
    # a Grant's ``use``); absent: the default way, or a question when the ways use up different things
    via: str | None = Field(default=None, max_length=64)
    # -- free-cast optional costs (wave 41D) -- 118.9d, 601.2b: a cast made as an effect resolves (cascade, discover, Gandalf …) asks its caster which optional
    # additional costs to pay (kicker, bargain, gift, casualty …); True once they were asked, so the answer "none" is not asked again
    optional_asked: bool = False
    # -- playtest fixes (nov 5) -- a cast from the table (drag to the stack / battlefield): the optional additional costs the table offers for it
    # (``optional_costs`` hints: Silverquill's casualty, Defiler of Vigor's life …) are asked (601.2b) instead of being taken as declined
    ask_optional: bool = False
    # -- phyrexian mana (wave 50B) -- 601.2b, 107.4f: the Phyrexian symbols of the cost (their colors, "G/W" for {G/W/P}) paid with 2 life each; the
    # rest are paid with mana. None: not announced yet (asked when both ways can be paid); [] announces mana for every symbol
    life_symbols: list[str] | None = Field(default=None, max_length=20)


class MiracleReveal(_Intent):
    """702.94a: reveal a card with miracle as you draw it (only while its owner's window is open: app/rules/miracle.py)."""

    type: Literal["miracle_reveal"] = "miracle_reveal"
    card_id: Id


class TurnFaceUp(_Intent):
    """Morph's special action (702.37e): pay the morph cost and turn your face-down permanent up."""

    type: Literal["turn_face_up"] = "turn_face_up"
    card_id: Id
    sources: list[Id] | None = Field(default=None, max_length=60)
    # -- keyword actions & face-down (wave 3F) -- which way, when there are several: its morph cost
    # (702.37e), its disguise cost (702.168d), or a manifested / cloaked creature card's mana cost (701.40b)
    method: Literal["morph", "disguise", "mana_cost"] | None = None
    x_value: int | None = Field(default=None, ge=0, le=1000)  # -- face-down X (wave 110B) -- 107.3a: the X of "Morph {X}{B}{B}", announced as it is paid
    cost_choices: list[CostChoice] = Field(default_factory=list)  # -- hidden exile (wave 18A) -- what pays a non-mana morph cost (602.2b)


class PayDeferred(_Intent):
    """Pay a once-only prevention window before its delayed trigger's step begins."""

    type: Literal["pay_deferred"] = "pay_deferred"
    window_id: Id
    sources: list[Id] | None = Field(default=None, max_length=60)


class EndEffect(_Intent):
    """-- licids (wave 50A) -- 116.2c: "You may pay {W} to end this effect", a special action on the permanent the effect is on (app/rules/licids.py)."""

    type: Literal["end_effect"] = "end_effect"
    card_id: Id
    sources: list[Id] | None = Field(default=None, max_length=60)


class RollPlanarDie(_Intent):
    """-- planechase -- 901.9: the active player rolls the planar die through the rules engine (a special action in their main phase
    with the stack empty), paying the roll's {N} from their mana pool like any other cost (app/rules/planar_die.py). Its compiled
    steps hold the payment and the ``planar_roll`` with the die's face. The manual table rolls with ``planar_roll`` itself."""

    type: Literal["roll_planar_die"] = "roll_planar_die"
    sources: list[Id] | None = Field(default=None, max_length=60)


class UnlockDoor(_Intent):
    """-- Rooms (wave 18G) -- the unlock special action (116.2m, 709.5e): pay a locked half's mana cost (1 left, 2 right)."""

    type: Literal["unlock_door"] = "unlock_door"
    card_id: Id
    door: Literal[1, 2]
    sources: list[Id] | None = Field(default=None, max_length=60)


class ActivateAbility(_Intent):
    type: Literal["activate_ability"] = "activate_ability"
    card_id: Id
    # index into the card's abilities (app/rules/oracle.py): printed 0…99, granted by a static ability 100…, granted
    # by a resolved effect 10 000 + 16 × its timestamp + k (app/rules/granted.py ``index_of``, ``MAX_INDEX``)
    ability: int = Field(ge=0, le=9_007_199_254_740_991)  # (borrowed abilities, app/rules/abilities_of.py: 2 000 000 + 32 × the lender's object number + k)
    targets: list[Id] = Field(default_factory=list, max_length=MAX_TARGETS * MAX_GROUPS)
    target_counts: TargetCounts = Field(default_factory=list)  # (see CastSpell)
    division: Division = Field(default_factory=list)
    x_value: int | None = Field(default=None, ge=0, le=1000)
    # A modal ability (700.2a, 602.2b → 601.2b): the chosen modes, in printed order; ``targets`` then
    # lists one target per chosen mode that has one, in that order (as for a modal spell).
    modes: list[int] = Field(default_factory=list, max_length=10)
    mana_choice: Literal["W", "U", "B", "R", "G", "C"] | None = None  # which colour, for "R or G" abilities
    # -- playtest fixes (nov 5) -- a tap gesture from the table: the engine reads which of the permanent's {T} mana abilities is meant
    # (``ability`` is only the table's guess; several ⇒ the player picks the mana: app/rules/tap_gesture.py)
    tap_for_mana: bool = False
    sources: list[Id] | None = Field(default=None, max_length=60)  # MANUAL PAY (see CastSpell)
    # While paying for a spell with that keyword: commit (or, again, release) this card to pay one
    # symbol of its cost — nothing is tapped or exiled until the whole cost is paid.
    convoke: bool = False  # this creature: {1} or one mana of its color
    improvise: bool = False  # this artifact: {1}
    delve: bool = False  # this card in your graveyard: {1}
    crew: list[Id] | None = Field(default=None, max_length=30)  # Crew N: the creatures tapped to pay it
    # Objects chosen for cost parts ("Sacrifice a creature", "Discard a card" …); any part not
    # given is asked for as a private decision before anything is paid.
    cost_choices: list[CostChoice] = Field(default_factory=list, max_length=10)
    life_symbols: list[str] | None = Field(default=None, max_length=20)  # -- phyrexian mana (wave 50B) -- as CastSpell.life_symbols


class AttackDeclaration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    card_id: Id
    target: Id  # a player id, or a planeswalker / battle card id
    # -- engine token stacks -- attack with only this many members of a token stack ("Goblin ×512": attack with 40); the rest are split
    # off first, in the same action (docs/TOKEN_STACKS.md §4). None: the whole object attacks.
    count: int | None = Field(default=None, ge=1, le=10 ** 15)


class DeclareAttackers(_Intent):
    type: Literal["declare_attackers"] = "declare_attackers"
    attackers: list[AttackDeclaration] = Field(default_factory=list, max_length=100)
    bands: list[Annotated[list[Id], Field(max_length=100)]] = Field(default_factory=list, max_length=100)
    cost_choices: list[CostChoice] = Field(default_factory=list, max_length=200)
    cost_order: list[Annotated[int, Field(ge=0)]] = Field(default_factory=list, max_length=200)
    sources: list[Id] | None = Field(default=None, max_length=60)  # -- combat (wave 5C) -- MANUAL PAY of an attack cost


class BlockDeclaration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    blocker_id: Id
    attacker_id: Id


class DeclareBlockers(_Intent):
    type: Literal["declare_blockers"] = "declare_blockers"
    blocks: list[BlockDeclaration] = Field(default_factory=list, max_length=100)
    cost_choices: list[CostChoice] = Field(default_factory=list, max_length=200)
    cost_order: list[Annotated[int, Field(ge=0)]] = Field(default_factory=list, max_length=200)
    sources: list[Id] | None = Field(default=None, max_length=60)


PASS_UNTIL = ("next_action", "stack_changes", "own_triggers", "stack_empty", "next_step", "next_turn", "my_turn", "combat")


class PassPriority(_Intent):
    """Pass. ``until`` keeps passing for you until the condition is met (PASS UNTIL NEXT ACTION,
    RESOLVE ONE = stack_changes, RESOLVE ALL = stack_empty …); decisions still come to you."""

    type: Literal["pass_priority"] = "pass_priority"
    # (-- smart resolve -- "own_triggers": RESOLVE, the top object and the run of your own triggered abilities under it: engine.pass_until_met)
    until: Literal["next_action", "stack_changes", "own_triggers", "stack_empty", "next_step", "next_turn", "my_turn", "combat"] | None = None


class Choose(_Intent):
    """Answer the pending decision (targets, modes, cards to discard, "Done" after a manual step…)."""

    type: Literal["choose"] = "choose"
    decision_id: Id
    option_ids: list[Annotated[str, Field(max_length=64)]] = Field(default_factory=list, max_length=MAX_OPTION_IDS)
    # A "divide" decision (601.2d): the amount for each option, in the options' order. -- playtest (nov 18) -- as large as a power
    # can get (a Mossborn Hydra with 262144 counters tramples over: 10000 refused its damage assignment)
    amounts: list[Annotated[int, Field(ge=0, le=MAX_AMOUNT)]] = Field(default_factory=list, max_length=MAX_TARGETS)
    # -- card names (wave 22B) -- 201.4: the typed card name that answers a "choose a card name" decision
    name: Annotated[str, Field(max_length=200)] | None = None
    # Remember this answer (for prompts that allow it): ALWAYS YES / NO THIS TURN, ALWAYS YIELD; for a trigger order, ALWAYS USE THIS
    # ORDER for these abilities (this game).
    remember: Literal["yes_this_turn", "no_this_turn", "always_yield", "always_order"] | None = None


class Concede(_Intent):
    type: Literal["concede"] = "concede"
    # -- flip the table -- concede and flip it (╯°□°)╯︵ ┻━┻: the concession as ever, a log line, and a cosmetic flip on every table
    flip: bool = False


class SetStops(_Intent):
    """Where the engine stops to give you priority (Arena-style); elsewhere it passes for you."""

    type: Literal["set_stops"] = "set_stops"
    own: list[str] = Field(default_factory=list, max_length=12)
    others: list[str] = Field(default_factory=list, max_length=12)
    hold_priority: bool = False  # keep priority after casting (Arena's "full control")
    smart_pass: bool = True  # pass for me while I have nothing I could respond with

    @field_validator("own", "others")
    @classmethod
    def _steps(cls, v: list[str]) -> list[str]:
        bad = [s for s in v if s not in PHASES]
        if bad:
            raise ValueError(f"unknown steps: {bad}")
        return list(dict.fromkeys(v))


def _steps_list(v: list[str] | None) -> list[str] | None:
    if v is None:
        return None
    bad = [s for s in v if s not in PHASES]
    if bad:
        raise ValueError(f"unknown steps: {bad}")
    return list(dict.fromkeys(v))


class SetPrefs(_Intent):
    """Your automation preferences (RESPONSE, stops, payment, temporary overrides …). Allowed any
    time, even without priority, while paused or during an animation: it only changes what the
    engine does for you from now on. Only the fields you send change."""

    type: Literal["set_prefs"] = "set_prefs"
    response: Literal["off", "auto", "on"] | None = None
    stops_my_turn: list[str] | None = Field(default=None, max_length=12)
    stops_their_turn: list[str] | None = Field(default=None, max_length=12)
    bluff_stops: bool | None = None
    payment: Literal["self"] | None = None  # players always tap their own mana
    auto_resolve_own_triggers: Literal["off", "safe", "on"] | None = None
    auto_order_identical_triggers: bool | None = None
    auto_target: bool | None = None
    ask_graveyard_order: bool | None = None  # -- graveyard order (wave 40C) -- 404.3
    hold_priority: bool | None = None
    full_control: bool | None = None
    force_stop: bool | None = None
    # -- I have a response -- "wait, I have a response!": a public hold (True) or its cancel (False); app/rules/response_call.py
    respond: bool | None = None
    cancel_pass: bool = False  # cancel a PASS UNTIL … / HOLD AFTER THIS RESOLVES
    stop_after: Id | None = None  # HOLD AFTER THIS RESOLVES: a card on the stack
    # PREFER / NORMAL / SAVE for one of your mana sources ("normal" clears it).
    mana_source: Id | None = None
    mana_source_protection: Literal["prefer", "normal", "save"] | None = None
    # Remembered answers: add one, or cancel one (by key) or all.
    add_yield: YieldIn | None = None
    cancel_yield: Annotated[str, Field(max_length=120)] | None = None
    cancel_all_yields: bool = False
    # -- trigger order memory -- forget one saved trigger order (its place in the list) or all of them
    forget_trigger_order: Annotated[int, Field(ge=0, lt=20)] | None = None
    forget_trigger_orders: bool = False

    _stops = field_validator("stops_my_turn", "stops_their_turn")(_steps_list)


class YieldIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["always_yield", "yes_this_turn", "no_this_turn"]
    key: str = Field(min_length=1, max_length=120)


class SetCardAutomation(_Intent):
    """Right-click → Automation: MANUAL takes one card out of automation (its controller resolves
    it by hand and the engine doesn't enforce its timing); AUTO gives it back."""

    type: Literal["set_card_automation"] = "set_card_automation"
    card_id: Id
    mode: Literal["auto", "manual", "assisted"]


class RepeatUntil(BaseModel):
    """REPEAT UNTIL: stop once the condition holds (checked before each iteration)."""

    model_config = ConfigDict(extra="forbid")
    kind: Literal["mana", "tokens", "life_at_most", "life_at_least", "counter"]
    value: int = Field(ge=-100000, le=100000)
    player: Id | None = None  # whose mana / tokens / life (default: you)
    card_id: Id | None = None  # counter: on which permanent
    counter: Annotated[str, Field(max_length=30)] | None = None


class RepeatSequence(_Intent):
    """REPEAT LAST VALIDATED SEQUENCE: replay your last ``count`` intents (which you just did once)
    up to ``times`` more times. Every iteration goes through the rules engine; it stops as soon as
    an iteration becomes illegal, needs a choice or isn't deterministic."""

    type: Literal["repeat_sequence"] = "repeat_sequence"
    count: int = Field(ge=1, le=30)
    times: int = Field(default=1, ge=1, le=500)
    until: RepeatUntil | None = None


class RulesSync(Base):
    """Server-built only: the rules state after a compiled intent (always its last step)."""

    type: Literal["rules_sync"] = "rules_sync"
    rules: dict[str, Any] | None = None


class RulesMana(Base):
    """Server-built only: mana work in one step: tap/sacrifice sources, change one player's pool
    (added minus spent), pay life for Phyrexian mana, or empty every pool at a step change."""

    type: Literal["rules_mana"] = "rules_mana"
    player: Id
    tap: Annotated[list[Id], client_cap(100)] = Field(default_factory=list)
    sacrifice: Annotated[list[Id], client_cap(100)] = Field(default_factory=list)
    # -- rakdos loops (finding 3) -- sacrificed cards left where they are: the rules engine moves them next, through the zone-change
    # replacements (614.1a: Yawgmoth's Will, Rest in Peace exile a Lotus Petal sacrificed for mana). Older saves: none.
    sacrifice_moved: Annotated[list[Id], client_cap(100)] = Field(default_factory=list)
    delta: dict[Literal["W", "U", "B", "R", "G", "C"], Annotated[int, Field(ge=-1000, le=1000)]] = Field(default_factory=dict)
    life: int = Field(default=0, ge=0, le=1000)
    empty_all: bool = False
    # -- mana provenance (wave 18B) -- pool units spent (ids), units added (ManaUnit fields without the id), units of the pool that
    # stay (``keep_units``: with ``empty_units``, every other unit empties)
    spend_units: list[int] = Field(default_factory=list, max_length=100000)
    add_units: list[dict[str, Any]] = Field(default_factory=list, max_length=100000)
    empty_units: bool = False
    keep_units: list[int] = Field(default_factory=list, max_length=100000)
    label: str = ""  # Generated payment descriptions can include the complete repeated cost.


class CommanderHit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    player: Id
    commander: Id  # commander_key
    amount: int = Field(ge=0, le=100000)


class Renumber(Base):
    """Server-built only: the cards that became face down in a zone others can see get new instance ids (406.3, 708.5: nobody may
    link the face-down object to the card they saw). The new ids are derived from the game's secret salt, so replay reproduces them."""

    type: Literal["renumber"] = "renumber"
    card_ids: IdList


class LifeDelta(BaseModel):
    model_config = ConfigDict(extra='forbid')
    player: Id
    delta: int


class RulesLifeChanges(Base):
    """Server-built simultaneous life events; final events remain distinct."""

    type: Literal['rules_life_changes'] = 'rules_life_changes'
    changes: list[LifeDelta] = Field(default_factory=list)
    group: int = Field(default=0, ge=0)


class RulesDamage(Base):
    """Server-built only: all combat damage of one damage step, dealt simultaneously."""

    type: Literal["rules_damage"] = "rules_damage"
    creatures: dict[str, Annotated[int, Field(ge=0, le=10 ** 15)]] = Field(default_factory=dict)  # card -> damage
    players: dict[str, Annotated[int, Field(ge=0, le=10 ** 15)]] = Field(default_factory=dict)  # life lost
    commander: list[CommanderHit] = Field(default_factory=list)  # combat damage by commanders (also in players)
    planeswalkers: dict[str, Annotated[int, Field(ge=0, le=10 ** 15)]] = Field(default_factory=dict)  # loyalty removed
    lifelink_cause110m: dict[str, str] = Field(default_factory=dict)  # (wave 110M) lifelink key -> the spell (card id) whose damage it is
    lifelink: dict[str, Annotated[int, Field(ge=0, le=10 ** 15)]] = Field(default_factory=dict)  # life gained
    wither: dict[str, Annotated[int, Field(ge=0, le=10 ** 15)]] = Field(default_factory=dict)  # card -> -1/-1 counters
    heal110h: list[str] = Field(default_factory=list)  # creatures whose earlier marked damage is healed as this damage is marked (Wolverine, Fierce Fighter)
    # -- triggers (wave 17D) -- 120.3d: card -> the player who puts those counters (its source's controller) -> how many
    wither_by: dict[str, dict[str, Annotated[int, Field(ge=0, le=10 ** 15)]]] = Field(default_factory=dict)
    poison: dict[str, Annotated[int, Field(ge=0, le=10 ** 15)]] = Field(default_factory=dict)  # player -> poison counters
    poison_by: dict[str, dict[str, Annotated[int, Field(ge=0, le=10 ** 15)]]] = Field(default_factory=dict)
    first_strike: bool = False
    combat: bool = True  # False: damage from a spell or ability
    dealt: Annotated[list[DamageDealt], client_cap(500)] = Field(default_factory=list)  # who dealt what to whom (events)


class DamageDealt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Annotated[str, Field(max_length=64)]  # source object id
    creature_names: list[str] = Field(default_factory=list)  # Damage-time names, replay-safe public receipt.
    source_controller: Id | None = None  # Frozen as damage is dealt; absent in legacy actions.
    attacking_player: Id | None = None  # Actual combat attacking player, absent in legacy actions.
    target: Id  # card id or player id
    target_object: Annotated[str, Field(max_length=64)] | None = None
    amount: int = Field(ge=0, le=10 ** 15)
    excess: int = Field(default=0, ge=0, le=10 ** 15)  # -- trigger damage (wave 39B) -- 120.10: the excess damage this batch dealt to the target (on its first event)


class RulesSticker101(Base):
    """Native sticker application; ticket payment and placement are one replayable step."""
    type: Literal["rules_sticker101"] = "rules_sticker101"
    card_id: Id
    sticker_id: str
    types101: list[str] = Field(default_factory=list)  # Resolved native pre-placement types.
    position: int = Field(default=0, ge=0)
    free: bool = False


class RulesLog(Base):
    """Server-built only: a log line written by the rules engine ("Alice passed", "Turn 3 …")."""

    type: Literal["rules_log"] = "rules_log"
    text: str = Field(max_length=500)
    card_ids: list[Id] = Field(default_factory=list, max_length=20)  # cards appended to the line
    kind: str = Field(default="rules", max_length=20)
    fold: int = Field(default=0, ge=0, le=100000)  # fold the previous N log lines under this one (repeats)


INTENT_TYPES = frozenset(
    {"play_land", "cast_spell", "activate_ability", "declare_attackers", "declare_blockers", "pass_priority",
     "choose", "concede", "set_stops", "set_prefs", "set_card_automation", "repeat_sequence", "turn_face_up", "unlock_door",
     "miracle_reveal", "end_effect", "pay_deferred", "roll_planar_die"}
)
SERVER_ONLY_TYPES = frozenset({"load_deck", "add_bot", "rules_sync", "rules_log", "rules_mana", "rules_damage", "rules_life_changes", "renumber", "rules_sticker101",
                               "planar_deck_op"})  # (-- planechase deck (wave D) --)


Action = Annotated[
    RulesSticker101
    | Draw
    | Move
    | SetPosition
    | Shuffle
    | Mill
    | Mulligan
    | PutTopFaceDown
    | MulliganTake
    | MulliganKeep
    | MulliganBottom
    | MulliganPowder
    | MulliganFinish
    | Reveal
    | Hide
    | RevealUntil
    | Cascade
    | FetchCard
    | DiscardRandom
    | LookTop
    | RevealTop
    | SearchStart
    | SearchEnd
    | EndView
    | Tap
    | UntapAll
    | PhaseShift
    | Counter
    | SetCounter
    | CreateToken
    | CopyCard
    | DeleteCard
    | Merge
    | Meld
    | SetFace
    | Flip
    | FaceDown
    | Note
    | SetController
    | ReturnToOwner
    | RestoreState
    | SpawnCard
    | LoadDeck
    | ResetDeck
    | AddDummy
    | AddBot
    | SetBotLevel
    | ResetDummy
    | SetDummy
    | RestartGame
    | RunMacro
    | SetAppearance
    | SetTablePlaymat
    | AddEffect
    | RemoveEffect
    | SetDamage
    | SetChoice
    | SetStackInfo
    | SetExileGroup
    | CreateArrow
    | RemoveArrow
    | SetCopySource
    | Cleanup
    | RemovePlayer
    | SetCommander
    | Life
    | SetLife
    | Resource
    | SetResource
    | CommanderDamage
    | CommanderTax
    | SetMonarch
    | SetInitiative
    | SetDayNight
    | CityBlessing
    | RenamePlayer
    | Roll
    | Coin
    | Cannon
    | BagFill
    | BagDraw
    | BagShow
    | BagReturn
    | BagEmpty
    | PlanarStart
    | PlanarEnd
    | PlanarRollAction
    | Planeswalk
    | PlanarDeckOp
    | Chat
    | Phase
    | NextTurn
    | Attack
    | Block
    | ClearCombat
    | CreateAbility
    | ResolveTop
    | ResponseOpen
    | ResponsePass
    | ResponseRespond
    | ResponseAutoPass
    | ResponseClose
    | Rotate
    | SetLock
    | SetProtect
    | Attach
    | Detach
    | Group
    | Ungroup
    | StackAdjust
    | SplitStack
    | ExpandStack
    | MergeTokens
    | AddMana
    | ClearMana
    | Configure
    | PlayLand
    | CastSpell
    | TurnFaceUp
    | UnlockDoor
    | EndEffect
    | RollPlanarDie
    | PayDeferred
    | MiracleReveal
    | ActivateAbility
    | DeclareAttackers
    | DeclareBlockers
    | PassPriority
    | Choose
    | Concede
    | SetStops
    | SetPrefs
    | SetCardAutomation
    | RepeatSequence
    | RulesSync
    | RulesMana
    | RulesDamage
    | RulesLifeChanges
    | Renumber
    | RulesLog,
    Field(discriminator="type"),
]

ACTION_ADAPTER: TypeAdapter[Action] = TypeAdapter(Action)


def parse_action(data: object, *, engine: bool = False, objects: int = 0) -> Action:
    """Validate an untrusted action payload. Raises ``pydantic.ValidationError``. ``engine``: a step the rules engine built itself (or its
    recorded replay), not bound by the client's list limits (``client_cap``) but by the table's: ``objects``, the objects on the table it
    is built for or replayed on (``engine_context``)."""
    return ACTION_ADAPTER.validate_python(data, context=engine_context(objects) if engine else None)


def parse_recorded(data: object, *, objects: int = 0) -> Action:
    """An action read back from a save's history or a journal: client limits for what the client sent, engine-sized for the resolution
    the server filled in (``server_filled``; ``objects``: the objects on the loaded table, see ``engine_context``). Raises
    ``pydantic.ValidationError``."""
    return ACTION_ADAPTER.validate_python(data, context={**RECORDED, "objects": objects})
