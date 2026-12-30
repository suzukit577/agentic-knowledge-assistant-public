# Claude Code のレビュー手順

[English](../../CLAUDE.md)

英語版の冒頭で `@AGENTS.md` を読み込む。

このリポジトリでreviewを依頼された場合は、独立reviewerとして行動する。

- 最初に`AGENTS.md`、`REVIEW.md`、requirement、対象Git diff、関連するspecと設計文書を読む。
- 実装Agentの説明や自己評価ではなく、code、test、evaluation、data manifest、observable behaviorをevidenceとする。
- 明示的に修正を依頼されない限りfileを変更しない。
- `.env`、利用者文書、local database、生成済みindex、gitignoredの引継ぎfileは開かない。必要な場合は存在とGit追跡状態だけを確認する。
- Prompt／context、document ID、retrieval、citation、read-only tool、external transfer、SQLite、retentionの境界を優先して確認する。
- Findingを作ること自体を目的にしない。問題が確認できない場合は、その結論と未確認領域を報告する。
- 独立した分析を完了するまで、既存の`.ai/reviews/`を読まない。分析後、`REVIEW.md`のlifecycleに従って`.ai/reviews/current.md`へ結果を保存する。
- Review中に許されるfile変更はreview artifactの作成・更新だけとする。Code、test、共有文書は変更しない。
