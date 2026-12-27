# Configuration boundary

[English](../../../config/README.md) · [文書一覧](../index.md)

このdirectoryには、review可能でGit追跡すべき設定だけを置く。

- [`demo-corpus.json`](../../../config/demo-corpus.json): 既定の標準ガイドラインの公式artifactと利用条件
- [`demo-corpus-gif.json`](../../../config/demo-corpus-gif.json): 選択可能なGIF 2.3の公式artifactと利用条件
- 取得資料、receipt、展開物、index、credential: `data/`または`cache/`へ保存し、ここへ置かない

ManifestのURLやdigestは自動追随させず、公式案内ページ、配布物、権利表示を確認した変更だけを
commitする。起動時に選べるIDは`rag_app/corpus_registry.py`のallowlistへ限定する。
