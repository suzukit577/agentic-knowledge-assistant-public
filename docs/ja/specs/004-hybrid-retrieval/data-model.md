# Data Model: 検索品質の測定とHybrid Retrieval

[English](../../../../specs/004-hybrid-retrieval/data-model.md) · [文書一覧](../../index.md)

## Retrieval Evaluation Suite

一つの公開corpus版に固定した検索質問集合

| Field | Rule |
| --- | --- |
| `schema_version` | 現行schemaの固定整数 |
| `corpus_id` | 登録済みcorpus IDと一致 |
| `corpus_version` | active manifestの版と一致 |
| `cases` | 24件以上、`case_id`重複なし、4 query categoryを含む |

## Retrieval Case

| Field | Rule |
| --- | --- |
| `case_id` | `retrieval_`で始まるstable ID |
| `category` | `exact_identifier`、`paraphrase`、`titleless`、`multi_document`のいずれか |
| `split` | 重み調整用`calibration`または品質報告用`evaluation` |
| `query` | 1〜500文字 |
| `expected_document_ids` | 1〜10件、重複なし、active snapshotに存在 |
| `expected_chunks` | 期待資料ごとに、上位chunkで確認する必要語を1〜5件定義 |

## Ranked Candidate

| Field | Rule |
| --- | --- |
| `document_id` | active snapshotが発行したopaque ID |
| `title` | 公開可能なtitle |
| `locator` | page、sheet、slide、row等の公開可能な位置。省略可 |
| `semantic_rank` | semantic候補にある場合だけ1始まり |
| `lexical_rank` | lexical候補にある場合だけ1始まり |
| `fused_score` | RRFで得た有限の正数 |
| `chunk_key` | 同一実行内の重複排除に使うstable digest。HTTPへ公開しない |

同じ`document_id`、locator、本文digestを持つ候補は一つへ統合する。同じ本文でも文書IDが異なれば別候補である。

## Retrieval Case Result

| Field | Rule |
| --- | --- |
| `case_id` | suiteのcaseと1対1 |
| `semantic_document_ids` | semantic-onlyの上位10候補 |
| `hybrid_document_ids` | hybridの上位10候補 |
| `semantic_recall_at` | 1、3、5、10の各expected-document recall |
| `hybrid_recall_at` | 1、3、5、10の各expected-document recall |
| `semantic_reciprocal_rank` | 最初の期待資料の逆順位。未取得は0 |
| `hybrid_reciprocal_rank` | 最初の期待資料の逆順位。未取得は0 |
| `complete_coverage` | 期待資料がすべて上位kへ入ったかを方式別に記録 |
| `chunk_coverage_at_10` | 期待資料ごとの必要語を含むchunkが上位10件へ入った割合 |

## Retrieval Run

| Field | Rule |
| --- | --- |
| `run_id` | 実行ごとのopaque ID |
| `git_revision` | dirty状態を区別 |
| `corpus_id` / `corpus_version` | suiteとactive manifestに一致 |
| `snapshot_id` / `index_fingerprint` | 検索したローカル状態に一致 |
| `embedding_model` | semantic baselineの再現条件 |
| `retrieval_version` | tokenization、candidate pool、fusion設定の版 |
| `started_at` / `finished_at` | UTC時刻 |
| `results` | suite全caseと1対1 |

## State and validation

1. Suiteとmanifestを照合する
2. Suite内のexpected document IDをsnapshotへ照合する
3. 各queryを一度だけ埋め込み、semanticとhybridの順位を作る
4. `evaluation` splitだけから品質値を集計し、`calibration`件数を別に記録する
5. Run全体を一時fileへ書き、完成後に置換する
6. Hybridがbaselineを退行した場合もrunを保存し、非0終了にする

評価定義と結果はproduction Router、Agent、Verifierからimportしない。
