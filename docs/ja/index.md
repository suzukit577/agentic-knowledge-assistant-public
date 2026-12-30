# ドキュメント案内

[English](../README.md) · [日本語版README](README.md) · [技術概要（英語）](../architecture/guide.md) · [API概要（英語）](../architecture/api.md) · [データと保存先の概要（英語）](../getting-started/data.md)

## 読者別の入口

| 目的 | 最初に読む文書 |
| --- | --- |
| 資料の検索から回答の検証まで、各段階で何を調べるかを確認する | [主題と検証の流れ](project/story.md) |
| ローカルで試す | [初回実行・運用](getting-started/quickstart.md) |
| デモ資料の出典と利用条件を確認する | [公開デモ資料](getting-started/demo-corpus.md)・[設定ファイル](config/README.md) |
| システム構成を理解する | [アーキテクチャ](architecture/overview.md) |
| APIクライアントを実装する | [REST API v1](architecture/rest-api.md) |
| 保存・外部送信の境界を確認する | [データ境界](architecture/data-boundary.md) |
| 変更を加える | [開発規約](development/contributing.md) |
| SQLiteを変更する | [SQLコーディング規約](development/sql-style.md) |
| 検証結果を確認する | [品質ゲート](development/quality-gates.md) |
| 回答品質を確認する | [評価の手順](evals/public-corpus/README.md)・[公開コーパス評価](project/evaluation.md) |
| 開発の変遷を確認する | [開発履歴](history/project-history.md)・[移行前の検証](history/pre-public-migration-baseline.md) |
| 次の開発候補を確認する | [ロードマップ](project/roadmap.md) |
| 同梱した第三者成果物の条件を確認する | [Third-party notices](../../THIRD_PARTY_NOTICES.md) |

## 文書の責務

| ディレクトリ | 内容 | 書かない内容 |
| --- | --- | --- |
| `getting-started/` | 実行・運用・データ取得 | 内部クラスの逐次説明 |
| `architecture/` | 現在の設計、API契約、データの流れ | 将来案、実行手順の重複 |
| `development/` | 変更規約、品質ゲート、セキュリティ | 宣伝文や根拠のない保証表現 |
| `project/` | 評価結果、制約、今後の計画 | 未検証事項を実績として記載 |
| `history/` | 現行仕様ではない移行記録 | 現行手順 |

READMEから各ディレクトリの詳細な文書へ案内する。同じ手順や数値を複数箇所へ長く
複製せず、手順や数値を記載した文書へリンクする。構成変更時の更新規則は
[開発規約](development/contributing.md#文書更新のルール)を参照する。

## 仕様文書

実装済み機能の受入条件と設計判断は[`specs/`](specs/)に残す。公開版の
公開資料への移行は[`specs/001-public-agentic-rag/`](specs/001-public-agentic-rag/)、
ストリーミングとReActは
[`specs/002-streaming-agent-experience/`](specs/002-streaming-agent-experience/)、資料名に依存しない検索と
公開コーパス切替は[`specs/003-corpus-discovery/`](specs/003-corpus-discovery/)、検索品質評価と
Hybrid Retrievalは[`specs/004-hybrid-retrieval/`](specs/004-hybrid-retrieval/)にそれぞれ記録する。
実行方法は`getting-started/`を参照する。

## データ処理の実践

[保存・再実行・復旧の手順](development/data-engineering-practice.md)から、対象の契約と合成入力による検証へ進む。

## 作業とレビューの手順

[作業指針](AGENTS.md)・[レビューの確認項目](REVIEW.md)・[Claude Code のレビュー手順](CLAUDE.md)
