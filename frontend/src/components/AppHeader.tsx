/** アプリ名、資料一覧、稼働状態をまとめたヘッダー */

type Props = {
  documentsOpen: boolean;
  documentCount: number | null;
  isReady: boolean;
  hasHealthError: boolean;
  onOpenDocuments: () => void;
};

export function AppHeader({
  documentsOpen,
  documentCount,
  isReady,
  hasHealthError,
  onOpenDocuments,
}: Props) {
  return (
    <header className="topbar">
      <div className="brand-block">
        <span className="brand-signal" aria-hidden="true">
          A
        </span>
        <div>
          <p className="eyebrow">Search across documents</p>
          <h1>
            Agentic Knowledge Assistant <span>Agentic RAG</span>
          </h1>
        </div>
      </div>
      <div className="topbar-actions">
        <button
          type="button"
          className="documents-button"
          aria-controls="document-drawer"
          aria-expanded={documentsOpen}
          onClick={onOpenDocuments}
        >
          <span className="documents-button-label">Documents</span>
          <strong>{documentCount === null ? "…" : `${documentCount}`}</strong>
        </button>
        {/* 色だけに頼らず、支援技術にも起動状態を伝える */}
        <div
          className={`health-badge ${isReady ? "health-ready" : "health-waiting"}`}
          role="status"
          aria-live="polite"
        >
          <span aria-hidden="true" />
          {isReady
            ? "Ready"
            : hasHealthError
              ? "Connection error"
              : "Connecting"}
        </div>
      </div>
    </header>
  );
}
