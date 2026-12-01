"""REPEAT while controlling another player (723): the controller's Repeat panel lists the sequence the server repeats, the controlled
player's own recorded actions (Repeat acts for the player they act as, 723.5), which the controller may see (723.4: what is visible to the
controlled player is visible to its controller). Nobody else sees them."""

from __future__ import annotations

from app.game.control import controller_of
from app.rules.view import rules_view
from tests.game_helpers import act
from tests.test_rules_conditionals import to_hand
from tests.test_rules_wave18h_player_control import bobs_turn, card_db, cast_on, table  # noqa: F401  (card_db: the fixture)


def test_the_controller_sees_the_controlled_players_repeatable_actions(cards):
    s = table(cards)
    gem = to_hand(s, "Hidden Gem", "p2")
    cast_on(s, "Worst Fears", "p2")
    bobs_turn(s)
    st = s.state
    assert st.rules.priority == "p2" and controller_of(st, "p2") == "p1"
    act(s, "p1", type="move", card_ids=[gem.id], to={"zone": "battlefield", "player": "p2"})
    act(s, "p1", type="activate_ability", card_id=gem.id, ability=0)  # (Alice, for Bob: recorded as Bob's action)
    labels = s.state.rules.recent_labels["p2"]
    assert labels and labels[-1] == "Activate Hidden Gem"
    assert rules_view(s.state, "p1", cards)["repeatable"] == labels  # (what Repeat would repeat for Bob)
    assert "Activate Hidden Gem" not in rules_view(s.state, "p3", cards)["repeatable"]
