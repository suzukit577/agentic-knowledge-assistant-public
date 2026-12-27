# Configuration boundary

[日本語](../docs/ja/config/README.md) · [Documentation](../docs/README.md)

Keep only settings that belong in version control and can be reviewed here.

- [demo-corpus.json](demo-corpus.json) lists the official files and terms for the default Digital Agency guidelines.
- [demo-corpus-gif.json](demo-corpus-gif.json) lists the official files and terms for the optional GIF 2.3 collection.
- Keep downloaded documents, receipts, extracted files, indexes and credentials out of this directory. Use local storage under `data/` or `cache/` for runtime data.

Before committing a manifest change, check the official information page, distribution and rights notices. Do not update URLs or digests automatically. At startup, only the IDs listed in [rag_app/corpus_registry.py](../rag_app/corpus_registry.py) are valid.
