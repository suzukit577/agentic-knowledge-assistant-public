"""確認済みのマニフェストから公開デモ資料を準備するCLI"""

import argparse
import sys
from pathlib import Path

# ファイルを直接実行した場合もパッケージを読めるよう、この入口だけでルートを補う
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rag_app.corpus_archive import UnsafeArchiveError
from rag_app.corpus_fetch import (
    CorpusFetchError,
    CorpusIntegrityError,
    fetch_corpus,
    verify_installed_corpus,
)
from rag_app.corpus_manifest import ManifestValidationError
from rag_app.corpus_registry import (
    CorpusSelectionError,
    available_corpus_ids,
    load_registered_manifest,
    resolve_corpus,
)
from rag_app.settings import DEMO_CORPUS_ID, DOCUMENTS_DIR


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """取得とlocal検証だけに操作を限定した引数を解釈する"""

    parser = argparse.ArgumentParser(description="公開demo corpusを準備します。")
    parser.add_argument(
        "--corpus",
        choices=available_corpus_ids(),
        default=DEMO_CORPUS_ID,
        help="取得する公開corpus ID。省略時はRAG_DEMO_CORPUSまたは既定値を使います。",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="networkへ接続せず、取得済みcorpusだけを検証します。",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """安全なreason codeを表示し、contractで定めたexit codeを返す"""

    args = parse_args(argv)
    try:
        registration = resolve_corpus(
            args.corpus,
            project_root=ROOT,
            documents_root=DOCUMENTS_DIR,
        )
        manifest = load_registered_manifest(registration)
    except (CorpusSelectionError, ManifestValidationError) as error:
        _error("manifest_invalid", str(error))
        return 2
    try:
        if args.verify_only:
            receipt = verify_installed_corpus(manifest, registration.installation_root)
        else:
            receipt = fetch_corpus(manifest, registration.installation_root)
    except CorpusIntegrityError as error:
        _error("integrity_error", error.reason_code)
        return 4
    except UnsafeArchiveError as error:
        _error("unsafe_archive", str(error))
        return 5
    except CorpusFetchError as error:
        if error.reason_code == "corpus_install_failed":
            _error("install_error", error.reason_code)
            return 5
        _error("network_error", error.reason_code)
        return 3
    except OSError:
        # Local pathや例外本文は表示せず、運用者が再試行できる分類だけを返す
        _error("install_error", "local_io_failed")
        return 5
    print(
        f"ready corpus={receipt.corpus_id} "
        f"version={receipt.corpus_version} snapshot={receipt.snapshot_id}"
    )
    return 0


def _error(category: str, reason: str) -> None:
    """Absolute pathやprovider responseを含まない固定形式で失敗を示す"""

    print(f"error category={category} reason={reason}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
