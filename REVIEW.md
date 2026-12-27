# Code Review Policy

## 目的

Agentic Knowledge Assistantの独立reviewで、requirement、RAG、tool、document boundary、REST API、SQLite、公開dataの条件を照合するための基準を定める。Review中は原則としてfileを変更しない。

## Reviewの入力

1. Requirementとacceptance criteria。
2. Baseとhead、または対象Git diff。
3. 関連するspec、architecture、data-boundary、data manifest。
4. 実行済みのtest／evaluationと未確認領域。

## Review dimensions

1. **Requirement correctness**：期待する挙動、fallback、failure behavior、完了条件を満たすか。
2. **Data and trust boundary**：原本文書、path、document ID、snapshot、chunk、model送信、HTTP応答、SQLiteの境界を守るか。
3. **Retrieval and grounding**：query、filter、ranking、locator、citation、document version、answer supportが対応するか。
4. **Tool safety**：read-only、入力schema、path traversal、任意SQL、resource limit、timeout、error handlingを制御するか。
5. **LLM boundary**：prompt／context、structured output、retry、termination、hallucination、prompt injectionをapplication側で扱うか。
6. **API and type safety**：REST version、Pydantic、TypeScript、error response、resource ownershipが一致するか。
7. **SQL and persistence**：[SQLコーディング規約](docs/development/sql-style.md)に従い、parameter binding、transaction、schema version、snapshot isolation、retentionを守るか。
8. **Security and privacy**：API key、利用者文書、質問、回答、source、画像、local path、log、生成物の公開・外部送信境界を守るか。
9. **Evaluation validity**：corpus version、question、expected evidence、判定方法、model条件を固定し、少数caseを一般性能として主張しないか。
10. **Test adequacy**：expected、boundary、failure、malformed document、archive、retrieval、tool、database、APIの回帰条件を検証するか。
11. **Documentation consistency**：README、spec、architecture、data boundary、quality gate、evaluation、実装が一致するか。
12. **Maintainability and scope**：実装者の`KEEP`／`MERGE`／`SPLIT`判定をrepository evidenceから再確認する。抽象化にproduction callerと明確なownerがあるか、表す保証を実行経路が消費しているか、facadeに既知consumerがあるか、遅延import等で循環を隠していないかを確認し、不要なagent、tool、abstraction、dependency、pass-through module、無関係なrefactorを指摘する。

## Publication readiness

公開、release、外部data・model・画像・文書・生成物の追加時だけ適用する。

- Code、demo corpus、利用者文書、index、SQLite、evaluation run、notebook、画像、PDF、dependency、Agent設定をassetごとにinventoryする。
- Author／provider、source URL、取得日、version、取得方法、license、利用規約、attribution、raw／derived dataの再配布条件を確認する。
- READMEから取得command、manifest、保存先、Git境界、提供元が利用条件を定めるページへたどれるか確認する。
- 選択対象の`config/demo-corpus*.json`と取得receiptのURL、size、SHA-256が一致し、downloaded document本体をGitへ含めないか確認する。
- 競技・研修等の限定配布物、利用者文書、model outputを公開可能と推定しない。
- Current treeだけでなくGit history、tag、release、Git LFSにcredential、個人path、公開不可assetがないか確認する。
- 条件不明のassetは`Blocked／unknown`とし、公開範囲へ含めない。

## Finding format

各findingはID、severity、file／line、category、problem、failure scenario、evidence、recommended direction、confidenceを含める。Severityは`BLOCKER`、`MAJOR`、`MINOR`を使う。

Summaryにはoverall assessment、確認したrequirementとtest、未確認領域、残る不確実性を記載する。Styleの好みではなく、誤回答、data漏えい、権限逸脱、再現性、公開可否へ影響する問題を優先する。

## Review artifact

Claude Codeは、findingがない場合も含め、完了したreviewを`.ai/reviews/current.md`へ保存する。独立性を保つため、repository、requirement、Git diff、test／evaluation結果による分析が完了するまで、既存のreview artifactを読まない。

既存の`current.md`がある場合は、内容を判断材料にせず`.ai/reviews/archive/<YYYY-MM-DD-HHMM>.md`へ移してから新しい結果を書く。Artifactにはreview日時、base／headまたは対象diff、確認したrequirement・文書・test／evaluation、summary、finding、未確認領域、残る不確実性を記録する。各findingには`Codex validation: UNREVIEWED`を付ける。

`.ai/reviews/`はlocal-onlyの一時成果物であり、Git管理しない。Credential、利用者文書、個人の絶対path、private data、不要なcode全文を転記しない。Codexは各findingを検証し、`VALID`、`PARTIALLY_VALID`、`INVALID`、根拠、対応、verification、resolution commitをartifactへ追記する。恒久的な設計判断だけをarchitecture、ADR、仕様、testへ反映し、レビューの原文だけに判断を残さない。

## Verification

```sh
uv run python -m unittest discover -s tests -v
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```

Codexは各findingを`VALID`、`PARTIALLY_VALID`、`INVALID`に分類し、成立する問題だけを最小変更で修正する。

## 可読性と文章の意味の確認

[可読性と日本語の推敲](AGENTS.md#可読性と日本語の推敲)を、既存の対象範囲と severity に従って確認する。命名・コメント・テスト名の不一致は、呼び出し経路と仕様を根拠に、誤読や変更時の失敗を説明する。未確認事項を finding へ昇格させず、整形や好みだけの提案は分ける。

文章の修正では、主張、条件、否定、数量、確実性、許可・義務・保証と時制を原文に照合する。正確性・安全性・数値的妥当性などの既存レビューを、可読性の確認だけで代替しない。

## 設計説明と根拠の対応

[仕様の理解と階層化した説明](AGENTS.md#仕様の理解と階層化した説明)に従い、変更の要点から判断理由と根拠へたどれるか確認する。
特に、原本文書と document ID、引用根拠、snapshot、read-only tool、外部送信、失敗時応答と評価条件が、対象の仕様・コード・テストと一致するかを確認する。
計画と実装の差、根拠のない説明、未検証事項の完了扱いを区別する。
説明は案内として使い、独立レビューでは元の根拠を照合する。文書の長さ、図や HTML の有無、人間の理解確認への未回答だけを不具合の根拠にしない。

## データ処理の確認

[実践手順](docs/development/data-engineering-practice.md) の再実行・失敗・復旧の説明を、実際の保存処理、読取り側、合成入力の検証と照合する。旧版保持、復旧、無停止提供を別々に判断し、未実施の実運用や本人の理解を確認済みと扱わない。
