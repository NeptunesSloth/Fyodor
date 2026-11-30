"""-- answer pages -- a question that needs more picks than one answer can name (``Choose.option_ids``: at most MAX_OPTION_IDS), asked a
page at a time, the way ``graveyard_order`` pages its big orders.

* ``order``: the player orders every option ("put them on the bottom of your library in any order", 401.4). Up to MAX_OPTION_IDS
  options it is today's single order question. Past that: choose the next MAX_OPTION_IDS cards, then order those, again and again until
  what is left fits one order question (a lone last card needs no question). Any order of all the cards can be built that way.
* ``pick``: the player chooses exactly ``n`` options ("discard 300 cards"): pages of MAX_OPTION_IDS (the last one smaller), each among
  the options not chosen yet.
* ``upto`` (``choose``, -- gaps E --): the player chooses between ``least`` and ``n`` options ("sacrifice any number of lands",
  Scapeshift; "any number of cards from your hand"): "choose up to MAX_OPTION_IDS more, or none to finish", again and again among the
  options not chosen yet. It ends when the player chooses fewer than a full page (none is "done"), reaches the maximum, or no option is
  left; a page never asks for fewer than ``least`` still needs. Every page allows choosing nothing once ``least`` is met, which is what
  the turn clock, the target dummy and the test opponent answer first, so they always end it.

-- gaps F (review I1) -- a page is never answered into a dead end. A site whose whole answer obeys a rule that only grows harder with more
picks (different names, a total mana value, a shared land type: ``CHECKS``, registered by the site) has that rule checked on every page,
with the pages already taken: a page that breaks it is refused while it can still be answered again. A whole answer refused only once the
last page is in (a rule no page can see) is -- gaps G1 (review 4 I2) -- refused plainly when another answer to that page would be
accepted (the smallest answer the page allows, else other answers among its options: ``Refused.tries``, each compiled on a copy of the
table by ``engine.compile_intent``): the player answers that page again, the pages taken kept. Only when none of those is accepted are the
pages taken dropped and the question asked again from the first page, the refusal said in its prompt (``Refused``: the intent runs again
from the table as it was). -- gaps G1 (review 4 M1) -- the whole answer refused is kept with the question; the same whole answer refused
again is refused plainly (never asked again once more), so the turn clock, the dummy and the test opponent, whose answers don't change,
can't go round for ever: they stop and the table decides. -- gaps H (review 5 I1) -- every whole answer refused is kept, not only the last
(a bounded list of digests, ``REFUSED_KEPT``; the same set in another order is the same answer to "up to" and pick pages, an order's is its
exact order), so answers that alternate stop too; and a seat the server answers for (the target dummy, the test opponent, the turn clock:
``automatic``) is refused plainly once the question was asked again ``AUTO_RESTARTS`` times. A person may still try another whole answer.

Only when every page is answered does the original step run, exactly as one answer would have run it (the same resume, the full option
list, the full answer): one move, the same hides and the same notes, so what anyone else sees or learns is what the single question
gave them. The pages go to the same player as the question would have, with the same options (cards they may already see while
choosing). The resume's ``ctx`` stays at the top of each page's resume (decide's source card, 608.2; ``engine._settle_decision`` when the
player leaves; who causes the moves), exactly where the single question kept it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any

from app.game.actions import MAX_OPTION_IDS
from app.game.errors import ActionError, AutomationError
from app.game.rules_state import PAGES_STEP, DecisionOption, cancelable, paged_question
from app.rules.plan import decide

if TYPE_CHECKING:
    from app.rules.plan import Plan

STEP = PAGES_STEP
# -- gaps F (review I1) -- step -> a check of a partial answer against a rule of the whole answer that more picks can never mend (raises
# ActionError): run on every page with the pages already taken, so a page that breaks it is refused while it can be answered again
CHECKS: dict[str, Callable[[Plan, Any, list[str]], object]] = {}
AGAIN_KEPT = 120  # the most of the question's own prompt a page asked again keeps (the refusal is said first)
# -- gaps H (review 5 I1) -- the whole answers refused that a question keeps (digests, the latest), and how many times a seat the server answers
# for may have it asked again from the first page
REFUSED_KEPT = 32
AUTO_RESTARTS = 2
# (the turn clock answers as the player it acts for: it says so around its actions, ``automatic``; the dummy and the test opponent are seats
# of their own, autoseat.non_human)
_AUTOMATIC: ContextVar[bool] = ContextVar("answer_pages_automatic", default=False)


@contextmanager
def automatic() -> Iterator[None]:
    """-- gaps H -- the actions sent inside are the server's answers for a player (the turn clock's: app/multiplayer/turn_clock_driver.py)."""
    token = _AUTOMATIC.set(True)
    try:
        yield
    finally:
        _AUTOMATIC.reset(token)


def _automatic(plan: Plan) -> bool:
    from app.game import autoseat

    # -- gaps J (review 7 m1) -- the seat answering (the client), not the one answered for (723.5: a person may make the dummy's choices)
    return _AUTOMATIC.get() or autoseat.non_human(plan.state, plan.client or plan.actor)


def _digest(request: dict[str, Any], whole: list[str]) -> str:
    """A refused whole answer, as kept: the same set in any order is one answer to "up to" and pick pages; an order's is its exact order."""
    key = whole if request.get("mode") == "order" else sorted(whole)
    return hashlib.sha256(",".join(key).encode()).hexdigest()[:16]


def _refused(request: dict[str, Any]) -> list[str]:
    """The digests of the whole answers refused so far (a question saved before gaps H kept the last one itself, ``refused``)."""
    kept = [str(k) for k in request.get("refused_digests") or []]
    old = request.get("refused")
    return [*kept, _digest(request, [str(i) for i in old])] if isinstance(old, list) and old else kept


class Refused(ActionError):
    """-- gaps F -- the whole answer of a paged question was refused once its last page was in. -- gaps G1 -- ``engine.compile_intent``
    compiles each answer of ``tries`` to the same page from the table as it was: one accepted, and the refusal is plain (that page can be
    answered again); none, and the answer runs again from that table and the question is asked again from its first page."""

    def __init__(self, message: str, *, tries: list[list[str]] | None = None, whole: list[str] | None = None) -> None:
        super().__init__(message)
        self.tries = tries or []
        self.whole = whole or []


class Mendable(ActionError):
    """-- gaps H (review 5 m1) -- a whole answer refused once its last page was in, which another answer to that page would mend: the refusal
    is plain (its message, never the answer), and ``answer`` (the answer to that page a trial found accepted) is for the server's own seats
    only (``dummy.Tries``: the dummy, the test opponent and the turn clock send it next instead of giving up)."""

    def __init__(self, message: str, answer: list[str]) -> None:
        super().__init__(message)
        self.answer = list(answer)


def order(plan: Plan, *, player: str, prompt: str, options: list[DecisionOption], resume: dict[str, Any]) -> None:
    """Ask ``player`` to order all ``options``; ``resume`` (the step) receives the full order."""
    n = len(options)
    if n <= MAX_OPTION_IDS:
        decide(plan, player=player, kind="order", prompt=prompt, options=options, min_choices=n, max_choices=n, resume=resume)
        return
    _ask(plan, _request(plan, "order", player, prompt, options, n, resume), resume.get("ctx"))


def pick(plan: Plan, *, player: str, prompt: str, options: list[DecisionOption], n: int, resume: dict[str, Any],
         kind: str = "choose_cards") -> None:
    """Ask ``player`` to choose exactly ``n`` of ``options``; ``resume`` (the step) receives all ``n``."""
    if n <= MAX_OPTION_IDS:
        decide(plan, player=player, kind=kind, prompt=prompt, options=options, min_choices=n, max_choices=n, resume=resume)
        return
    _ask(plan, _request(plan, "pick", player, prompt, options, n, resume, kind), resume.get("ctx"))


def choose(plan: Plan, *, player: str, kind: str, prompt: str, options: list[DecisionOption], resume: dict[str, Any],
           min_choices: int = 1, max_choices: int = 1, source: Any = None, memory_key: str | None = None, memory_context: str = "",
           display: dict[str, Any] | None = None, decider: str | None = None, blind: bool = False) -> None:
    """``decide``, for a question whose answer may name more options than one answer can (``needs_pages``): then asked a page at a
    time (``upto``), the site's ``resume`` receiving the whole answer. Any other question is ``decide``'s, exactly as it would ask it."""
    if not needs_pages(kind, options, max_choices):
        decide(plan, player=player, kind=kind, prompt=prompt, options=options, resume=resume, min_choices=min_choices,
               max_choices=max_choices, source=source, memory_key=memory_key, memory_context=memory_context, display=display,
               decider=decider, blind=blind)
        return
    request = _request(plan, "upto", player, prompt, options, max_choices, resume, kind)
    request.update({"least": max(0, min_choices), "display": display, "decider": decider, "blind": blind,
                    "source": source.id if source is not None else None})
    _ask(plan, request, resume.get("ctx"))


def needs_pages(kind: str, options: list[DecisionOption], max_choices: int) -> bool:
    """Could an answer to this question have to name more than MAX_OPTION_IDS options? (A declaration is its own intent, not options.)"""
    answerable = sum(1 for o in options if o.group != "seen")  # (the cards a player looked at, shown beside the options, are not answers)
    return kind not in ("declare_attackers", "declare_blockers") and min(max_choices, answerable) > MAX_OPTION_IDS


# The most of the question's own prompt a page keeps: its page words ("choose 250 now, the rest next", "(250 of 300 so far)") fit after it
# within a prompt's 300 characters, so they are never cut off.
PROMPT_KEPT = 200


def _request(plan: Plan, mode: str, player: str, prompt: str, options: list[DecisionOption], n: int, resume: dict[str, Any],
             kind: str = "order") -> dict[str, Any]:
    from app.game.ops import shown

    # (the card names a ‹granter#…› reference stands for are put in first, as the one question would show them, and only then is it cut:
    # never a reference cut in half)
    return {"mode": mode, "kind": kind, "player": player, "prompt": shown(plan.state, prompt)[:PROMPT_KEPT], "n": n, "done": [],
            "options": [o.model_dump(mode="json") for o in options], "final": {k: v for k, v in resume.items() if k != "ctx"}
            # -- gaps F (review M1) -- the zero-modes lock decide() puts in a question's resume (casting._rerun reads it), kept for the whole
            | ({"zero_modes_object": plan.locked_zero_modes} if plan.locked_zero_modes else {})}


def _ask(plan: Plan, request: dict[str, Any], ctx: Any) -> None:
    done = set(request["done"])
    remaining = [DecisionOption.model_validate(o) for o in request["options"] if o["id"] not in done]
    base: dict[str, Any] = {"step": STEP, "request": request, **({"ctx": ctx} if ctx is not None else {})}
    so_far = f" ({len(done)} of {request['n']} so far)" if done else ""
    prompt = _prompt(request)
    if request["mode"] == "upto":
        answerable = [o for o in remaining if o.group != "seen"]
        page = min(MAX_OPTION_IDS, request["n"] - len(done), len(answerable))
        if page <= 0:
            _finish(plan, request, ctx)
            return
        need = min(page, max(0, request["least"] - len(done)))
        more = request["n"] - len(done) > page and len(answerable) > page
        words = f"choose up to {page}{' more' if done else ''}" + (", then more" if more else "") + (" (none to finish)" if done and not need else "")
        decide(plan, player=request["player"], kind=request["kind"], prompt=f"{prompt}: {words}{so_far}", options=remaining,
               min_choices=need, max_choices=page, resume={**base, "stage": "upto"}, display=request.get("display"),
               source=plan.state.cards.get(request.get("source") or ""),
               decider=request.get("decider"), blind=bool(request.get("blind")))
        return
    if request["mode"] == "pick":
        left = request["n"] - len(done)
        if left <= 0:
            _finish(plan, request, ctx)
            return
        page = min(MAX_OPTION_IDS, left)
        decide(plan, player=request["player"], kind=request["kind"], prompt=f"{prompt}: choose {page}{' now, the rest next' if left > page else ''}{so_far}",
               options=remaining, min_choices=page, max_choices=page, resume={**base, "stage": "pick"})
        return
    if len(remaining) <= 1:
        request["done"] += [o.id for o in remaining]
        _finish(plan, request, ctx)
        return
    if len(remaining) > MAX_OPTION_IDS:
        decide(plan, player=request["player"], kind="choose_cards",
               prompt=f"{prompt}: choose the next {MAX_OPTION_IDS} in the order, you order them next{so_far}",
               options=remaining, min_choices=MAX_OPTION_IDS, max_choices=MAX_OPTION_IDS, resume={**base, "stage": "select"})
        return
    _order(plan, request, ctx, remaining)


def _prompt(request: dict[str, Any]) -> str:
    """The question's own prompt; -- gaps F -- asked again from the first page: the refusal first, the question's prompt shortened."""
    again = request.get("again")
    return f"{again}. Choose again: {request['prompt'][:AGAIN_KEPT]}" if again else str(request["prompt"])


def _order(plan: Plan, request: dict[str, Any], ctx: Any, options: list[DecisionOption]) -> None:
    so_far = f" ({len(request['done'])} of {request['n']} so far)" if request["done"] else ""
    decide(plan, player=request["player"], kind="order", prompt=f"{_prompt(request)}{so_far}",
           options=options, min_choices=len(options), max_choices=len(options),
           resume={"step": STEP, "request": request, "stage": "order", **({"ctx": ctx} if ctx is not None else {})})


def _finish(plan: Plan, request: dict[str, Any], ctx: Any) -> None:
    """Every page answered: the original step runs with the whole answer, as if it had been one (the whole answer checked as one answer
    is, effects.check_total_power: each page was checked only on its own)."""
    from app.rules import effects
    from app.rules.engine import RESUME

    whole = paged_question(request, ctx)
    effects.check_total_power(plan, whole, list(request["done"]))
    RESUME[str((whole.resume or {})["step"])](plan, whole, list(request["done"]))


def resume(plan: Plan, d: Any, chosen: list[str]) -> None:
    request, ctx = d.resume["request"], d.resume.get("ctx")
    if (again := plan.pages_refused) is not None:  # -- gaps F -- this answer's whole answer was refused (``Refused``): from the first page
        plan.pages_refused, whole_refused = None, plan.pages_whole
        seen, key = _refused(request), _digest(request, list(whole_refused or []))
        # -- gaps G1 (review 4 M1), gaps H (review 5 I1) -- a whole answer refused before (any of them, not only the last), or a seat the server
        # answers for that had it asked again AUTO_RESTARTS times already: refused plainly, never asked again once more
        if key in seen or (_automatic(plan) and int(request.get("restarts") or 0) >= AUTO_RESTARTS):
            raise ActionError(again)
        request.pop("refused", None)
        request["refused_digests"] = [*seen, key][-REFUSED_KEPT:]
        _again(plan, request, ctx, again)
        return
    whole = paged_question(request, ctx)
    if chosen == ["cancel"] and cancelable(whole):  # -- gaps F (review M2) -- the announcement the pages stand for is cancelled
        from app.rules.engine import RESUME as STEPS

        STEPS[str((whole.resume or {})["step"])](plan, whole, chosen)
        return
    offered = {o.id for o in d.options}
    if len(set(chosen)) != len(chosen) or not set(chosen) <= offered:
        return  # (engine.choose already refuses such an answer)
    if d.resume["stage"] == "upto":
        # (the answer so far checked as the whole answer is, effects.check_total_power and the site's own ``CHECKS``: a page that breaks a
        # total power cap, a party, different names or a total mana value is refused, never an earlier page the player can no longer change)
        try:
            _partial(plan, whole, [*request["done"], *chosen])
        except ActionError as exc:
            if not request["done"] or _holds(plan, whole, request["done"]):
                raise
            _again(plan, request, ctx, str(exc))  # (the pages taken break it already: no answer to this page could mend it)
            return
    earlier, before = bool(request["done"]), list(request["done"])
    request.pop("again", None)
    try:
        if d.resume["stage"] == "select":
            _order(plan, request, ctx, [o for o in d.options if o.id in set(chosen)])
            return
        request["done"] += chosen
        if d.resume["stage"] == "upto" and len(chosen) < d.max_choices:  # (fewer than a full page, none at all: the player is done)
            _finish(plan, request, ctx)
            return
        _ask(plan, request, ctx)
    except ActionError as exc:
        if not earlier or isinstance(exc, (Refused, AutomationError)):
            raise
        # -- gaps F -- refused with pages already taken: asked again, never a dead end; -- gaps G1 -- unless another answer to this page
        # would be accepted (``tries``, compiled by engine.compile_intent on the table as it was)
        # -- gaps H (review 5 m2) -- the whole answer kept for every page, a select page's too (the order given so far, then the cards chosen
        # to come next, a set: sorted), so the same answers again are refused plainly and other ones are asked again
        refused = [*before, *(sorted(chosen) if d.resume["stage"] == "select" else chosen)]
        raise Refused(str(exc), tries=_tries(d, chosen), whole=refused) from exc


def _tries(d: Any, chosen: list[str]) -> list[list[str]]:
    """-- gaps G1 (review 4 I2) -- other answers to page ``d`` that may mend a whole answer refused with ``chosen``: the smallest answer an
    "up to" page allows ("none" once the minimum is met, else the fewest it needs: some of ``chosen``, the first or the last options), the
    first and the last options of a page of exact picks, and an order's offered order and its reverse. A sample, not every answer: when none
    of them is accepted, the question is asked again from the first page, as before."""
    ids = [o.id for o in d.options if o.group != "seen"]
    need = max(0, d.min_choices)
    if d.resume["stage"] == "order":
        out = [ids, ids[::-1]]
    elif d.resume["stage"] == "select":
        out = []  # (choosing which cards come next refuses nothing: the order of the rest is still to be given)
    elif need == 0:
        out = [[]]
    else:
        out = [chosen[:need], ids[:need], ids[-need:]]
    seen: list[list[str]] = []
    for answer in out:
        if answer != chosen and answer not in seen and d.min_choices <= len(answer) <= d.max_choices:
            seen.append(answer)
    return seen


def _partial(plan: Plan, whole: Any, picks: list[str]) -> None:
    from app.rules import effects

    effects.check_total_power(plan, whole, picks)
    if (check := CHECKS.get(str((whole.resume or {}).get("step")))) is not None:
        check(plan, whole, picks)


def _holds(plan: Plan, whole: Any, picks: list[str]) -> bool:
    try:
        _partial(plan, whole, picks)
    except ActionError:
        return False
    return True


def _again(plan: Plan, request: dict[str, Any], ctx: Any, refusal: str) -> None:
    """-- gaps F -- the pages taken are dropped and the question asked again from its first page, the refusal said first."""
    from app.game.ops import shown

    request["done"] = []
    request["again"] = shown(plan.state, refusal).rstrip(". ")[:100]  # (a ‹granter#…› reference read as its name, as the prompt is)
    request["restarts"] = int(request.get("restarts") or 0) + 1  # -- gaps G1 (review 4 M1) -- how many times it was asked again
    _ask(plan, request, ctx)


RESUME = {STEP: resume}
