# 開発履歴

[English](../../history/project-history.md) · [文書一覧](../index.md)

この文書は、公開前の Git 履歴と現行文書から確認できる開発上の節目を要約したものです。細かな commit の代替ではなく、現在の公開コーパス版へ至るまでに、対象資料、Agent、検索、画面、評価の境界をどう変更したかを示します。

## 文書検索 prototype

2026年7月に、文書検索と質問応答の baseline を作成しました。PDF、表計算、presentation、Notebook、画像を共通の文書表現へ変換し、検索結果を使って回答を生成する経路を検証しました。

その後、質問分析、検索、表分析、書式確認、画像確認、計算、複数資料比較を tool として分け、回答に使用した document ID と locator を残す Agentic RAG pipeline へ移行しました。資料から確認できない内容を補わず、根拠不足を回答拒否として扱う評価項目を追加しました。

## Local Web application

2026年9月に、FastAPI と React による loopback 限定の Web application を追加しました。質問、回答、参照元を SQLite へ保存し、追質問を検索可能な質問へ補う会話処理を実装しました。

利用者文書の path は backend 内部へ閉じ、model へは application が発行した document ID と必要な content だけを渡す設計としました。Tool は read-only とし、任意 file read、任意 SQL、外部書き込みを許可しません。

## 仕様駆動の再編

2026年10月に、module を framework adapter、domain、retrieval、tool、persistence、serialization の責務で分割し、Ruff、Prettier、pre-commit、仕様文書、受入条件、品質ゲートを整備しました。実装、README、評価、data boundary を同じ変更単位で更新する規則を導入しました。

## 公開コーパスへの移行

公開前の内部資料を対象から外し、デジタル庁が公開する「デジタル社会推進標準ガイドライン」へ demo corpus を置き換えました。公式 URL、公開日、file size、SHA-256、license を manifest に固定し、資料本体、検索 index、会話 database は Git に含めない構成です。

公開版では、固定した資料一式に対する代表質問と回答拒否を評価し、質問、期待する evidence、判定方法、model 条件を記録します。少数の評価結果を未知の質問に対する一般性能とはみなしません。

## 公開準備

Cross-Agent レビュー、SQL 規約、API key と dotenv の境界、画面上の会話 context 表示、公開可能な生成物の確認を追加しました。公開履歴では、この状態を最初の基準点とします。

## この文書の扱い

公開版のGit履歴は、公開対象のファイルだけを集めた初回コミットから始まります。旧リポジトリの履歴とタグは引き継いでいません。
現行仕様はspecs、処理境界はarchitecture、実行手順はgetting-started、評価結果はprojectを参照し、
本書を現行手順の代わりには使用しません。
