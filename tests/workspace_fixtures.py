"""Build a minimal verified corpus shared by workspace discovery tests."""

import hashlib
from pathlib import Path

from pypdf import PdfWriter

from rag_app.corpus_manifest_models import CorpusManifest, ManifestArtifact
from rag_app.corpus_receipt import InstalledArtifact, InstalledFile, write_receipt


def write_demo_pdf(demo_root: Path) -> CorpusManifest:
    """Create a single-page PDF readable by the parser and its receipt under a temporary root."""

    pdf = demo_root / "documents" / "guide" / "guide.pdf"
    pdf.parent.mkdir(parents=True)
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    with pdf.open("wb") as output:
        writer.write(output)
    source = demo_root / "artifacts" / "guide.pdf"
    source.parent.mkdir()
    source.write_bytes(pdf.read_bytes())
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    artifact = ManifestArtifact(
        logical_id="guide",
        title="公開ガイド",
        role="guideline",
        source_url="https://www.digital.go.jp/assets/guide.pdf",
        source_updated_at="2026-07-15",
        file_name="guide.pdf",
        media_type="application/pdf",
        sha256=digest,
        expected_size=pdf.stat().st_size,
        max_download_bytes=4096,
        archive_policy=None,
    )
    manifest = CorpusManifest(
        corpus_id="public-guide",
        corpus_version="2026-07-15",
        title="公開ガイド",
        landing_page_url="https://www.digital.go.jp/resources/example",
        publisher="デジタル庁",
        license_name="PDL1.0",
        license_url="https://www.digital.go.jp/resources/open_data/public_data_license_v1.0",
        attribution="出典: デジタル庁",
        modified_notice="本プロジェクトが加工",
        artifacts=(artifact,),
        manifest_sha256="a" * 64,
    )
    installed = InstalledArtifact(
        logical_id="guide",
        source_path="artifacts/guide.pdf",
        actual_size=source.stat().st_size,
        actual_sha256=digest,
        documents=(
            InstalledFile(
                path="documents/guide/guide.pdf",
                size=pdf.stat().st_size,
                sha256=digest,
            ),
        ),
    )
    write_receipt(demo_root, manifest, (installed,))
    return manifest
