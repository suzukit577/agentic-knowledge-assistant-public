# 文書索引の更新・再利用・復旧

[English](../../development/data-engineering-practice.md) · [文書一覧](../index.md)

## 入力と版の契約

取得元・利用条件・再取得は [公開デモ資料](../getting-started/demo-corpus.md)、利用者文書と保存先は [データ境界](../architecture/data-boundary.md)、起動は [初回実行](../getting-started/quickstart.md)を参照する。利用者文書は Git や検証ログへ含めない。

`DocumentWorkspaceSnapshot` を文書一覧・解決・索引に共用する。索引の粒度は文書 chunk であり、文書 ID と snapshot に従う。再利用条件は snapshot ID、embedding モデル・次元、chunking 版、loader 版から作る fingerprint である。原文の版と処理設定の版を同時に確認する。

`index_manager.py` は索引の構築と切り替え、`index_state.py` は版と構築完了を示すマーカー、`vector_index_io.py` は保存形式と読み取り時の検査を担当する。読み取り時には、NumPy 配列の行数・次元・dtype、JSONL の文書数、マニフェストのチェックサムが一致する必要がある。

## 更新と失敗の扱い

- 同じ fingerprint かつ検査に通る索引を再利用し、文書を再 embedding しない。別の質問を検索する際の embedding 呼出しとは別である。
- snapshot または処理版が変わる場合は全件再構築する。差分更新・オンライン切替えを前提とせず、文書変更後は既存の再起動手順を使う。
- staging に data と state を保存し、最後に完成 marker を書く。既存索引を backup へ退避後、新しい索引を配置する。
- 新しい索引の配置で通常の例外が起きた場合は backup を元へ戻す。再起動や電源断を含む crash-atomic な切替えではなく、二つの rename の間には配置先がない期間がある。
- 旧版が残っても、新しい snapshot と一致しなければその旧版での起動を成功扱いにしない。状態が一致していても data が壊れていれば再構築する。

## 復旧手順

1. 書込みを止め、対象 snapshot と設定版、索引 directory の状態を確認する。raw 文書や絶対 path をログへ転記しない。
2. staging・backup が残っている場合は調査用に保全し、marker だけで完成と判定しない。manifest と data の整合も確認する。
3. 元資料が利用可能なら、原因を除去して既存の起動手順で再構築する。通常例外からの再試行は自動テストで確認し、電源断後の残骸選択は未検証と区別する。
4. 文書一覧と検索が同じ snapshot を利用し、新しい文書の索引状態が一致することを確認する。データの保存と無停止提供を同じ保証として扱わない。

## 外部 API を使わない検証

```sh
uv run python -m unittest tests.test_index_manager tests.test_vector_store -v
```

合成文書・fake embeddings・一時 directory を使う。既存検査は同一版の再利用、版変更、embedding 失敗、checksum 破損を確認する。切替え途中の rename 失敗では旧索引全体の一致と読取り、再試行後の新しい版を確認する。全体の検査は [品質ゲート](quality-gates.md)に従う。

理解確認では「同じ入力版とは何か」「marker と checksum の役割」「旧版保護が起動成功を意味しない理由」を説明する。本人の説明、実 API 評価、実運用は unit test の成功と分けて記録する。
