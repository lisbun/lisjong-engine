"""ロン・フリテン・立直後暗槓の設定3つのtest（Issue #74）。

設定を足す前の動き（既定値）と、設定を有効にした時の動きを、同じ局面で比べる。
"""

import unittest
from dataclasses import replace

from _round_fixtures import (
    action_of_type,
    actions_of,
    advance_to_seat,
    dealt_state,
    discard,
    draw_and_discard,
    has_action_of_type,
    pon_action,
    resolve_all_pass,
    resolve_with,
    ron_action,
    tile_type,
)

from lisjong_engine.furiten import FuritenReason
from lisjong_engine.legal_action import (
    AnkanLegalAction,
    RonLegalAction,
)
from lisjong_engine.round_event import MissedRonRecordedEvent
from lisjong_engine.rule_presets import (
    M_LEAGUE_RULES,
    MAHJONG_SOUL_RULES,
    TENHOU_RULES,
)
from lisjong_engine.rules import RiichiAnkanPolicy, RuleSet
from lisjong_engine.seat import Seat
from lisjong_engine.winning import find_winning_tile_types
from lisjong_engine.yaku import Yaku

_PRESETS = (RuleSet.default(), TENHOU_RULES, MAHJONG_SOUL_RULES, M_LEAGUE_RULES)


def _hand(names: str) -> tuple[str, ...]:
    return tuple(names.split())


def _ankan(state, seat: Seat) -> None:
    state.apply(
        seat,
        action_of_type(state, seat, AnkanLegalAction),
        expected_revision=state.revision,
    )


def _pass_if_open(state) -> None:
    if state.reacting_seats:
        resolve_all_pass(state)


class HouteiAfterRinshanTest(unittest.TestCase):
    """SOUTHは1z単騎、EASTは最後の打牌で1zを切る。"""

    _EAST = _hand("9m 9m 9m 1p 5p 9p 2s 4s 9s 1z 2z 3z 4z")
    _OTHERS = _hand("4m 8m 1p 5p 9p 2s 4s 9s 2z 3z 4z 5z 7z")
    # 6m7m8mの一気通貫などが付かない、役のない手。
    _YAKULESS = _hand("1m 2m 3m 5m 6m 7m 2p 3p 4p 6s 7s 8s 1z")
    # 白の暗刻で、河底がなくても役がある手。
    _WITH_YAKU = _hand("1m 2m 3m 5m 6m 7m 2p 3p 4p 5z 5z 5z 1z")
    _DEAD_WALL = _hand("6z 6z 6z 7z 3p 3p 3s 3s 5s 5s 8p 8p 7p 7p")

    def _after_rinshan(self, south: tuple[str, ...], rules: RuleSet):
        """残り1枚でEASTが暗槓し、嶺上牌を引いて1zを切った直後。"""
        others = self._OTHERS
        if south is self._WITH_YAKU:
            others = tuple("7z" if name == "5z" else name for name in others)
        state = dealt_state(
            hands={
                Seat.EAST: self._EAST,
                Seat.SOUTH: south,
                Seat.WEST: others,
                Seat.NORTH: self._OTHERS,
            },
            draws=("9m",),
            live_wall_size=54,
            dead_wall=self._DEAD_WALL,
            rules=rules,
        )
        state.draw(Seat.EAST)
        _ankan(state, Seat.EAST)
        _pass_if_open(state)
        state.draw_rinshan(Seat.EAST)
        discard(state, Seat.EAST, "1z")
        self.assertEqual(state.remaining_count, 0)
        return state

    def test_presets_keep_no_houtei_after_a_rinshan_draw(self) -> None:
        for rules in _PRESETS:
            with self.subTest(rules=rules.name):
                state = self._after_rinshan(self._YAKULESS, rules)
                self.assertFalse(has_action_of_type(state, Seat.SOUTH, RonLegalAction))

    def test_the_setting_allows_a_ron_with_houtei_alone(self) -> None:
        rules = replace(RuleSet.default(), houtei_after_rinshan_enabled=True)
        state = self._after_rinshan(self._YAKULESS, rules)

        resolve_with(state, {Seat.SOUTH: ron_action(state, Seat.SOUTH)})
        result = state.finalize_pending_win(expected_revision=state.revision)

        self.assertTrue(result.is_last_tile)
        self.assertEqual(self._yaku(result), {Yaku.HOUTEI})

    def test_the_setting_adds_houtei_to_a_hand_with_another_yaku(self) -> None:
        expected = {
            False: {Yaku.WHITE_DRAGON},
            True: {Yaku.WHITE_DRAGON, Yaku.HOUTEI},
        }
        for enabled, yaku in expected.items():
            with self.subTest(enabled=enabled):
                rules = replace(RuleSet.default(), houtei_after_rinshan_enabled=enabled)
                state = self._after_rinshan(self._WITH_YAKU, rules)
                resolve_with(state, {Seat.SOUTH: ron_action(state, Seat.SOUTH)})
                result = state.finalize_pending_win(expected_revision=state.revision)
                self.assertIs(result.is_last_tile, enabled)
                self.assertEqual(self._yaku(result), yaku)

    def test_houtei_after_a_normal_draw_does_not_depend_on_the_setting(self) -> None:
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                state = dealt_state(
                    hands={
                        Seat.EAST: self._EAST,
                        Seat.SOUTH: self._YAKULESS,
                        Seat.WEST: self._OTHERS,
                        Seat.NORTH: self._OTHERS,
                    },
                    draws=("6z",),
                    live_wall_size=53,
                    with_dead_wall=True,
                    rules=replace(
                        RuleSet.default(), houtei_after_rinshan_enabled=enabled
                    ),
                )
                draw_and_discard(state, Seat.EAST, "1z")
                self.assertEqual(state.remaining_count, 0)
                self.assertTrue(has_action_of_type(state, Seat.SOUTH, RonLegalAction))

    def test_the_setting_does_not_apply_before_the_last_discard(self) -> None:
        rules = replace(RuleSet.default(), houtei_after_rinshan_enabled=True)
        state = dealt_state(
            hands={
                Seat.EAST: self._EAST,
                Seat.SOUTH: self._YAKULESS,
                Seat.WEST: self._OTHERS,
                Seat.NORTH: self._OTHERS,
            },
            draws=("9m",),
            live_wall_size=55,
            dead_wall=self._DEAD_WALL,
            rules=rules,
        )
        state.draw(Seat.EAST)
        _ankan(state, Seat.EAST)
        _pass_if_open(state)
        state.draw_rinshan(Seat.EAST)
        discard(state, Seat.EAST, "1z")
        self.assertEqual(state.remaining_count, 1)
        self.assertFalse(has_action_of_type(state, Seat.SOUTH, RonLegalAction))

    def _yaku(self, result) -> set[Yaku]:
        (winner,) = result.winners
        (candidate,) = winner.score_selection.max_score_candidates
        return {match.yaku for match in candidate.hand_value.yaku_evaluation.matches}


class YakulessWaitFuritenTest(unittest.TestCase):
    """SOUTHは1m（役なし）と5z（役牌）のシャンポン待ち。"""

    _SHANPON = _hand("1m 1m 5z 5z 2p 3p 4p 6p 7p 8p 4s 5s 6s")
    _EAST = _hand("9m 9m 9m 1p 5p 9p 2s 7s 9s 1z 2z 3z 4z")
    _OTHERS = _hand("4m 7m 1p 5p 9p 2s 7s 9s 1z 2z 3z 4z 8m")

    def _state(self, rules: RuleSet, draws: tuple[str, ...], south=None):
        """EASTとSOUTHがツモ切りし、WESTのツモ番になった状態。"""
        state = dealt_state(
            hands={
                Seat.EAST: self._EAST,
                Seat.SOUTH: self._SHANPON if south is None else south,
                Seat.WEST: self._OTHERS,
                Seat.NORTH: self._OTHERS,
            },
            draws=("6z", "6z", *draws),
            with_dead_wall=True,
            rules=rules,
        )
        advance_to_seat(state, Seat.WEST)
        return state

    def _missed(self, state) -> list[MissedRonRecordedEvent]:
        return [e for e in state.events if isinstance(e, MissedRonRecordedEvent)]

    def _enabled(self) -> RuleSet:
        return replace(RuleSet.default(), yakuless_wait_furiten_enabled=True)

    def test_presets_keep_a_ron_after_a_yakuless_wait_passed(self) -> None:
        for rules in _PRESETS:
            with self.subTest(rules=rules.name):
                state = self._state(rules, ("1m", "5z"))
                draw_and_discard(state, Seat.WEST, "1m")
                self.assertFalse(has_action_of_type(state, Seat.SOUTH, RonLegalAction))
                resolve_all_pass(state)
                self.assertEqual(state.furiten_reasons(Seat.SOUTH), frozenset())
                self.assertEqual(self._missed(state), [])
                draw_and_discard(state, Seat.NORTH, "5z")
                self.assertTrue(has_action_of_type(state, Seat.SOUTH, RonLegalAction))

    def test_the_setting_blocks_the_ron_until_the_own_discard(self) -> None:
        state = self._state(self._enabled(), ("1m", "5z", "7z", "6z", "5z"))
        draw_and_discard(state, Seat.WEST, "1m")
        self.assertFalse(has_action_of_type(state, Seat.SOUTH, RonLegalAction))
        resolve_all_pass(state)
        self.assertEqual(
            state.furiten_reasons(Seat.SOUTH), frozenset({FuritenReason.TEMPORARY})
        )
        self.assertEqual(
            self._missed(state),
            [MissedRonRecordedEvent(Seat.SOUTH, FuritenReason.TEMPORARY)],
        )

        draw_and_discard(state, Seat.NORTH, "5z")
        self.assertFalse(has_action_of_type(state, Seat.SOUTH, RonLegalAction))
        resolve_all_pass(state)
        # すでにフリテンの間に当たり牌が通っても、記録は増えない。
        self.assertEqual(len(self._missed(state)), 1)

        draw_and_discard(state, Seat.EAST, "7z")
        _pass_if_open(state)
        draw_and_discard(state, Seat.SOUTH, "6z")
        _pass_if_open(state)
        self.assertEqual(state.furiten_reasons(Seat.SOUTH), frozenset())
        draw_and_discard(state, Seat.WEST, "5z")
        self.assertTrue(has_action_of_type(state, Seat.SOUTH, RonLegalAction))

    def test_calling_and_discarding_also_releases_it(self) -> None:
        state = self._state(self._enabled(), ("1m", "5z"))
        draw_and_discard(state, Seat.WEST, "1m")
        resolve_all_pass(state)
        draw_and_discard(state, Seat.NORTH, "5z")
        resolve_with(state, {Seat.SOUTH: pon_action(state, Seat.SOUTH)})
        self.assertIn(FuritenReason.TEMPORARY, state.furiten_reasons(Seat.SOUTH))

        discard(state, Seat.SOUTH, "4s")

        self.assertNotIn(FuritenReason.TEMPORARY, state.furiten_reasons(Seat.SOUTH))

    def test_a_kan_tile_is_not_a_yakuless_wait(self) -> None:
        """暗槓は、国士無双以外の当たり牌が槓に使われても対象にならない。"""
        rules = replace(self._enabled(), kokushi_ankan_chankan_enabled=True)
        state = dealt_state(
            hands={
                Seat.EAST: _hand("9m 9m 9m 2p 5p 8p 2s 4s 7s 1p 4p 7p 6s"),
                # 6m・9m待ちで、役のない手。
                Seat.SOUTH: _hand("7m 8m 1m 2m 3m 2p 3p 4p 6p 7p 8p 2s 2s"),
                Seat.WEST: _hand("1m 1p 9p 1s 9s 1z 2z 3z 4z 5z 6z 7z 7z"),
                Seat.NORTH: _hand("4m 5m 1p 5p 9p 3s 5s 8s 1z 2z 3z 4z 5z"),
            },
            draws=("9m",),
            with_dead_wall=True,
            rules=rules,
        )
        state.draw(Seat.EAST)
        _ankan(state, Seat.EAST)
        self.assertTrue(has_action_of_type(state, Seat.WEST, RonLegalAction))
        self.assertFalse(has_action_of_type(state, Seat.SOUTH, RonLegalAction))
        resolve_all_pass(state)
        self.assertEqual(state.furiten_reasons(Seat.SOUTH), frozenset())
        self.assertIn(FuritenReason.TEMPORARY, state.furiten_reasons(Seat.WEST))

    def test_a_tile_that_does_not_complete_the_hand_changes_nothing(self) -> None:
        state = self._state(self._enabled(), ("9s",))
        draw_and_discard(state, Seat.WEST, "9s")
        _pass_if_open(state)
        self.assertEqual(state.furiten_reasons(Seat.SOUTH), frozenset())
        self.assertEqual(self._missed(state), [])


class ConcealedWaitAnkanTest(unittest.TestCase):
    """立直後にツモった牌で暗槓できるかを、局の中で確かめる。"""

    _OTHERS = {
        Seat.SOUTH: _hand("9m 9m 2p 3p 7p 2s 3s 7s 1z 2z 3z 4z 6z"),
        Seat.WEST: _hand("9m 7m 2p 3p 7p 2s 3s 7s 1z 2z 3z 4z 6z"),
        Seat.NORTH: _hand("7m 8m 2p 3p 7p 2s 3s 7s 1z 2z 3z 4z 6z"),
    }

    def _riichi_then_draw(self, policy, hand: str, draws: str):
        """EASTが1巡目に立直し、2巡目のツモを引いた状態。"""
        state = dealt_state(
            hands={**self._OTHERS, Seat.EAST: _hand(hand)},
            draws=_hand(draws),
            with_dead_wall=True,
            rules=replace(RuleSet.default(), riichi_ankan_policy=policy),
        )
        draw_and_discard(state, Seat.EAST, "7z", declares_riichi=True)
        _pass_if_open(state)
        self.assertTrue(state.is_riichi_established(Seat.EAST))
        advance_to_seat(state, Seat.EAST)
        state.draw(Seat.EAST)
        return state

    def test_the_fourth_copy_of_a_wait_can_be_used_only_with_the_new_policy(
        self,
    ) -> None:
        expected = {
            RiichiAnkanPolicy.PRESERVE_WAIT_AND_DECOMPOSITION: False,
            RiichiAnkanPolicy.PRESERVE_WAIT_ONLY: False,
            RiichiAnkanPolicy.PRESERVE_CONCEALED_WAIT_ONLY: True,
        }
        for policy, allowed in expected.items():
            with self.subTest(policy=policy):
                state = self._riichi_then_draw(
                    policy,
                    "1m 1m 1m 2m 3m 4m 4m 4p 5p 6p 5s 5s 5s",
                    "7z 5z 5z 6z 1m",
                )
                self.assertIs(
                    has_action_of_type(state, Seat.EAST, AnkanLegalAction), allowed
                )

    def test_the_waits_used_for_winning_still_exclude_used_up_tiles(self) -> None:
        state = self._riichi_then_draw(
            RiichiAnkanPolicy.PRESERVE_CONCEALED_WAIT_ONLY,
            "1m 1m 1m 2m 3m 4m 4m 4p 5p 6p 5s 5s 5s",
            "7z 5z 5z 6z 1m 4m",
        )
        _ankan(state, Seat.EAST)
        _pass_if_open(state)
        state.draw_rinshan(Seat.EAST)
        discard_id = state.drawn_tile_id
        action = next(
            a
            for a in actions_of(state, Seat.EAST)
            if getattr(a, "tile_id", None) == discard_id
        )
        state.apply(Seat.EAST, action, expected_revision=state.revision)
        _pass_if_open(state)

        waits = find_winning_tile_types(
            state.hand_tiles(Seat.EAST), state.melds(Seat.EAST)
        )
        self.assertEqual(waits, {tile_type("4m")})
        draw_and_discard(state, Seat.SOUTH, "4m")
        self.assertTrue(has_action_of_type(state, Seat.EAST, RonLegalAction))


if __name__ == "__main__":
    unittest.main()
