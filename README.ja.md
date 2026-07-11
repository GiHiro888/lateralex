# lateralex

> *[parablex](../BUSkills/parablex/)を、単一Markdownスキルから「Plan / Research / Execution」3エージェント＋JSON契約＋決定論ルーティングへ再構築したもの。*

[English](README.md) | **日本語**

lateralexはparablexのV2後継。監査・調査・執筆の規律は同じだが、1スキル=1Markdownレポートではなく、構造化JSONをやり取りする3エージェントの連携パイプラインへ組み替えた。

parablex自体は**凍結・参照専用**。そのDOCTRINE・チェックリスト・出自であるFable 5監査トランスクリプトの実物は、本プロジェクトの回帰基準として[`fixtures/golden/`](fixtures/golden/)へそのままコピーしてある。

## なぜ改修ではなく再構築か

parablexは単一のMarkdownプロンプトスキル：入力を読み、固定見出しに従い、1つのMarkdownレポートを出す。人間が1スキルずつ手動で回す分には十分だが、合成できない——「何をすべきか整理する」「事実を裏取りする」「成果物を作る」の間に機械検証可能な契約がなく、自動で行き来する仕組みもない。lateralexはこの3関心をJSON Schema契約付きのエージェントに分割する：
- **決定論的なPythonルータ**が明示述語で次の一手を決める——モデルの気分ではない
- 全ハンドオフをschema検証・ログ記録するため、runを監査・再開できる
- モデル非依存のコア（`core/`）は他ランタイムへの移植性を保つ。Claude Code固有なのは`.claude/agents/`のみ

## アーキテクチャ

```
Plan Agent  --route_request-->  Research Agent  --route_request-->  Execution Agent
    |                                  |                                   |
    +------------ 全ホップをscripts/lateralexが検証・記録 ------------------+
```

| | Plan | Research | Execution |
|---|---|---|---|
| やること | 目的/制約/成功基準/作業単位に構造化。リスク列挙 | 根拠収集・既存コード解析・反証探索 | Writing+Coding統合。成果物/差分/テスト結果産出 |
| やらないこと | 実行しない | 捏造しない・計画を書換えない | 計画外に手を出さない |
| parablex由来 | parablex-plan＋coding/feature-planモード | parablex-research | parablex-coding(security/final-quality)＋parablex-writing |

ルーティングは提案ではなく決定関数：各エージェントは`route_request`を提案するが、`scripts/lateralex/rules.json`に駆動される`scripts/lateralex/route.py`が最終権威を持つ。ループガードと、提案との不一致が続いた場合の人間エスカレーションを備える。

## 構成
```
lateralex/
  .claude-plugin/
    plugin.json              # プラグインマニフェスト（name/version/description/repository）
    marketplace.json          # 本リポジトリ単体を単一プラグインのマーケットプレイスとしても機能させる
  core/                     # モデル非依存 — DOCTRINE・エージェントプロンプト・チェックリスト・VERIFICATION
    DOCTRINE.md / .ja.md
    agents/{plan,research,execution}/prompt.md + capabilities.json
    references/             # checklist-*.md（parablex由来）・K-ノート
    VERIFICATION.md
  schemas/                  # JSON Schema (draft 2020-12) —契約そのもの
    vocab.json, envelope.schema.json, rules.schema.json,
    {plan,research,execution}.{input,output}.schema.json, routing.decision.schema.json
  scripts/lateralex/        # Python: vocab.py, validate.py, route.py, rules.json, logger.py, pipeline_dryrun.py
  agents/                   # Claude Codeサブエージェント薄アダプタ（プラグインルート直下がデフォルト発見先。パスは${CLAUDE_PLUGIN_ROOT}基準）
  skills/lateralex/SKILL.md # Skillツールのエントリポイント。監査・調査・計画・執筆系キーワードでトリガー
  adapters/claude-code/DISPATCHER.md   # 運用手順書（メインセッション/Python分担）
  fixtures/
    golden/                 # parablexトランスクリプト＋baseline凍結コピー。黄金ハンドオフJSON（json/）
    smoke/                  # 手動確認用の最小2-3hop例
    invalid/                # schema別の否定系
  tests/                    # pytest: vocab / validate / route / logger / golden fixtures
  pytest.ini                # pythonpath=scripts でlateralexパッケージを解決
  logs/runs/                # 実行ごとのJSONL＋hopファイル（gitignore。良質なrunはfixtures/goldenへ昇格）
```

## 使い方（Claude Code）

**プラグインとして（汎用利用の推奨方法）** — 本リポジトリから任意のプロジェクトへインストール。cwd制約なし：
```
/plugin marketplace add GiHiro888/lateralex
/plugin install lateralex@lateralex
```
その後、監査・調査・計画・執筆系のキーワードを含む依頼でトリガーする（全トリガー語は`skills/lateralex/SKILL.md`参照）。このskillが[`adapters/claude-code/DISPATCHER.md`](adapters/claude-code/DISPATCHER.md)を読み、そこに書かれたリポジトリ相対パスを全て`${CLAUDE_PLUGIN_ROOT}`基準で解決する——詳細はDISPATCHER.mdの前提条件セクション「プラグインモード」の注記を参照。

**スタンドアロン開発チェックアウト**（開発時、または下記の`pytest`／`pipeline_dryrun`運用向け）：`agents/`が直接読み込まれるよう、`cwd = works/lateralex/`でClaude Codeを起動する。[`adapters/claude-code/DISPATCHER.md`](adapters/claude-code/DISPATCHER.md)手順に従う：メインセッションが入力を組み立て、Agent toolでサブエージェントを起動、ハンドオフJSONを保存、`python -m lateralex.route`で次の一手を決定論的に決める——モデルに次に何がしたいか尋ねるのではない。

## テスト
```
pip install -r scripts/requirements.txt   # jsonschema, pytest
pytest                                     # 69テスト：vocab・schema検証・ルーティング述語・logger・golden fixture
python -m lateralex.pipeline_dryrun --task-id lx-demo \
  --hop plan:fixtures/golden/json/plan-output.expense-app.json \
  --hop research:fixtures/golden/json/research-output.expense-app.json \
  --hop execution:fixtures/golden/json/execution-output.expense-app.json
```
（`python3 -m venv`がシンボリックリンクエラーで失敗する場合、クロスファイルシステムマウント上にいる可能性が高い——ネイティブなパスにvenvを作る。例：`python3 -m venv ~/.venvs/lateralex`）

## 能力フォールバック
弱いモデルで運用する場合は、人間が`validate.py`/`route.py`を手動実行し、各hopのJSONを直接確認する。schemaがそのまま検証プロトコルになる。

## 状態
schema群・決定論層（`validate.py`/`route.py`/`logger.py`）・DOCTRINE・3エージェント全プロンプト・DISPATCHER手順書・VERIFICATIONは実装・テスト済み（69テスト合格、golden 3hop expense-appフィクスチャのE2Eドライラン含む）。他モデルランタイム（Codex/Gemini）への移植性は`core/`/`schemas/`/`scripts/`分離を除き未検証——移植側で既に分離済みの部分と、これから書く必要がある部分は[`adapters/README.md`](adapters/README.md)参照。本READMEの中で唯一、実証済みの事実ではなく設計意図に留まる主張。

## ライセンス
MIT — [LICENSE](LICENSE)参照。© 2026 GiHiro888。
