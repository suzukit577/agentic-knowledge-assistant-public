# Contract: corpus-bound evaluation run

[English](../../../../../specs/003-corpus-discovery/contracts/evaluation-run.md) · [文書一覧](../../../index.md)

## Preflight

- Suiteの`corpus_id`と`corpus_version`はactive manifestと完全一致させる。
- 不一致時は質問、embedding、Chat APIを呼び出さず、run fileも作らない。

## Run metadata

既存のrun項目に次を追加する。

```json
{
  "corpus_id": "digital-agency-guidelines",
  "corpus_version": "2026-07-15"
}
```

## Exit status

- `0`: 全caseで期待挙動と必須criteriaを満たす。
- `1`: runtime failure、期待挙動不一致、または必須criteria未達が1件以上ある。
- `2`: suiteとactive corpusの不一致など、評価開始前の設定エラー。

結果保存が可能な品質失敗ではrunを保存し、preflight失敗では保存しない。
