---
phase: quick-261210-sko
plan: 01
type: execute
requirements: []
---

# 261210-sko: token-optimise the anofox-forecast skills without losing accuracy

Executed inline. Same method as anofox-ml PR #116 and credentia #1298.

1. Descriptions name the user's tasks as triggers instead of listing every function
   (always-loaded text; target ≥ 35 % shorter).
2. Bodies organised around tasks; `SKILL.md` keeps the workflow, core calls and the
   gotchas that cause wrong results. Full signatures, parameter tables and rarely needed
   surfaces move to `reference/*.md` beside the skill, loaded on demand (progressive
   disclosure). Phase/decision IDs, change history and "previously this was a bug" notes
   are dropped; every fact that changes what a user writes or how they read a result stays.
3. Every SQL block in skills + reference files passes `scripts/check_doc_snippets.py`
   against a HEAD build; every `ts_*` name resolves.
4. Task-based evaluation: realistic tasks answered from the skill text only; fix what is
   missed.
