# lisjong-engine

日本式リーチ麻雀のルール判定・状態管理・対局進行を担当する。「その機能がなくても麻雀を正しく進行できるか」で責務を判断し、なくてもよい評価・戦略は置かない。

**作業の前に[開発の共通ルール](https://github.com/lisbun/lisjong-project/blob/main/docs/development-rules.md)を読む。** 要点: 予測に相手の手牌や未来を入れない。課金・ランク戦・公開・新しい牌譜や依存の追加は事前承認。秘密情報・牌譜・モデルをcommitしない。mainへ直接pushせず、自動テストの成功後にmergeする。

## 固有の決まり

- AI、RiichiEnv、RiichiLab、通信・認証・学習へ依存しない。実行時の依存は空を保つ。
- ルールの仕組みと個別の設定は `RuleSet` で分ける。同じ入力とseedから同じ対局を再現できるようにする。
- 外部サービスのルールを推測で実装しない。
- 合法手の境界、状態の遷移、異常な入力、再現性を優先してテストする。

## 確認

通常版CPython 3.14を使う。変更に関係するテストと、`python -m ruff format --check .`・`python -m ruff check .` を手元で実行する。全件（`python -m unittest discover -s tests -v`）はGitHub Actionsで確認する。
