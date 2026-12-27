# CLI Contract: Retrieval Evaluation

[English](../../../../../specs/004-hybrid-retrieval/contracts/retrieval-evaluation.md) · [文書一覧](../../../index.md)

## Command

```bash
uv run python scripts/evaluate_retrieval.py
```

任意引数:

```text
--cases <tracked suite JSON>
--output <Git管理外run JSON>
```

## Preflight

- Suiteのcorpus IDと版をactive manifestへ照合する
- 全expected document IDをactive snapshotへ照合する
- 不一致時はquery embedding前に終了する

## Exit status

| Status | Meaning |
| --- | --- |
| `0` | 全case実行済みで、HybridのRecall@5・MRRがbaseline以上、identifier caseが基準達成 |
| `1` | Runは保存できたが品質条件を満たさない |
| `2` | Suite、corpus、snapshot等のpreflight不一致で実行しない |

## Standard output

本文やpathを含めず、次のsummaryだけをJSONで出力する。

- output相対path
- snapshot ID
- case count
- semantic Recall@1/3/5/10とMRR
- hybrid Recall@1/3/5/10とMRR
- exact identifier pass count
- quality failure count

Run JSONは質問とdocument ID順位を含むためGit管理外とする。
