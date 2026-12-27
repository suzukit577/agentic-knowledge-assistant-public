# Research: 検索品質の測定とHybrid Retrieval

[English](../../../../specs/004-hybrid-retrieval/research.md) · [文書一覧](../../index.md)

## Decision 1: 文字N-gramとASCII識別子をローカル語彙順位に使う

**Decision**: NFKCとcasefold後の日本語2・3文字N-gram、ASCIIの完全識別子と構成要素をtokenとして、BM25系scoreを計算する。Title tokenは本文と区別して一定のboostを与える。

**Rationale**: 公開資料は日本語中心で空白分かち書きが安定せず、`DS-100`、`PJMO`、列名等のexact termも多い。文字N-gramなら辞書や形態素解析serviceを追加せず、表記揺れとexact termを同じ境界で扱える。

**Alternatives considered**:

- 形態素解析器: 日本語語境界は改善するが、native dictionaryを含む新規dependencyと配布負荷が今回の規模に対して大きい
- whitespace tokenだけ: 日本語本文の大半で一文が一tokenになり、部分一致を拾えない
- 単純substring件数: 文書長と語の希少性を補正できず、長い資料が過度に有利になる

## Decision 2: Reciprocal Rank Fusionでsemanticとlexicalを統合する

**Decision**: 各方式のraw scoreではなく1始まりの順位を使い、semantic 1.1、lexical 1.0の固定重みとRRF定数でscoreを合算する。同点は両方式の最良順位、元chunk順の順で安定化する。

**Rationale**: 二乗L2距離とBM25 scoreは尺度も向きも異なる。直接加算せず順位を統合する。同時に、以前の20対1ではlexicalだけが発見した候補がsemantic下位候補にも勝てず、一方の方式を構造的に無効化していた。両方式が順位へ寄与できる近い重みとし、semanticをわずかに優先する。

**Alternatives considered**:

- Min-max正規化して加重和: 外れ値と候補poolへ敏感で、weightの根拠となる評価がまだない
- LLMによる順位付け: 費用、遅延、揺らぎ、追加の本文送信が増える
- Semantic順位だけ: exact identifierで語彙一致を活かせない

## Decision 3: 語彙索引は起動時に再構築する

**Decision**: 検証済み`NumpyVectorStore`が保持する同じDocument列から、プロセス起動時に語彙indexを作る。新しい永続fileは追加しない。

**Rationale**: 現行規模は約1,100 chunkであり、token countとdocument frequencyの構築は軽い。別manifest、checksum、atomic install、migrationを増やさず、dense・lexicalのsnapshot混在を構造的に防げる。

**Alternatives considered**:

- 語彙索引も永続化: 起動は速くなるが、二つの索引のtransactionとversion整合が必要になる
- SQLite全文検索: 日本語tokenizerと既存metadata filterの差を別adapterで管理する必要がある
- 外部検索server: local-firstと単一PCの範囲に対して運用が過剰になる

## Decision 4: 関連度thresholdとRerankerは今回導入しない

**Decision**: 各方式の候補数と最終件数だけを制限し、評価runへ順位を保存する。ThresholdとRerankerはscore分布と失敗caseを確認してから別featureで判断する。

**Rationale**: L2距離とBM25 scoreに未校正の閾値を置くと、正しい言い換えを0件として落とす危険がある。今回の目的はbaselineを残したまま候補recallを改善し、次の判断材料を作ることである。

**Alternatives considered**:

- 固定distance threshold: embedding modelやchunk変更で意味が変わる
- Cross-encoder Reranker: 日本語model、license、dependency、推論時間の比較が別途必要になる
- LLM relevance判定: 現行Evidence Graderと判断が重複し、検索単体評価がmodel出力へ依存する

## Decision 5: 検索評価を回答評価から分離する

**Decision**: 期待document IDと資料ごとのchunk必要語を持つ24件以上のquery suiteを作る。校正用と評価用を分け、評価用だけからRecall@1/3/5/10、MRR、複数期待資料の完全取得、chunk coverageを集計する。

**Rationale**: 旧回答評価は大半のcaseで回答本文の意味を検査せず、検索、生成、Verifierのどこで失敗したか分けられなかった。文書単位だけの検索評価も、同じ資料内の無関係chunkを成功と数える。検索評価を独立させ、held-out splitとchunk必要語を持たせれば、回答APIを呼ばずに候補順位の変化を比較できる。

**Alternatives considered**:

- 回答評価だけを増やす: 検索が改善しても生成の揺らぎで差を見失う
- 人手の画面確認だけ: 再現条件とcase単位の退行を保存できない
- 全文正解をLLM judgeで採点: 検索単体の測定にならず、judgeの追加費用と相関誤差が生じる
