# Implementation Plan: 調査過程が見えるストリーミング回答

[English](../../../../specs/002-streaming-agent-experience/plan.md) · [文書一覧](../../index.md)

**Branch**: `002-streaming-agent-experience` | **Date**: 2026-10-04 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-streaming-agent-experience/spec.md`

## Summary

既存の同期的な回答処理を、質問受付後から安全な進行イベントを返すstreamへ拡張する。専門Agent内に
既にあるtool反復を、行動・観測・十分性判定・再計画が明示された上限付きReAct loopへ整理する。
画面にはモデルの思考過程ではなく、serverがallowlist変換した進行、確認中の資料、検証済み回答だけを
送る。候補回答は非公開のままVerifierへ渡し、合格または修正済みの本文だけを段階表示して履歴へ保存する。

## Technical Context

**Language/Version**: Python 3.13、TypeScript 6.0、React 19

**Primary Dependencies**: FastAPI 0.141、Starlette 1.6、LangChain Core/OpenAI、Pydantic、標準Fetch/Streams API

**Storage**: SQLite会話履歴、NumPy vector index。進行イベントとReActの内部状態はmemoryのみ

**Testing**: `unittest`、FastAPI TestClient、TypeScript typecheck、Vite production build、browser smoke、公開corpus evaluation

**Target Platform**: macOS上のlocalhost、単一process・単一利用者

**Project Type**: Python Web API + React single-page application

**Performance Goals**: 90%の質問で1秒以内に最初のevent、長い処理で5秒を超えて無表示にしない、画面更新を1秒以内に反映

**Constraints**: read-only tool、外部Web検索なし、1問ずつ実行、未検証回答を公開しない、raw trace/chain-of-thought/pathを送らない

**Scale/Scope**: 1 active run、最大8 action、最大2 replan、最大3 subquery、進行event最大64件、回答delta最大16件、最終source最大20件

## Constitution Check

*GATE: Phase 0開始前とPhase 1完了後に確認。すべて合格。*

| 原則 | 判定 | 設計上の対応 |
| --- | --- | --- |
| 根拠のある業務回答 | PASS | 候補回答を非公開にし、Verifier通過後だけ本文をstreamする |
| ローカルデータの安全境界 | PASS | 既存traceを公開用eventへallowlist投影し、raw observationとpathを送らない |
| 仕様を先に合意する | PASS | 本spec、research、data model、contract、validation guideを実装前に作成する |
| 小さく境界の明確な実装 | PASS | transport、run state、ReAct制御、公開event、UI stateを変更理由で分離する |
| 再現可能な検証 | PASS | stream contract test、ReAct trajectory test、公開評価、browser smokeを完了条件にする |
| 読者別の文書設計 | PASS | 詳細は本specに記載し、実装後にarchitectureとquality gateだけを更新する |

ReActの原論文はreasoningとactionを交互に扱うが、本実装ではreasoning text自体を公開・保存しない。
外部へ出すのは実行済みactionと安全化したobservationの結果だけであり、Constitutionの情報境界と
矛盾しない。

## Technical Design

### 1. Stream contract

既存のturn作成URLを維持し、通常のJSON応答に加えて`application/x-ndjson`をcontent negotiationで
提供する。FrontendはPOSTのFetch response bodyを逐次読み取る。1行を1eventとし、途中のTCP chunk
境界には依存しない。新しい通信dependencyは追加しない。

Upfront validation、未起動、未知会話、busyは従来どおりHTTP errorで返す。response開始後の失敗は
status codeを変更できないため、終端の`run.failed` eventで安全なcodeと再試行可否を伝える。
既存JSON clientとREST contractは残し、stream非対応時の回帰経路とする。
調査前の固定文を会話モデルによる任意eventへ変更するためprotocol versionを3へ上げ、旧clientが
順序変更を誤って解釈しないよう明示的に不一致として扱う。

### 2. Public event boundary

内部trace recordをそのままqueueへ入れない。公開event modelとprojectionを先に定義し、request ID、
単調増加sequence、event type、stage、固定またはallowlist済みlabel、安全なsourceだけを送る。
選択理由は固定reason codeから短文へ変換する。モデル生成の自由文reason、tool arguments、検索本文、
文書chunk、例外本文はevent modelにfieldを持たせない。

既存`TraceCollector`は最終DTO作成のために残し、同じrequest contextへ公開event sinkを組み合わせる。
履歴再表示では従来どおりeventを復元せず、確定回答とsourceだけを表示する。

### 3. Bounded ReAct loop

Plannerは質問とworkspace capabilityから、許可するtool集合、初期subquery、回答形式を決める。
ReAct controllerは各stepで一つのactionだけを実行し、structured observationを得てから次のdecisionを
選ぶ。decisionは`act`、`replan`、`answer`、`clarify`、`stop`のいずれかに制限する。

同一tool・同一argumentの繰り返しをfingerprintで拒否する。既定budgetは合計8 action、2 replan、
3 subquery、20 sourceとし、既存specialistごとの10 step例外は全体budget内へ統合する。画像解析等の
高価なactionはaction budgetだけでなく個別回数も制限する。

観測後は、質問への関連性、必要項目の充足、sourceの独立性、矛盾、次に不足している情報をstructured
gradeへ変換する。十分なら候補回答へ進み、不十分かつ改善可能なら検索語またはtoolを変える。改善不能、
budget超過、同一action反復では確認質問またはfallbackにする。

### 4. Verified answer streaming

Candidateは回答本文、理由、同じrequestで取得したevidenceを持つ。Verifierは候補回答全体の根拠、数値、
否定回答を確認し、同じevidenceだけを使った1回の修正を許す。再検索はVerifier内で行わず、候補生成前の
sufficiency gradeで完了させる。機械的に作ったclaimと根拠IDの対応は、支持関係を保証しないため使わない。

Verifierが確定した文字列を短い意味単位へ分けて`answer.delta`として送る。このため利用者は回答の
段階表示を得られる一方、棄却される候補文は見ない。最後の`turn.completed`だけがSQLite保存済みの
turn resourceを含み、delta連結結果と同じ本文になる。

質問受付後には、会話モデルが「そのまま会話として答える」か「資料を調査する」かをstructured
outputで判定する。挨拶、謝意、機能、使い方はapplicationの事実だけを与えたpromptから自然に答え、
固定質問一覧と固定回答は持たない。資料調査では同じ判定結果に含まれる短い`assistant.preface`だけを
最初のactionより前に送り、資料上の事実や候補回答は含めない。判定に失敗した場合は案内を推測せず、
既存のRAG処理へ進む。`assistant.preface`はSQLiteへ保存せず、Frontendで段階表示する。

### 5. Cancellation and failure

Frontendは1 runにつき一つのAbortControllerを持つ。通信切断または利用者中止をserverが検知したら
cancellation tokenを設定し、Planner前、各action前後、Verifier前、DB保存前に確認する。同期provider
callやfile parserの実行中に強制停止はせず、次の安全な境界で中止する。不完全なturnは保存しない。

Application lockはstream generator全体で保持し、終了、例外、中止のすべてで`finally`から解放する。
queueには上限を設け、進行eventがconsumerより速い場合は重複する中間更新をまとめる。terminal eventは
捨てない。

### 6. Human-readable answer and UI

中央カラムは通常の会話を主役に保つ。送信直後にuser bubbleと段階表示する短い受け答えを置き、確定した
answer deltaを24文字以下へ分けて別の回答bubbleへ順次追記する。同じHTTP chunkに複数deltaがまとまる
場合もFrontendで描画機会を挟み、動きを減らす設定では待機を省く。短い受け答え、途中回答、確定回答、
箇条書き、表は同じ本文font tokenを使う。右カラムは現在の操作と「方針」「調査」「判定」「回答」の
4状態を先に示し、その下へactionとobservationの要約を時系列で並べる。ログ部分だけに高さ上限と
内部scrollを持たせ、参照資料は件数を残して初期状態では折り畳む。ReActという語だけで価値を説明せず、
実際に選んだactionとobservationの要約で動きを見せる。HeaderにはAgentic RAG、資料件数、資料一覧への導線を置き、
scroll中も到達できるよう上部に固定する。右カラムには同じ資料buttonを重ねない。現在の会話タイトルも
Header直下に固定し、長い回答を
読んでいる間に会話の対象を見失わないようにする。中央では技術語を減らした自然な会話を優先し、
ReActの操作と理由は右側の調査ログへ分離する。

調査ログはstream eventを1行ずつ直訳せず、同じ目的の開始・完了eventを一つの段階へまとめる。
資料操作は開始と結果を対応させ、完了後は結果側だけを残す。縦長の段階cardは重ねず箇条書きにし、
具体的な操作、結果件数、固定reason codeから作った理由を逐次追加する。会話履歴は処理中も読める情報であるため、
操作禁止を透明度では表さず、タイトルと更新日時の高さを維持する。

文体はPlannerのanswer formatを使い、短い事実確認は結論だけ、比較は軸を揃え、手順は番号付き、
根拠不足は確認できた範囲と次に必要な条件を返す。不要な挨拶、毎回同じ見出し、route名、Verifier名、
過度な自己説明は回答本文へ入れない。

## Project Structure

### Documentation (this feature)

```text
specs/002-streaming-agent-experience/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/requirements.md
└── contracts/streaming-turns.md
```

### Source Code (repository root)

```text
rag_app/
├── application.py              # 既存facade。run開始と確定結果を統合
├── react_controller.py         # ReAct decision、budget、重複action防止
├── evidence_grader.py          # observationの十分性・矛盾を判定
├── agents/verifier.py          # 候補回答全体を取得済み根拠だけで検証
├── public_activity*.py         # 操作名と固定reason codeの公開語彙
├── run_events.py               # 公開event modelと内部traceのallowlist投影
├── run_stream.py               # bounded queue、cancellation、terminal制御
├── agents/runtime.py           # action前後のhookとcancel確認を追加
├── presentation.py             # 確定answer/sourceの既存projection
└── web/
    ├── turns.py                # JSONとstreamのcontent negotiation
    └── streaming.py            # NDJSON encodingとdisconnect処理

frontend/src/
├── api/
│   ├── stream.ts               # UTF-8/line分割、event runtime validation
│   ├── client.ts               # stream turn作成を公開
│   └── types.ts                # discriminated event union
├── hooks/
│   └── useStreamingTurn.ts     # run lifecycle、cancel、会話誤配送防止
├── components/
│   ├── ConversationContextPanel.tsx
│   ├── ExecutionTimeline.tsx
│   └── QuestionForm.tsx        # 送信中は中止操作へ切替
└── App.tsx                     # conversation stateとの接続だけを維持

tests/
├── test_react_controller.py
├── test_run_events.py
├── test_streaming_api.py
├── test_application.py
└── test_web_api.py
```

**Structure Decision**: 現在のPython application + React構成を維持する。同期RAGをWeb adapterへ直接
埋め込まず、domainのrun eventとtransport encodingを分ける。各新規moduleは約200行を目安にし、
既存`application.py`、`turns.py`、`App.tsx`が肥大化する前にrun lifecycleを専用moduleへ移す。

## Delivery Order

1. Public event model、projection、NDJSON parserのcontract testを作る。
2. 既存回答処理へevent sinkを接続し、現在の一回実行をlive表示する。
3. Cancellationと確定時だけのSQLite保存を追加する。
4. 現在のtool loopをbounded ReAct stateへ置き換え、observation gradeと再計画を追加する。
5. Claim-evidence対応、Verifier、自然な回答formatを整える。
6. 右カラム、answer delta、中止UIを接続する。
7. 既存JSON API回帰、stream contract、browser、公開評価を実行し、architectureとquality gateを更新する。

## Constitution Check After Design

Phase 1の設計後も全項目PASS。新しい永続data、外部検索、write tool、認証境界の変更はない。
streamによって外部公開範囲が広がらないよう、内部traceと公開eventを別modelにした。ReActはbudgetと
tool allowlistを強める変更であり、自由度を無制限にはしない。

## Complexity Tracking

Constitution違反はないため記載なし。
