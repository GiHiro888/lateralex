# Baseline run — parablex-coding (final-quality)

Reference output for the [VERIFICATION](../VERIFICATION.md) overlap step. A real run of `parablex-coding` in this repo's home environment, so other-model/other-runtime runs on the same target can be compared against it.

- **model:** claude-sonnet-4-6
- **runtime:** Claude Code
- **skill:** parablex-coding (final-quality)
- **target:** `expense-app.html` — a single-file HTML receipt/expense-tallying app (~1228 lines, localStorage). Same app family as [`origin/fable5-audit-transcript.md`](../origin/fable5-audit-transcript.md), but a **later, hardened version** (most of Fable 5's High/Medium items are already fixed).
- **date:** 2026-06-13 (updated; supersedes the initial 2026-06-13 run on the prior revision)
- redaction: paths/personal info removed; the source contains no embedded personal data.

---

# Overall rating
**A−** (release-ready. No critical/high issues. One Medium (design-level) + a few Low items remain.)

# Critical issues
None.

# High
None. (Notably, the prior High from the Fable 5 source — "no orphan-record repair UI" — is now **resolved**: orphan section + revert/delete UI at L254-279, L386-393, L855-895.)

# Medium
1. **CSP relies on `'unsafe-inline'`** (L6: `script-src 'self' 'unsafe-inline'`; `style-src 'unsafe-inline'`). The page uses one inline `<script>` and inline `style=` attributes, so CSP cannot block injected inline script — XSS safety rests **entirely on `escapeHtml`** (L449-451), not on CSP. Acceptable for a single file, but the CSP is closer to documentation than enforcement. Resolution requires an architectural decision (externalize script/style vs. accept current posture) — left to human judgment. `confidence: high`
2. ~~`crypto.randomUUID()` undefined over plain `http://`~~ — **resolved**. `generateId()` (L322-329) falls back to a `Date.now()`/`Math.random()`-based id (matching `ID_PATTERN`) when `crypto.randomUUID` is unavailable. Verified via Playwright with `crypto.randomUUID` stubbed out: generated id `id-mqcaoj6z-v5hj0ey3`, no console errors. `confidence: high`

# Low
1. **Crafted-import inconsistency**: `isValidExpense` (L461-463) accepts `settlement_id` independent of `status`. A hand-edited JSON with `status:"未"` + `settlement_id` (or `"済"` without a matching settlement) can slip in; the orphan UI mitigates the latter, the former can double-count via `revertToUnpaid` (L974-1000). Import-only vector. Tightening direction (reject vs. auto-correct) not yet decided. `confidence: mid`
2. **Asymmetric import warnings**: `importMergeData` warns about resulting orphans (L1174, L1190-1195); wholesale `importData` (L1103) has no such check. `confidence: high`
3. ~~`editingId` not reset on import/clear-all~~ — **resolved**. New `exitEditMode()` (L599-604) is called from `importData` (L1131), `importMergeData` (L1185), `restoreBackup` (L1048), and `clearAll` (L1219). Verified via Playwright: after each data-replacement path, the register button reverts to "支出を登録", the edit-mode indicator hides, and `editingId === null`. `confidence: high`
4. ~~Duplicate form-reset code in 3 places~~ — **resolved**. Extracted to `resetForm()` (L589-597), called from L683, L692, L721.
5. **No integrity check** between `settlement.total` and the sum of its member expenses on import. Behavior on mismatch (warn / auto-fix / reject) not yet decided. `confidence: mid`
6. ~~Magic number `maxlength="2020"` undocumented~~ — **resolved**. HTML comment added at L143 (`MAX_ITEMS(20) × (MAX_ITEM_LENGTH(100) + newline) = 2020`).
7. **Blocking `alert()`/`confirm()`** used throughout — fine for a personal tool, but not styleable and interrupts flow. `confidence: high`

# Missing requirements
None. Orphan repair UI, mobile layout, backup management, and date-format validation are all present.

# Good implementations
- **Consistent XSS defense**: `escapeHtml` on all dynamic insertions including attribute values; whitelist validation via `PAYMENT_METHODS` / `TAX_RATES` / `ID_PATTERN` / `DATE_PATTERN` (L309-312, L454-468).
- **CSV-injection mitigation**: `csvSafe` (L1064-1067) escapes leading `= + - @ \t \r`; UTF-8 BOM for Excel (L1080).
- **Layered data protection**: load-time `isValidDb` + corrupted-data quarantine (L545-561), auto-backup before destructive ops (`createBackup`), `MAX_BACKUPS` pruning (L572-577), `clearAll` 3-step confirm + backup prompt (L1206-1224).
- **Backup management UI** with restore/delete (L998-1061) — resolves the source's Medium "unbounded backup accumulation".
- **Backward/forward compatibility**: new fields optional in `isValidExpense` (L464-476).
- **calcTax float mitigation** (L333-338): integer math + epsilon avoids `1080/1.08 → 999.99…` errors.
- **Mobile**: `.table-wrapper { overflow-x:auto }` (L52) + media query (L76-92) + scroll hint — resolves the source's Medium "mobile overflow". Verified via Playwright screenshot at 375px width.
- **CSP present** + all-`addEventListener` event delegation (no inline handlers in body).
- **`generateId()` fallback** (L322-329): keeps id format consistent with `ID_PATTERN` even when `crypto.randomUUID` is unavailable.
- **`resetForm()` / `exitEditMode()`** (L589-604): isolates DOM side-effects, removes prior duplication, and centralizes edit-mode exit so all data-replacement paths stay consistent.

# Features to implement next
1. **CSP `'unsafe-inline'` policy decision**: externalize inline script/style for a nonce/hash policy, or document the current posture as intentional (architectural decision, human judgment required).
2. **Unify import validation**: decide and apply a consistent policy for Low-1 (crafted `status`/`settlement_id`), Low-2 (orphan warning parity between `importData`/`importMergeData`), and Low-5 (settlement-total integrity check).

`confidence: high` (all findings verified directly against the source line numbers; resolved items additionally verified via Playwright/Chromium browser runs against the target app, outside this repo).
