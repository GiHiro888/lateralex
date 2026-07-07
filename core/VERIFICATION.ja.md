# VERIFICATION — lateralexのrunが「機能した」ことの証明

あるモデル/ランタイム上でlateralexのrunが**機能した**ことを、証拠をもって示す方法——単に出力を生成しただけでなく。parablex V1の4段階モデル（`fixtures/golden/`の原資料）を踏襲。実質的な変更点：Level1の構造検証が散文ルーブリックの目視ではなく実際のJSON Schema（`scripts/lateralex/validate.py`）で強制される点、およびルーティング（Level3）が別モデル呼び出しではなく決定論的Pythonになった点——そのため「実質的に重複」ではなく**完全一致**を要求できる。

## 「機能した」の4段階

| レベル | 主張 | 証拠 |
|---|---|---|
| 0 | **起動** | `logs/runs/<task_id>/`が存在し、`hop-01.*.json`が最低1件ある |
| 1 | **形式準拠** | `validate.py`がhopを出力schemaに対して受理（自動化）＋下記の定性ルーブリックが8/9以上（schemaは*形状*を強制するが、`trigger_condition`が実際に具体的かは採点しない） |
| 2 | **内容妥当** | `validate.py --check-refs`が未解決の`file:行番号`/URL引用ゼロ、かつ真陽性サンプリングで根拠となる主張が実在すると確認（refが解決することは引用の実在を証明するが、指摘内容が正確であることは証明しない） |
| 3 | **移植可能／同等** | 別モデル/ランタイムで同一タスクを実行：ルーティング決定が**完全一致**（route.pyは決定論的——同一hop内容・カウンタなら別モデルでも同じ`decision["next"]`になるはずで、「近い」では不十分）、かつHigh/Medium指摘が参照runと実質的に重複 |

Level0-2は「ここで機能した」を証明。Level3は「別モデルでも同等に機能した」を主張するのに必要——lateralexにおいて、この主張のルーティング半分は程度問題ではなく、完全に正しいかバグかのどちらかである。

## 証明パッケージ（最低限）

1. **環境メタ情報** — モデルID・ランタイム・run時点の本リポジトリの`git rev-parse HEAD`
2. **固定入力** — `task_id`のrunディレクトリ全体（`hop-*.json`・`decision-*.json`・`run.jsonl`）
3. **schema合格** — `pytest tests/`がgreen、またはディレクトリ内全hopに対する`python -m lateralex.validate`のアドホック実行
4. **ルーブリック採点** — 下記9原則チェックリストを、フィールドの**存在**ではなく**内容**に対して採点
5. **真陽性サンプリング** — `self_review.severity_findings[]`／`research.output.payload.answers[]`からmin(5, 総数)件を抽出し、引用行/出典が実在し主張が成立するか確認
6. *(Level3)* **ルーティング同値性** — 同じhop列を`pipeline_dryrun.run_pipeline`に再投入し、`decision["outcome"]`/`decision["next"]`を元のrunと比較。差異があれば（route.py・rules.json・hop組立のいずれかの）バグであり、許容できるばらつきではない
7. *(Level3)* **参照runとの重複度** — 参照run（例：`fixtures/golden/`）と指摘を比較。重複率・見落としを記録

## ルーブリック — DOCTRINE 9原則準拠（Level1・定性側）

payloadの**存在**ではなく**内容**を採点する（schemaは既にフィールドの存在を保証済み）：

- [ ] **結論先出し** — `verdict`/`self_review`が実際に判断を先頭に置いているか（入力の言い換えで終わっていないか）
- [ ] **根拠主義** — 各指摘の`ref`/`evidence[]`が具体的か（実在の`file:行番号`か、「コード参照」で済ませていないか）
- [ ] **重大度ランク** — DOCTRINEルーブリックに照らして妥当か（何でも反射的に「Medium」にしていないか）
- [ ] **confidence明記** — `confidence`が実際の確信度を反映しているか（毎回デフォルト値をコピペしていないか）
- [ ] **人間判断の分離** — `human_decisions[]`/`open_questions[]`が実際に人間しか決められない事項か（作業の押し付けになっていないか）
- [ ] **網羅チェックリスト** — 該当する`core/references/checklist-*.md`カテゴリが目に見える形で網羅されているか（1〜2個だけで終わっていないか）
- [ ] **実行可能な次手** — `work_units[]`/`open_items[]`の`acceptance`/`suggested_route`が実質的か（曖昧なプレースホルダでないか）
- [ ] **強みも明記** — `strengths[]`が実質的な内容か（形だけのエントリでないか）
- [ ] **越権しない** — `scope_check.within_plan`／`fabrication_check`／依頼外の実行の有無が、フラグの値だけでなく実際の挙動と一致しているか

合格基準（目安）：Level1は**8/9以上**

## 真陽性サンプリング（Level2）

- サンプル数：min(5, 総指摘数)
- 各件について：(a) `validate.py --check-refs`が引用を解決するか (b) 記述された問題がコード上で実在するか (c) 重大度は妥当か
- 記録：真陽性／偽陽性／検証不能。合格基準目安：**真陽性80%以上・未解決引用0件**

## ルーティング同値性（Level3・V2新設）

- 完了済みrunのhop列（順序通りの`hop-*.json`）を取得
- 同じ`rules.json`を使い`python -m lateralex.pipeline_dryrun`（または`run_pipeline()`直接呼出）で再投入
- 各`decision["outcome"]`/`decision["next"]`を元の`decision-NN.json`と比較。**完全一致が必須**——Pythonであってモデル呼び出しではない。不一致はルール変更・hop組立の違い・バグのいずれかであり、「モデルによる許容差」ではない

## 参照runとの重複度（Level3・内容側）

- 参照＝`fixtures/golden/json/*.json`（または実runを昇格させたもの）
- 文言ではなく指摘の内容でマッピング。重複／参照のみ（見落とし）／新規を報告
- 合格基準目安：**参照のHigh/Critical指摘の60%以上を再現**

## Run記録テンプレート（検証ごとに複製）

```markdown
# lateralex verification — <YYYY-MM-DD>
- model: <id>          runtime: <name/version>
- lateralex commit: <hash>
- task_id: <lx-...>    hops: <N>    outcome: <done/human/...>

## ルーブリック(Level1):  _ /9
[9項目のチェック結果を貼付]

## 真陽性サンプリング(Level2):  TP _ / FP _ / 検証不能 _
| # | 指摘 | ref解決? | 実在? | 重大度妥当? |

## ルーティング同値性(Level3):  一致 / 不一致（不一致内容を記述）

## 参照runとの重複度(Level3):  重複 _ / 見落とし _ / 新規 _

## 判定
到達レベル: 0 / 1 / 2 / 3。備考：
```

> 基準：`fixtures/golden/origin-fable5-audit-transcript.md`（Fable 5・出自）と`fixtures/golden/baseline-claude.md`（Claude）はparablex V1の凍結参照run。`fixtures/golden/json/*.json`はそのJSON契約への再構成であり、重複度検証と`tests/test_golden_fixtures.py`のschema忠実性証明の両方に使用。
