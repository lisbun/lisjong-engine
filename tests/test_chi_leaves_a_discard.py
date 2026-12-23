"""切れる牌がなくなるチーを合法手にしないことのtest（Issue #72）。

喰い替えの制限により残りの手牌を1枚も切れなくなるチーは、成立しても
打牌できない。候補の列挙から、チーの適用後の打牌候補までを通して固定する。
"""

import unittest
from itertools import combinations, combinations_with_replacement

from _round_fixtures import (
    actions_of,
    chi_action,
    dealt_state,
    discard,
    draw_and_discard,
    has_action_of_type,
    pon_action,
    resolve_all_pass,
    resolve_with,
    tiles,
)

from lisjong_engine.discard import Discard
from lisjong_engine.legal_action import (
    ChiLegalAction,
    DiscardLegalAction,
    PassLegalAction,
    PonLegalAction,
)
from lisjong_engine.legal_actions import RoundView, derive_legal_actions
from lisjong_engine.meld import Chi
from lisjong_engine.player_state import PlayerState
from lisjong_engine.round_event import DrawSource
from lisjong_engine.round_phase import RoundPhase
from lisjong_engine.rule_presets import (
    M_LEAGUE_RULES,
    MAHJONG_SOUL_RULES,
    TENHOU_RULES,
)
from lisjong_engine.rules import RuleSet
from lisjong_engine.seat import Seat
from lisjong_engine.wind import Wind

_ALL_RULES = (RuleSet.default(), TENHOU_RULES, MAHJONG_SOUL_RULES, M_LEAGUE_RULES)


def _view(phase: RoundPhase, hand: PlayerState, rules: RuleSet, **overrides):
    players = {seat: PlayerState(seat) for seat in Seat}
    players[Seat.SOUTH] = hand
    return RoundView(
        phase=phase,
        players=players,
        seat_winds=dict(zip(Seat, Wind, strict=True)),
        prevailing_wind=Wind.EAST,
        rules=rules,
        round_start_points={seat: rules.starting_points for seat in Seat},
        remaining_count=40,
        can_draw_rinshan=True,
        **overrides,
    )


def _reaction_actions(called: str, hand: tuple[str, ...], rules: RuleSet):
    """EASTが`called`を切った直後の、下家SOUTHの合法手と物理牌を返す。"""
    target, *hand_tiles = tiles(called, *hand)
    view = _view(
        RoundPhase.AWAITING_REACTIONS,
        PlayerState(Seat.SOUTH, tuple(hand_tiles)),
        rules,
        current_seat=None,
        pending_discarder=Seat.EAST,
        pending_discard=Discard(target, is_tsumogiri=True),
        pending_discard_source=DrawSource.LIVE_WALL,
    )
    by_id = {tile.id: tile for tile in (target, *hand_tiles)}
    return derive_legal_actions(view, Seat.SOUTH), by_id


def _chi_shapes(called: str, hand: tuple[str, ...], rules: RuleSet | None = None):
    """チーに使う2枚の数字の組を、重複を除いて返す。"""
    actions, by_id = _reaction_actions(called, hand, rules or RuleSet.default())
    return {
        tuple(
            sorted(
                by_id[tile_id].tile_type.rank for tile_id in action.consumed_tile_ids
            )
        )
        for action in actions
        if isinstance(action, ChiLegalAction)
    }


def _single_suit_hands():
    """鳴かれる牌と4枚の手牌の数字を、同じ牌が5枚以上になる組を除いて返す。"""
    for called in range(1, 10):
        for ranks in combinations_with_replacement(range(1, 10), 4):
            if ranks.count(called) < 4:
                yield (called, *ranks)


def _is_run(run) -> bool:
    low, middle, high = sorted(tile.tile_type.rank for tile in run)
    return low + 1 == middle == high - 1


class ChiCandidateTest(unittest.TestCase):
    def test_a_chi_that_leaves_no_discard_is_not_offered(self) -> None:
        cases = {
            "筋喰い替えの牌だけが残る": ("1m", ("2m", "3m", "4m", "4m")),
            "筋喰い替えの牌だけが残る（上側）": ("9m", ("7m", "8m", "6m", "6m")),
            "現物だけが残る": ("1m", ("2m", "3m", "1m", "1m")),
            "嵌張で現物だけが残る": ("3m", ("2m", "4m", "3m", "3m")),
            "現物と筋の2種類だけが残る": ("3m", ("4m", "5m", "3m", "6m")),
            "2副露でも起きる": ("1m", ("1m", "2m", "3m", "4m", "4m", "4m", "4m")),
        }
        for rules in _ALL_RULES:
            for name, (called, hand) in cases.items():
                with self.subTest(rules=rules.name, case=name):
                    actions, _ = _reaction_actions(called, hand, rules)
                    self.assertFalse(
                        any(isinstance(action, ChiLegalAction) for action in actions)
                    )
                    self.assertTrue(
                        any(isinstance(action, PassLegalAction) for action in actions)
                    )

    def test_a_chi_that_leaves_one_discard_is_still_offered(self) -> None:
        cases = {
            "筋の外の1枚が残る": ("1m", ("2m", "3m", "4m", "5m"), {(2, 3)}),
            "嵌張の両隣は筋にならない": (
                "3m",
                ("2m", "4m", "1m", "3m"),
                {(1, 2), (2, 4)},
            ),
            "同じ数字でも別の色なら切れる": ("1m", ("2m", "3m", "4p", "4p"), {(2, 3)}),
            "使った牌と同じ牌種の残りは切れる": (
                "1m",
                ("2m", "3m", "3m", "4m"),
                {(2, 3)},
            ),
        }
        for rules in _ALL_RULES:
            for name, (called, hand, expected) in cases.items():
                with self.subTest(rules=rules.name, case=name):
                    self.assertEqual(_chi_shapes(called, hand, rules), expected)

    def test_offered_exactly_when_the_discard_step_has_an_action(self) -> None:
        """1色の4枚手すべてで、鳴く前の判定と鳴いた後の打牌候補が一致する。"""
        rules = RuleSet.default()
        refused = 0
        for called, *ranks in _single_suit_hands():
            names = tuple(f"{rank}m" for rank in ranks)
            actions, by_id = _reaction_actions(f"{called}m", names, rules)
            offered = {
                action.consumed_tile_ids
                for action in actions
                if isinstance(action, ChiLegalAction)
            }
            target, *hand = by_id.values()
            for consumed in combinations(hand, 2):
                if not _is_run((target, *consumed)):
                    continue
                left = tuple(tile for tile in hand if tile not in consumed)
                after = _view(
                    RoundPhase.AWAITING_DISCARD,
                    PlayerState(
                        Seat.SOUTH, left, melds=(Chi(target, consumed, Seat.EAST),)
                    ),
                    rules,
                    current_seat=Seat.SOUTH,
                )
                can_discard = bool(derive_legal_actions(after, Seat.SOUTH))
                self.assertEqual(
                    tuple(tile.id for tile in consumed) in offered,
                    can_discard,
                    (called, ranks),
                )
                refused += not can_discard
        self.assertGreater(refused, 0)

    def test_a_pon_candidate_is_unchanged(self) -> None:
        # ポンでは、残りが鳴いた牌と同種だけになるには同じ牌が5枚要る。
        actions, _ = _reaction_actions(
            "4m", ("4m", "4m", "4m", "5m"), RuleSet.default()
        )
        self.assertEqual(
            sum(isinstance(action, PonLegalAction) for action in actions), 3
        )


# SOUTHは5z・6z・2pを順にポンして、手牌を4枚にする。
_PON_PAIRS = ("5z", "5z", "6z", "6z", "2p", "2p")
_OTHER_HANDS = {
    Seat.EAST: tuple("7m 9m 1p 4p 7p 2s 5s 8s 1z 2z 3z 4z 9p".split()),
    Seat.WEST: tuple("7m 9m 1p 4p 7p 3s 6s 9s 1z 2z 3z 4z 8p".split()),
    Seat.NORTH: tuple("8m 6m 1p 4p 7p 3s 5s 9s 1z 2z 3z 4z 6p".split()),
}


class ChiThroughTheRoundTest(unittest.TestCase):
    def _state_with_four_tiles(self, four: tuple[str, ...], spares: tuple[str, ...]):
        """3副露・手牌`four`のSOUTHに、EASTが1mを切った直後まで進める。"""
        state = dealt_state(
            hands={**_OTHER_HANDS, Seat.SOUTH: (*_PON_PAIRS, *four, *spares)},
            draws=("5z", "7z", "7z", "6z", "7z", "7z", "2p", "8m", "6m", "1m"),
        )
        rounds = (
            ("5z", spares[0], "7z", "7z"),
            ("6z", spares[1], "7z", "7z"),
            ("2p", spares[2], "8m", "6m"),
        )
        for east, south, west, north in rounds:
            draw_and_discard(state, Seat.EAST, east)
            resolve_with(state, {Seat.SOUTH: pon_action(state, Seat.SOUTH)})
            discard(state, Seat.SOUTH, south)
            self._pass_if_open(state)
            for seat, name in ((Seat.WEST, west), (Seat.NORTH, north)):
                draw_and_discard(state, seat, name)
                self._pass_if_open(state)
        draw_and_discard(state, Seat.EAST, "1m")
        self.assertEqual(len(state.hand_tiles(Seat.SOUTH)), 4)
        self.assertEqual(len(state.melds(Seat.SOUTH)), 3)
        return state

    def _pass_if_open(self, state) -> None:
        if state.reacting_seats:
            resolve_all_pass(state)

    def test_2344m_cannot_chi_1m_and_the_round_continues(self) -> None:
        state = self._state_with_four_tiles(
            ("2m", "3m", "4m", "4m"), ("1s", "7s", "8s")
        )

        self.assertFalse(has_action_of_type(state, Seat.SOUTH, ChiLegalAction))

        resolve_all_pass(state)
        self.assertIs(state.phase, RoundPhase.AWAITING_DRAW)
        self.assertIs(state.current_seat, Seat.SOUTH)

    def test_2345m_can_chi_1m_and_must_discard_5m(self) -> None:
        state = self._state_with_four_tiles(
            ("2m", "3m", "4m", "5m"), ("1s", "7s", "8s")
        )
        five = next(
            tile for tile in state.hand_tiles(Seat.SOUTH) if tile.tile_type.rank == 5
        )

        resolve_with(state, {Seat.SOUTH: chi_action(state, Seat.SOUTH)})

        self.assertIs(state.phase, RoundPhase.AWAITING_DISCARD)
        self.assertEqual(actions_of(state, Seat.SOUTH), (DiscardLegalAction(five.id),))
        discard(state, Seat.SOUTH, "5m")
        self.assertEqual(
            [tile.tile_type.rank for tile in state.hand_tiles(Seat.SOUTH)], [4]
        )


if __name__ == "__main__":
    unittest.main()
