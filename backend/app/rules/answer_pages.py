"""-- answer pages -- a question that needs more picks than one answer can name (``Choose.option_ids``: at most MAX_OPTION_IDS), asked a
page at a time, the way ``graveyard_order`` pages its big orders.

* ``order``: the player orders every option ("put them on the bottom of your library in any order", 401.4). Up to MAX_OPTION_IDS
  options it is today's single order question. Past that: choose the next MAX_OPTION_IDS cards, then order those, again and again until
  what is left fits one order question (a lone last card needs no question). Any order of all the cards can be built that way.
* ``pick``: the player chooses exactly ``n`` options ("discard 300 cards"): pages of MAX_OPTION_IDS (the last one smaller), each among
  the options not chosen yet.

Only when every page is answered does the original step run, exactly as one answer would have run it (the same resume, the full option
list, the full answer): one move, the same hides and the same notes, so what anyone else sees or learns is what the single question
gave them. The pages go to the same player as the question would have, with the same options (cards they may already see while
choosing). The resume's ``ctx`` stays at the top of each page's resume (decide's source card, 608.2; ``engine._settle_decision`` when the
player leaves; who causes the moves), exactly where the single question kept it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.game.actions import MAX_OPTION_IDS
from app.game.rules_state import PAGES_STEP, DecisionOption, paged_question
from app.rules.plan import decide

if TYPE_CHECKING:
    from app.rules.plan import Plan

STEP = PAGES_STEP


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


# The most of the question's own prompt a page keeps: its page words ("choose 250 now, the rest next", "(250 of 300 so far)") fit after it
# within a prompt's 300 characters, so they are never cut off.
PROMPT_KEPT = 200


def _request(plan: Plan, mode: str, player: str, prompt: str, options: list[DecisionOption], n: int, resume: dict[str, Any],
             kind: str = "order") -> dict[str, Any]:
    from app.game.ops import shown

    # (the card names a ‹granter#…› reference stands for are put in first, as the one question would show them, and only then is it cut:
    # never a reference cut in half)
    return {"mode": mode, "kind": kind, "player": player, "prompt": shown(plan.state, prompt)[:PROMPT_KEPT], "n": n, "done": [],
            "options": [o.model_dump(mode="json") for o in options], "final": {k: v for k, v in resume.items() if k != "ctx"}}


def _ask(plan: Plan, request: dict[str, Any], ctx: Any) -> None:
    done = set(request["done"])
    remaining = [DecisionOption.model_validate(o) for o in request["options"] if o["id"] not in done]
    base: dict[str, Any] = {"step": STEP, "request": request, **({"ctx": ctx} if ctx is not None else {})}
    so_far = f" ({len(done)} of {request['n']} so far)" if done else ""
    if request["mode"] == "pick":
        left = request["n"] - len(done)
        if left <= 0:
            _finish(plan, request, ctx)
            return
        page = min(MAX_OPTION_IDS, left)
        decide(plan, player=request["player"], kind=request["kind"], prompt=f"{request['prompt']}: choose {page}{' now, the rest next' if left > page else ''}{so_far}",
               options=remaining, min_choices=page, max_choices=page, resume={**base, "stage": "pick"})
        return
    if len(remaining) <= 1:
        request["done"] += [o.id for o in remaining]
        _finish(plan, request, ctx)
        return
    if len(remaining) > MAX_OPTION_IDS:
        decide(plan, player=request["player"], kind="choose_cards",
               prompt=f"{request['prompt']}: choose the next {MAX_OPTION_IDS} in the order, you order them next{so_far}",
               options=remaining, min_choices=MAX_OPTION_IDS, max_choices=MAX_OPTION_IDS, resume={**base, "stage": "select"})
        return
    _order(plan, request, ctx, remaining)


def _order(plan: Plan, request: dict[str, Any], ctx: Any, options: list[DecisionOption]) -> None:
    so_far = f" ({len(request['done'])} of {request['n']} so far)" if request["done"] else ""
    decide(plan, player=request["player"], kind="order", prompt=f"{request['prompt']}{so_far}",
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
    offered = {o.id for o in d.options}
    if len(set(chosen)) != len(chosen) or not set(chosen) <= offered:
        return  # (engine.choose already refuses such an answer)
    if d.resume["stage"] == "select":
        _order(plan, request, ctx, [o for o in d.options if o.id in set(chosen)])
        return
    request["done"] += chosen
    _ask(plan, request, ctx)


RESUME = {STEP: resume}
