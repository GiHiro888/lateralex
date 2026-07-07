# lateralexを他モデルランタイムへ移植する

> 状態：設計意図であり、実証済みの事実ではない——本ファイルの内容はCodex/Geminiに対して一切実行していない。将来の移植がゼロからではなく「ここまでは既に分離済み」から始められるよう存在する。

## モデル非依存の部分（そのまま流用）

- **`core/DOCTRINE.md` / `.ja.md`** — 9原則・重大度ルーブリック・confidence方式。Claude固有の言い回しなし
- **`core/agents/{plan,research,execution}/prompt.md` / `.ja.md`** — 各エージェントの指示全文。「あなたはXを与えられ、Yを受け取り、Zを産出しなければならない」という形式で書かれており、特定のtool-calling APIではなくモデルそのものに向けている
- **`core/agents/*/capabilities.json`** — 抽象能力フラグ（`reads_files`・`writes_files`・`runs_commands`・`web_search`・`web_fetch`）。特定ランタイムのtool名一覧ではない
- **`core/references/checklist-*.md`、`K-段階的機能追加-小分けタスク設計.md`** — 純粋なドメイン知識、ランタイム結合なし
- **`schemas/*.schema.json`** — JSON Schema draft 2020-12。ここではPythonの`jsonschema`ライブラリで検証しているが、schemaファイル自体はランタイム非依存——どの言語のJSON Schemaバリデータでも動作する
- **`scripts/lateralex/`** — 純粋なPython（`vocab.py`・`validate.py`・`route.py`・`logger.py`・`pipeline_dryrun.py`）。このパッケージにはClaude Code API呼び出しが一切なく、JSONファイルの読み書きのみ。実質的な意思決定エンジンそのものであり、呼び出し元が変わるだけで移植は不要
- **`fixtures/`** — golden/smoke/invalid JSONと凍結済みparablexトランスクリプト。新ランタイム自身の回帰テストにそのまま再利用可能

## Claude Code固有の部分（置き換えが必要）

- **`.claude/agents/lateralex-{plan,research,execution}.md`** — Claude Codeのサブエージェントfrontmatter形式（`name`/`description`/`tools`/`model`）の薄いポインタ。移植には対象ランタイムの同等機構が必要：Codex自身のサブエージェント/ツール定義機構、またはGeminiのエージェント設定。各`capabilities.json`フラグを対象ランタイムの実際の権限/ツール一覧へ変換する（各`.claude/agents/*.md`の`tools:`行が、本リポジトリで採用した変換の参照例）
- **`adapters/claude-code/DISPATCHER.md`** — 運用手順書。「Agent tool」「メインセッション」等Claude Code固有の起動モデルで記述。移植には新ランタイムがサブタスクを起動し出力を受け取る方法に応じた同等の手順書（またはコード）が必要——**ロジック**（入力組立→検証→起動→hop保存→出力検証→ルーティング→決定に従う）はそのまま流用可能。起動の仕組みだけが異なる

## 移植チェックリスト

1. `core/`・`schemas/`・`scripts/`・`fixtures/`・`tests/`・`pytest.ini`を無変更でコピー
2. 決定論層がランタイム固有の要素を一切必要としないことを確認：`pytest`は同一結果でpassするはず（LLMに一切触れないため）
3. 新ランタイムの`.claude/agents/*.md`相当（エージェント定義）をエージェントごとに作成。各々が同じ`core/agents/<name>/prompt.md`を指す
4. 新ランタイムの`DISPATCHER.md`相当を作成——hopループのロジックは同じ、起動呼び出しのみ異なる
5. golden 3hop expense-appフィクスチャを新ディスパッチャで一度手動実行し、別途`python -m lateralex.pipeline_dryrun`でも実行する——`core/VERIFICATION.md`のLevel3により、**ルーティング決定は完全一致するはず**（同じJSON入力・同じroute.pyなので、これは構築上保証される。一致しなければ移植のどこかでhopの組立が変わったということであり、「ランタイムの違い」として片付けてよいものではない）
6. Level3の**内容**側（新モデルの実際の指摘が参照runと実質的に重複するか）だけが真にランタイム依存の部分——これこそが移植の本当のテストであり、配管部分ではない
