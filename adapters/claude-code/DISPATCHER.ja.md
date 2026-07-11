# DISPATCHER — Claude Codeオーケストレーション手順書

> Claude Codeメインセッション＝ディスパッチャ。Agent toolでサブエージェントを起動し、`scripts/lateralex/route.py`の決定に従う。ルーティングを自分で判断**しない**——route.pyの決定が権威であり、ディスパッチャが上書きしてよい提案ではない。本文書を読んでいるのがメインセッション自身であれば：以下の手順を厳密に実行する。「出力が問題なさそうだから」と`validate`/`route`呼び出しを省略しない。

## 前提条件

lateralexには2つの運用モードがある：

- **スタンドアロン開発モード**（本文書のデフォルト。`pytest`／`pipeline_dryrun`によるREADMEのテスト運用で使用）：**cwd = `works/lateralex/`** で起動（または`cd`）——`agents/lateralex-{plan,research,execution}.md`はClaude Code起動時のプロジェクトディレクトリからしか読み込まれない。以下の全パス（`scripts/...`・`schemas/...`・`logs/runs/...`）はこのcwdからの相対パス
- **プラグインモード**（`/plugin install lateralex@lateralex`でインストール済み）：cwd制約なし——プラグインの`agents/`・`skills/lateralex/SKILL.md`はセッションのcwdに関わらず自動発見される。以下でlateralexリポジトリルート相対と書かれている全パス（`scripts/...`・`schemas/...`・`core/...`・`fixtures/...`）は代わりに`${CLAUDE_PLUGIN_ROOT}/<path>`として解決する。`scripts/lateralex`配下を叩くBash呼び出しはサブシェルで包み、メインセッション自身のcwdを汚さない：例 `(cd "$CLAUDE_PLUGIN_ROOT" && python -m lateralex.validate ...)`。`logs/runs/<task_id>/`はこのモードでは`${CLAUDE_PLUGIN_ROOT}/logs/runs/...`ではない——プラグインキャッシュは更新で上書きされ得るため、hop履歴は作業対象プロジェクト側に書く：`<target-project>/.lateralex/logs/runs/<task_id>/`。この上書きルールの正本は`skills/lateralex/SKILL.md`を参照

- Python依存関係導入済み：`pip install -r scripts/requirements.txt`（またはvenv。`python3 -m venv`がクロスファイルシステムマウント上で失敗する場合は、ネイティブなパス上（例：`~/.venvs/lateralex`）にvenvを作り、`python -m lateralex.*`をpytest外で直接実行する際は`PYTHONPATH=scripts`を指定する）
- 実際の作業対象プロジェクト（ユーザー依頼による）はlateralex自体とは**別ディレクトリ**の場合がある（例：`../Expense tracking/`）。問題ない——cwd=lateralex（スタンドアロンモード）または`${CLAUDE_PLUGIN_ROOT}`（プラグインモード）はエージェント定義・スクリプトの読込にのみ影響し、Executionが読み書きできる対象を制限しない。`work_units[]`のパスはlateralexではなく**その対象プロジェクト**からの相対パスで与える

## 新規タスク開始

1. `task_id = lx-<YYYYMMDD>-<HHMMSS>-<短いスラッグ>`を採番（`^lx-\d{8}-\d{6}-[a-z0-9-]+$`に一致させる）
2. `lateralex.logger`自体には単体CLIは無い——Pythonから呼ぶか、`mkdir -p logs/runs/<task_id>/artifacts`で代替する（ディスパッチャ＝あなたが直接ディレクトリを作ってよい。スクリプト化したいなら`lateralex.logger.init_run`は冪等）
3. Plan入力（`schemas/plan.input.schema.json`）を組み立てる：`request_text`・`context_files[]`・`constraints[]`・任意で`deadline`
4. Agent tool呼び出しを不正な入力に浪費する前に検証：`python -m lateralex.validate --kind input --agent plan --file <tmpfile>`

## hopループ

各hopごとに：

1. **Agent toolでサブエージェントを起動**（`lateralex-plan`/`lateralex-research`/`lateralex-execution`）、組み立てた入力を渡す。サブエージェント自身の指示により、該当出力schemaに準拠した ` ```json ` フェンス1個のみを出力するはず——その部分を自分で抽出する。周辺の散文は信用しない
2. **生のhopファイルを保存**：`logs/runs/<task_id>/hop-NN.<agent>.json`（NN=hop番号ゼロ埋め）——検証**前**に保存する（壊れた応答も記録として残したい）
3. **validate＋routeをまとめて実行** ——最も簡潔なのは以下のPython呼び出し1回：
   ```python
   from lateralex.logger import process_hop
   decision = process_hop(run_dir, task_id, hop_number, agent, hop_file_path)
   ```
   これでschema検証・`hop-NN.<agent>.json`（失敗時は`.invalid.json`）保存・`decision-NN.json`保存・`run.jsonl`イベント追記・`state.json`カウンタ更新が1回で完了する（シェルから直接叩く場合は`python -m lateralex.route --agent <agent> --handoff <hop_file>`でも決定は得られるが、保存・ログ・カウンタ更新は自分で行う必要がある——`process_hop`を推奨）
4. **`decision["outcome"]`に機械的に従う**：

   | `outcome` | 対応 |
   |---|---|
   | `route` | 次エージェントの入力を組み立て（下記）、`decision["next"]`でループを繰り返す |
   | `done` | run完了。人間向けに`logs/runs/<task_id>/summary.md`を書いて停止 |
   | `human` | `decision["reason"]`と直近hopの`human_decisions[]`（あれば）をユーザーに提示。**停止して待つ**——ユーザーが応答するまで、どのエージェントも再起動しない |
   | `retry_same_agent` | `decision["next"]`（同一エージェント）を再起動。今回の検証エラーを入力に含めて修正させる。これは`max_schema_retries`を1回消費する——2回連続失敗はroute.py自身のガードにより自動的に`human`へ（自分で計算する必要はない） |

5. **次エージェントの入力組立**（該当schema準拠）：
   - → `research`：`{"plan_envelope": <Plan hopのエンベロープ全体>, "focus_request_ids": [<planのpayload.research_requestsから>]}`
   - → `execution`：`{"plan_envelope": <Planエンベロープ>, "research_envelope": <Researchエンベロープ。ルートがResearchを経由した場合のみ>}`
   - → `plan`（replan再突入）：新規Plan入力として扱い、`prior_outputs`に`[<Planエンベロープ>, <Researchエンベロープ>]`を設定

   組み立てた各入力は、Agent tool呼び出しの前に検証する（`python -m lateralex.validate --kind input --agent <agent> --file ...`）

## 人間エスカレーション

`decision["outcome"] == "human"`の場合：`decision["reason"]`をそのまま提示し、起因となったhopの`human_decisions[]`（`question`＋`options[]`＋`context`）があれば併せて提示する。ユーザーの回答後は、その回答を次の入力に織り込んでhopループを再開する（通常はPlan再突入、または決定範囲が狭ければExecutionの次バッチへ直接）

## 中断したrunの再開

runディレクトリの`state.json`にカウンタがある。最大番号の`hop-NN.*.json`が中断箇所を示す。文脈再構築が必要なら`run.jsonl`で全履歴を読み、そこからhopループを再開する——過去のhopを再実行する必要はない

## 能力フォールバック（弱いモデル／手動運用）

上記すべては人間が手動で行える設計：`python -m lateralex.validate`／`python -m lateralex.route`を直接実行し、JSONを読み、手動で判断する。parablex V1と同じfloor（性能の底上げではない）思想——強いモデルでも弱いモデルでも人間でも、schemaがそのまま検証プロトコルになる

## 小タスクバイパス

全ての依頼にフル3hopパイプラインが必要なわけではない。Plan自身の出力が`research_needed: false`かつ`work_units[]`が単一エントリなら、上記ループは自然に2hop（Plan→Execution→done）に収まる——別途「Planを飛ばす」近道は用意していない。Planの`scope_check`基準点と監査証跡を失うコストは、1hop分の節約に見合わないため。本当に些細な依頼にはlateralexそのものを使わない——監査証跡を残す価値がある程度の作業向け
