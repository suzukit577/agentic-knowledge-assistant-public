# Research: ストリーミングとbounded ReAct

[English](../../../../specs/002-streaming-agent-experience/research.md) · [文書一覧](../../index.md)

## Decision 1: ReActは一行動ずつ観測する制約付きloopにする

**Decision**: Plannerが絞ったread-only toolだけを使い、`action → observation → 次のdecision`を最大8回、
再計画を最大2回まで反復する。内部reasoning textは公開・保存しない。

**Rationale**: [ReAct論文](https://arxiv.org/abs/2210.03629)はreasoningと外部actionの観測を交互に扱い、
計画更新と外部根拠の取得を組み合わせる。本アプリでは既に専門Agentが一回一tool callを守っているため、
この境界を明示的なrun stateとbudgetへ引き上げると、既存toolを維持しながら再調査を導入できる。

**Alternatives considered**:

- 全toolを無制限に一つのAgentへ渡す: loop、費用、誤tool選択を制御できないため却下。
- 複数Agent同士に会話させる: UI上は派手だが、根拠と停止条件が複雑になるため却下。
- 現在の固定Routerだけを維持する: 一度の選択後に根拠不足から回復できないため却下。

## Decision 2: POST responseをNDJSONでstreamする

**Decision**: 既存turn作成endpointへ`application/x-ndjson`応答を追加し、FrontendはFetchのresponse bodyを
逐次読む。1 lineを1 eventとし、event typeごとにruntime validationする。

**Rationale**: FastAPIは[StreamingResponse](https://fastapi.tiangolo.com/advanced/custom-response/)を提供し、
BrowserのFetch response bodyは[ReadableStreamとして逐次処理できる](https://developer.mozilla.org/en-US/docs/Web/API/Streams_API)。
質問はPOST bodyを必要とするため、GET中心のEventSourceより標準Fetchが既存clientへ接続しやすい。

**Alternatives considered**:

- EventSource/SSE: 自動再接続は魅力だが、POST payloadと既存REST endpointを別channelへ分ける必要がある。
- WebSocket: 双方向性とconnection管理が現行の一問一応答には過剰。
- Polling: 実装は単純だが、進行の即時性と中止を扱いにくい。
- ProviderのeventをBrowserへ直接中継: vendor contractと内部情報へUIが結合するため却下。

## Decision 3: 未検証tokenではなく、進行eventと検証済み本文をstreamする

**Decision**: 調査中はstage/action/observation/sourceをstreamし、候補回答は非公開のままVerifierへ渡す。
合格または同じ根拠で修正された最終本文だけを意味単位で`answer.delta`として送る。

**Rationale**: OpenAI API自体は[server-sent eventによるstreaming](https://platform.openai.com/docs/quickstart/make-your-first-api-request)を
提供するが、provider tokenをそのまま公開すると、Verifierが後からrejectする本文を利用者が先に読む。
本アプリは速度より根拠を優先するため、最初の体感速度はagent進行eventで改善する。

**Alternatives considered**:

- 候補tokenを「下書き」として表示: 誤情報が短時間でも画面へ出て、後の修正が分かりにくいため却下。
- 最終JSONだけ返す: 安全だが長い処理が停止して見えるため却下。
- 検証なしでmodel streamを採用: Constitutionの根拠要件を満たさないため却下。

## Decision 4: Client中止は協調的cancellationにする

**Decision**: BrowserではAbortControllerを使い、serverはdisconnectをrun tokenへ伝える。provider callやparserを
強制終了せず、各action前後と保存前の安全な境界で中止する。

**Rationale**: MDNの[Fetch APIガイド](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch)は
AbortControllerによるrequest/response bodyの中止を説明している。一方、現在のtoolとmodel callは同期処理が
多く、threadを強制終了するとlockや一時状態を壊し得る。

**Alternatives considered**:

- Browser表示だけ止めてserverは保存まで続行: 利用者の中止期待と履歴が一致しないため却下。
- Threadを強制停止: Python resource cleanupを保証できないため却下。
- 初期版からrunの再接続・再開を実装: local single-user scopeには過剰。

## Decision 5: 応答品質は検索量ではなくsufficiencyと取得済みevidenceで上げる

**Decision**: 各observation後に関連性、必要項目、矛盾、追加調査の余地を判定し、最終候補と同じrequestで
取得したevidenceをVerifierへ渡す。文体は質問種別に応じて結論先行、比較、手順、確認質問を切り替える。

**Rationale**: 単に取得件数やloop回数を増やすと、無関係なcontextと費用が増える。何が不足しているかを
明示して次のactionを選び、候補回答を取得済みevidenceだけで検査する方が、再調査と回答検証を同じ品質基準へ
揃えられる。claimと根拠IDの対応を機械的に作っても支持関係は保証できないため、現実装では採用しない。

**Alternatives considered**:

- 常に取得件数を増やす: 単純質問まで遅くなり、関連性が下がるため却下。
- 文体promptだけ変更する: 読みやすさは変わるが、検索不足と誤答は改善しない。
- Verifier reject後に無制限再検索: loop停止条件が不明瞭になるため却下。

## Decision 6: Agentらしさは正確な活動表示で伝える

**Decision**: 右カラムをlive activity panelとし、計画、具体的なaction、固定reason codeから作る理由、
observation、再調査、検証、sourceを表示する。中央のanswerは通常の業務チャットとして簡潔に保つ。

**Rationale**: 内部route名やtool名を大量表示すると開発者向けconsoleになり、利用者価値が伝わらない。
実際に起きた状態だけを業務語へallowlist変換すれば、Agenticな判断と安全境界を同時に説明できる。

**Alternatives considered**:

- 生trace console: path、引数、本文、例外の漏えいと可読性の問題がある。
- 「考え中」だけのanimation: Agentが何を判断したか伝わらず、架空の演出になりやすい。
- 回答本文へ全手順を混ぜる: 結論が読みにくくなるため却下。

## Decision 7: 会話promptで調査要否と最初の受け答えを決める

**Decision**: 会話モデルがstrict schemaで`respond`または`research`を選ぶ。`respond`はアプリの機能、
使い方、制約だけをpromptから自然に答える。`research`は資料上の事実を含まない短い
`assistant.preface`を返し、その後にReActを開始する。最終回答は従来どおりVerifier通過後の
`answer.delta`だけをstreamする。

**Rationale**: 固定質問一覧と数種類の固定文は表記揺れに弱く、会話のたびに同じ印象になる。
判断と短文生成を一つのmodel callへまとめれば、資料内容を先取りせずに質問へ合った受け答えを返せる。
判定失敗時は固定回答へ戻さず、従来のRAGへ進む。

**Alternatives considered**:

- 未検証の回答案を先に表示: 後から訂正される可能性があり、根拠確認の意味を失うため却下。
- 完全一致の質問一覧と固定回答: 表記揺れと自然さの問題があるため廃止。
- 右側の進行表示だけを使う: Agenticな処理は伝わるが、中央の会話が無応答に見えるため却下。

## Decision 8: 短い受け答えはFrontendで段階表示する

**Decision**: Serverは長さと用途を検証した短文を一つの`assistant.preface` eventで送り、Frontendが2文字ずつ
短い間隔で表示する。OSの`prefers-reduced-motion`が有効なら全文を即時表示する。

**Rationale**: 複数のnetwork eventへ分割して意図的な待ち時間を作るより、通信contractを単純に保った
まま会話上の読みやすさだけを改善できる。

**Alternatives considered**:

- 1文字ごとにserver eventを送る: event上限と通信量を消費し、短い固定文のためにprotocolを複雑にする。
- CSSだけで文字幅を伸ばす: 日本語の折返しや可変幅fontで表示位置が不安定になる。
- 常に全文を即時表示する: 利用者が希望する会話上のストリーミング感を満たさない。
