"""同巡内見逃しフリテン（`TEMPORARY`）の解除時点のtest（Issue #69）。

見逃したSOUTHが、自分のツモより前にチー・ポン・大明槓をして打牌し、
次のツモより前に和了牌が捨てられる局面を組む。天鳳と同じく、鳴き後の
打牌時にフリテンが解除され、ロンできることを固定する。
"""

import unittest

from _round_fixtures import (
    advance_to_seat,
    chi_action,
    daiminkan_action,
    dealt_state,
    discard,
    discard_drawn_tile,
    draw_and_discard,
    has_action_of_type,
    pon_action,
    resolve_all_pass,
    resolve_with,
)

from lisjong_engine.furiten import FuritenReason
from lisjong_engine.legal_action import RonLegalAction
from lisjong_engine.round_phase import RoundPhase
from lisjong_engine.rule_presets import TENHOU_RULES
from lisjong_engine.seat import Seat

# 白の暗刻で役を持つSOUTHの聴牌形。2p5p8p待ち。
# 9sをポンして3pを打つと、4p7p待ちになる。
_SOUTH_PON_HAND = (
    "5z",
    "5z",
    "5z",
    "2m",
    "3m",
    "4m",
    "3p",
    "4p",
    "5p",
    "6p",
    "7p",
    "9s",
    "9s",
)
# 白の暗刻で役を持つSOUTHの1s単騎の聴牌形。
# 2mを3m4mでチーして1sを打つと、5m8m待ちになる（喰い替えにならない）。
_SOUTH_CHI_HAND = (
    "5z",
    "5z",
    "5z",
    "3m",
    "4m",
    "5m",
    "6m",
    "7m",
    "8m",
    "7p",
    "8p",
    "9p",
    "1s",
)
# SOUTH以外は対子・聴牌・SOUTHの捨て牌へのチー候補を持たない。
# WESTだけは下家からのポン局面を作るため發（7z）の対子と9sを持つ。
_OTHER_HANDS = {
    Seat.EAST: (
        "1m",
        "9m",
        "1p",
        "4p",
        "6p",
        "2s",
        "3s",
        "5s",
        "8s",
        "1z",
        "2z",
        "3z",
        "4z",
    ),
    Seat.WEST: (
        "1m",
        "9m",
        "1p",
        "5p",
        "9p",
        "3s",
        "9s",
        "7z",
        "7z",
        "1z",
        "2z",
        "3z",
        "4z",
    ),
    Seat.NORTH: (
        "1m",
        "9m",
        "2p",
        "5p",
        "8p",
        "2s",
        "4s",
        "5s",
        "8s",
        "1z",
        "2z",
        "3z",
        "4z",
    ),
}
# 誰も反応できないツモ牌。
_QUIET = "6z"


def _state(south_hand: tuple[str, ...], draws: tuple[str, ...]):
    return dealt_state(
        hands={**_OTHER_HANDS, Seat.SOUTH: south_hand},
        draws=draws,
        with_dead_wall=True,
        rules=TENHOU_RULES,
    )


class TemporaryFuritenReleaseTest(unittest.TestCase):
    def _miss_ron(self, state, discarder: Seat, tile_name: str) -> None:
        """`discarder`が和了牌を打ち、SOUTHがロンを見逃す。"""
        advance_to_seat(state, discarder)
        draw_and_discard(state, discarder, tile_name)
        self.assertTrue(has_action_of_type(state, Seat.SOUTH, RonLegalAction))
        resolve_all_pass(state)
        self.assertEqual(
            state.furiten_reasons(Seat.SOUTH),
            frozenset({FuritenReason.TEMPORARY}),
        )

    def _assert_discard_after_call_releases(self, state, tile_name: str) -> None:
        # 鳴いた時点ではまだ解除されない。
        self.assertEqual(
            state.furiten_reasons(Seat.SOUTH),
            frozenset({FuritenReason.TEMPORARY}),
        )
        discard(state, Seat.SOUTH, tile_name)
        self.assertEqual(state.furiten_reasons(Seat.SOUTH), frozenset())
        # 打牌に誰も反応できない場合は、反応windowを開かずに次のツモへ進む。
        self.assertIs(state.phase, RoundPhase.AWAITING_DRAW)

    def _assert_ron_before_next_draw(self, state, discarder: Seat, tile: str) -> None:
        draw_and_discard(state, discarder, tile)
        self.assertTrue(has_action_of_type(state, Seat.SOUTH, RonLegalAction))

    def test_pon_from_kamicha_then_discard_releases_furiten(self) -> None:
        state = _state(_SOUTH_PON_HAND, (_QUIET, _QUIET, "8p", _QUIET, "9s", "7p"))
        self._miss_ron(state, Seat.WEST, "8p")

        advance_to_seat(state, Seat.EAST)
        draw_and_discard(state, Seat.EAST, "9s")
        resolve_with(state, {Seat.SOUTH: pon_action(state, Seat.SOUTH)})
        self._assert_discard_after_call_releases(state, "3p")

        self._assert_ron_before_next_draw(state, Seat.WEST, "7p")

    def test_pon_from_toimen_then_discard_releases_furiten(self) -> None:
        state = _state(_SOUTH_PON_HAND, (_QUIET, _QUIET, "8p", "9s", "7p"))
        self._miss_ron(state, Seat.WEST, "8p")

        draw_and_discard(state, Seat.NORTH, "9s")
        resolve_with(state, {Seat.SOUTH: pon_action(state, Seat.SOUTH)})
        self._assert_discard_after_call_releases(state, "3p")

        self._assert_ron_before_next_draw(state, Seat.WEST, "7p")

    def test_pon_from_shimocha_then_discard_releases_furiten(self) -> None:
        # NORTHの8pを見逃した後、EASTの發をWESTがポンしてSOUTHの手番を
        # 飛ばし（逆巡副露）、WESTの打牌をSOUTHがポンする。
        state = _state(_SOUTH_PON_HAND, (_QUIET, _QUIET, _QUIET, "8p", "7z", "7p"))
        self._miss_ron(state, Seat.NORTH, "8p")

        draw_and_discard(state, Seat.EAST, "7z")
        resolve_with(state, {Seat.WEST: pon_action(state, Seat.WEST)})
        # 他家の副露で自分の手番が飛ばされても解除されない。
        self.assertEqual(
            state.furiten_reasons(Seat.SOUTH),
            frozenset({FuritenReason.TEMPORARY}),
        )
        discard(state, Seat.WEST, "9s")
        self.assertEqual(
            state.furiten_reasons(Seat.SOUTH),
            frozenset({FuritenReason.TEMPORARY}),
        )
        resolve_with(state, {Seat.SOUTH: pon_action(state, Seat.SOUTH)})
        self._assert_discard_after_call_releases(state, "3p")

        self._assert_ron_before_next_draw(state, Seat.WEST, "7p")

    def test_chi_from_kamicha_then_discard_releases_furiten(self) -> None:
        state = _state(_SOUTH_CHI_HAND, (_QUIET, _QUIET, "1s", _QUIET, "2m", "8m"))
        self._miss_ron(state, Seat.WEST, "1s")

        advance_to_seat(state, Seat.EAST)
        draw_and_discard(state, Seat.EAST, "2m")
        resolve_with(state, {Seat.SOUTH: chi_action(state, Seat.SOUTH)})
        self._assert_discard_after_call_releases(state, "1s")

        self._assert_ron_before_next_draw(state, Seat.WEST, "8m")

    def test_daiminkan_releases_furiten_by_the_rinshan_draw(self) -> None:
        state = _state(_SOUTH_PON_HAND, (_QUIET, _QUIET, "8p", _QUIET, "5z", "2p"))
        self._miss_ron(state, Seat.WEST, "8p")

        advance_to_seat(state, Seat.EAST)
        draw_and_discard(state, Seat.EAST, "5z")
        resolve_with(state, {Seat.SOUTH: daiminkan_action(state, Seat.SOUTH)})
        self.assertEqual(
            state.furiten_reasons(Seat.SOUTH),
            frozenset({FuritenReason.TEMPORARY}),
        )
        state.draw_rinshan(Seat.SOUTH)
        self.assertEqual(state.furiten_reasons(Seat.SOUTH), frozenset())
        discard_drawn_tile(state, Seat.SOUTH)
        self.assertIs(state.phase, RoundPhase.AWAITING_DRAW)

        self._assert_ron_before_next_draw(state, Seat.WEST, "2p")

    def test_own_draw_releases_furiten_without_a_call(self) -> None:
        state = _state(
            _SOUTH_PON_HAND,
            (_QUIET, _QUIET, "8p", _QUIET, _QUIET, "1z", "2p"),
        )
        self._miss_ron(state, Seat.WEST, "8p")

        advance_to_seat(state, Seat.SOUTH)
        draw_and_discard(state, Seat.SOUTH)
        self.assertEqual(state.furiten_reasons(Seat.SOUTH), frozenset())

        self._assert_ron_before_next_draw(state, Seat.WEST, "2p")


if __name__ == "__main__":
    unittest.main()
