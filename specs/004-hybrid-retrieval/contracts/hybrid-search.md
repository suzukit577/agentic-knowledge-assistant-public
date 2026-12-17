# Internal Contract: Hybrid Search

## Input

- `query`: 1〜500文字の正規化前質問
- `k`: 0以上10以下の最終候補数
- `filter`: 既存と同じscalar完全一致または`$in`

## Processing guarantees

1. Semanticとlexicalは同じDocument集合、同じfilterを使う
2. 内部候補は各方式最大50件に制限する
3. 同じchunkは順位統合前に一つのidentityへまとめる
4. Weighted RRFはsemantic 20、lexical 1の固定重みと1始まり順位を使う
5. 同点は最良の個別順位、元Document順で安定化する
6. Unknown filter、空query、非有限scoreは拒否する

## Output

既存caller向けには`(Document, rank_distance)`を上位`k`件返す。`rank_distance`は小さいほど統合順位が高く、semanticの二乗L2距離とは区別する。

評価caller向けには次を返す。

- semantic-onlyの上位候補
- lexical-onlyの上位候補
- fused候補と各方式の順位
- retrieval version

Document metadataとtool射影の公開項目は変更せず、local pathと本文digestは外へ返さない。
