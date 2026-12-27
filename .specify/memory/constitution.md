# Agentic Knowledge Assistant Constitution

## Core Principles

### I. 根拠のある業務回答

- 回答は、許可された資料または決定的なtool結果で裏付けられなければならない。
- 最終回答には、利用者へ公開してよいsourceを対応付ける。根拠が不足する場合は
  推測せず、確認質問または`わかりません`へfallbackする。
- 過去の会話、モデルの内部知識、検索順位だけを事実の根拠として扱わない。
- Router、Agent、Verifierを変更する場合は、正答だけでなく誤答、fallback、
  source整合性への影響を評価する。

Rationale: 業務支援では、流暢さよりも再確認できる根拠と安全な不回答を優先する。

### II. ローカルデータの安全境界

- 原本を扱うtoolはread-onlyとし、shell実行、任意コード実行、任意URL取得、
  原本書き換えをAgentへ提供しない。
- LLMへ実path、credential、秘密情報の導出規則を渡さない。ファイル選択には
  アプリが発行したopaque IDを使い、providerへ送る本文・画像・会話履歴を必要最小限にする。
- HTTP DTO、trace、SQLite履歴へraw evidence、内部error、絶対pathを保存・公開しない。
- 現在の公開範囲は`127.0.0.1`の単一利用者に限定する。認証、文書ACL、
  マルチテナントがない状態でLANまたはインターネットへ公開してはならない。

Rationale: ローカル実行でも、LLM送信・履歴保存・画面表示の各境界で業務情報が
外部化され得るため、境界をコードと仕様の両方で固定する。

### III. 仕様を先に合意する

- 新機能と外部契約の変更は、実装前に`specs/`へ目的、非目標、user journey、
  test可能なrequirement、edge case、success criteriaを記録する。
- 技術選択は`plan.md`へ、実装順序と検証は`tasks.md`へ分ける。仕様段階では
  frameworkやclass名を要件へ混ぜない。
- 不確実な設計判断は推測で実装せず、assumptionまたは未解決事項として明示し、
  影響が大きい場合は人間の承認を得る。
- 既存挙動の修正では、再現条件と期待結果を仕様またはtestへ先に固定する。

Rationale: 生成速度ではなく、なぜ作るかと完了条件を安定した開発入力にする。

### IV. 小さく境界の明確な実装

- 要求を満たす最小の変更を選び、単一用途の抽象化、未要求の設定、将来予測だけの
  拡張点を追加しない。
- 手書きmoduleは約200行を目安に、public facade、domain logic、framework adapter、
  schema、永続化、serializationを変更理由で分離する。300行に近づくmoduleは
  責務分割を検討する。
- Agentの自由度には、tool allowlist、schema、検索回数、取得件数、timeout、
  fallbackを含む明示的な上限を設ける。
- 実装コメントは処理の言い換えではなく、安全境界、transaction、retry、
  外部送信、opaque IDなどの判断理由を説明する。
- 手書きcodeのdocstringとinline commentは日本語で記述する。公式API名、識別子、
  確立された技術用語は英語表記を維持してよいが、説明と判断理由は日本語で書く。

Rationale: 個人開発でも、評価可能性と読みやすさを保ち、複雑さを成果と取り違えない。

### V. 再現可能な検証

- 完了条件は観測可能でなければならない。変更に応じてunit test、contract test、
  representative evaluation、Frontend typecheck/build、manual smokeを選ぶ。
- 回答品質の変更は、dataset、git revision、model、prompt/index version、主要な設定、
  scoreとfailure分類を記録する。過去versionの結果を現行versionの結果として扱わない。
- commit前に`uv run pre-commit run --all-files`を実行し、自動整形後の差分を確認する。
- dependency変更時はPythonとNode.jsのlockfileを更新し、test、build、既知脆弱性監査を
  再実行する。監査対象外の依存は0件という表現から除外する。

Rationale: Agentic RAGはmodel・prompt・index・dataの組合せで挙動が変わるため、
単発の成功例ではなく再現条件を品質の一部にする。

### VI. 読者別のドキュメント設計

- `README.md`はポートフォリオのlanding pageとし、課題、提供価値、主要機能、
  architecture概要、最短の起動手順、技術stack、評価要約、制約、詳細文書への導線だけを
  掲載する。実装履歴や詳細な運用手順を蓄積してはならない。
- 英語の文書一覧を`docs/README.md`、日本語の文書一覧を`docs/ja/index.md`に置く。
  読者が「試す」「理解する」「開発する」「履歴を確認する」の各目的に合う文書を探せるようにする。
- 詳細文書は、利用・運用手順を`docs/getting-started/`、安定した設計判断を
  `docs/architecture/`、開発規約と品質管理を`docs/development/`、プロジェクトの方針と計画を
  `docs/project/`、過去の競技評価と完了記録を`docs/history/`へ配置する。
  検証可能な機能要件と実装計画を`specs/`に置き、対応する日本語版を`docs/ja/specs/`に置く。
- 各言語で同じ事実の詳細を記す文書を1つに絞り、他の文書からは相対リンクで参照する。
  現在の仕様と過去の結果を混在させず、評価結果には対象version、日付、条件を付ける。
- 新しい文書を追加する前に、対象読者、目的、その文書で管理する情報、更新の契機を定義する。
  既存の文書へ追記できる場合は、類似文書を増やしてはならない。
- 公開対象の文書、画像、slide、PDF、Git履歴、remote branchには、raw data、credential、
  絶対path、秘密情報の導出規則、公開不要な組織名・資料名を含めてはならない。
  公開前にcurrent treeだけでなく履歴とmediaも確認する。

Rationale: ポートフォリオでは、実装量よりも価値、設計判断、再現性へ短時間で到達できる
ことが重要である。読者と情報ごとの記載先を明確にし、運用情報や履歴によって現在像が埋もれることを防ぐ。

## Product Scope and Constraints

### Current target

本プロジェクトは、個人ポートフォリオとしてローカルで動作する単一利用者の
Agentic Knowledge Assistantを対象とする。主要な価値は次の4点である。

1. 社内資料を自然文で検索・比較・集計できる。
2. 質問と資料形式に応じて、制約付きAgentが適切なread-only toolを選択する。
3. 回答、source、Verifier結果、必要最小限の調査概要を利用者が確認できる。
4. 会話履歴と資料catalogにより、通常の業務チャットとして継続利用できる。

### Deferred until shared deployment

次の項目は重要だが、現行MVPの完了条件には含めない。

- 認証、ユーザー管理、組織・部署・文書単位のACL
- マルチテナント、複数worker間のsession・lock共有
- 共有環境向けの監査log、保存時暗号化、backup policy
- インターネット公開、SLA、高可用性、水平scale

これらが必要になった場合は、既存のlocal-only前提を上書きせず、新しいfeature specで
threat model、data migration、運用責任を定義する。

### Technology baseline

- Python 3.13、FastAPI、LangChain、OpenAI APIをRAG・Agent・HTTP境界に使用する。
- React、TypeScript、ViteをFrontendに使用する。
- SQLite会話履歴とNumPy vector indexはlocal stateであり、Gitへcommitしない。
- CLIとWebは同じRouter、Agent、Tool、Verifierを再利用する。
- `rag_app`のpublic import pathは、独立したrename仕様が承認されるまで維持する。

## Development Workflow and Quality Gates

1. `spec.md`でuser value、scope、requirement、acceptance、success criteriaを確定する。
2. 不明点がある場合はclarificationを完了し、要件へ反映する。
3. `plan.md`で既存構造へのmapping、contract、data、security、migrationを設計する。
4. `tasks.md`をtest可能なincrementへ分け、原則として1つずつ実装する。
5. VIの配置規則に従って変更内容の記載先を選び、必要な文書だけを更新する。READMEや複数文書へ
   同じ詳細を複製しない。
6. code、test、README、architecture、prompt、evaluation noteを同じ変更で整合させる。
7. 文書変更では、`docs/README.md`の導線、相対link、現行仕様と履歴の区別、公開可能性を
   reviewする。
8. relevant test、typecheck、build、pre-commitを実行し、結果を記録する。
9. external APIを使うmanual testは、送信data、費用、前提を明示してから実施する。

各specは、少なくとも次を満たすまで実装開始可能としない。

- 未解決の`NEEDS CLARIFICATION`がない。
- functional requirementが一意にtestできる。
- non-goalとfailure/fallbackが定義されている。
- local dataとprovider送信の境界が定義されている。
- current behaviorからのmigrationとrollbackが必要か判断されている。

## Governance

このConstitutionはSpec Kitで管理するfeature specとimplementation planに優先する。
`AGENTS.md`は日々の実装手順を補足し、両者が矛盾する場合は、ユーザーの最新指示、
このConstitution、`AGENTS.md`、個別specの順に解決する。

原則、scope、安全境界、quality gateの変更にはユーザー承認が必要である。変更時は
影響するspec、README、runbook、architecture documentを同じcommitで更新する。
versionはSemantic Versioningを使い、原則の削除・非互換変更はMAJOR、原則またはsectionの
追加・実質拡張はMINOR、意味を変えない明確化はPATCHとする。

各feature reviewではConstitution Checkを行い、例外が必要な場合は`plan.md`の
Complexity Trackingへ理由と却下した単純案を記録する。

**Version**: 1.2.1 | **Ratified**: 2026-10-03 | **Last Amended**: 2026-12-27
