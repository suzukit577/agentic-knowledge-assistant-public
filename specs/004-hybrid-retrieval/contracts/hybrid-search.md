# Internal Contract: Hybrid Search

## Input

- `query`: 1〜500文字の正規化前質問
- `k`: 0以上10以下の最終候補数
- `filter`: 既存と同じscalar完全一致または`$in`

## Processing guarantees

1. Semanticとlexicalは同じDocument集合、同じfilterを使う
2. 内部候補は各方式最大50件に制限する
3. 同じchunkは順位統合前に一つのidentityへまとめる
4. Weighted RRFは意味検索に1.1、語彙検索に1.0の重みを付け、定数5と1始まりの順位を使う
5. 同点は最良の個別順位、元Document順で安定化する
6. 資料番号が表題に一致する最上位の候補を先頭にする。一致がなければ意味検索の先頭を残す
7. 複数資料の件数調整後、意味検索の上位 `k` 件にあり、統合後に選外になった資料があれば、重複した資料の下位の断片と入れ替えて末尾へ加える
8. 未対応のフィルターや有限でないスコアは拒否する。正規化後に空になる質問は検索せず、空の結果を返す

## Output

既存caller向けには`(Document, rank_distance)`を上位`k`件返す。`rank_distance` は最終的な表示順を1から数えた値で、意味検索の二乗L2距離とは区別する。

評価caller向けには次を返す。

- semantic-onlyの上位候補
- lexical-onlyの上位候補
- fused候補と各方式の順位
- retrieval version

Document metadataとtool射影の公開項目は変更せず、local pathと本文digestは外へ返さない。
