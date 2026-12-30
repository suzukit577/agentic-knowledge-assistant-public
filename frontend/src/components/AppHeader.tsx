import { useText } from "../language";
import { LanguageButton } from "../LanguageButton";
/** Show the app name, document list and service status. */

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
  const t = useText();
  return (
    <header className="topbar">
      <div className="brand-block">
        <span className="brand-signal" aria-hidden="true">
          A
        </span>
        <div>
          <p className="eyebrow">{t("Search across documents")}</p>
          <h1>
            Agentic Knowledge Assistant <span>Agentic RAG</span>
          </h1>
        </div>
      </div>
      <div className="topbar-actions">
        <LanguageButton />
        <button
          type="button"
          className="documents-button"
          aria-controls="document-drawer"
          aria-expanded={documentsOpen}
          onClick={onOpenDocuments}
        >
          <span className="documents-button-label">{t("Documents")}</span>
          <strong>{documentCount === null ? "…" : `${documentCount}`}</strong>
        </button>
        {/* Announce startup status to assistive technology as well as showing it in color. */}
        <div
          className={`health-badge ${isReady ? "health-ready" : "health-waiting"}`}
          role="status"
          aria-live="polite"
        >
          <span aria-hidden="true" />
          {isReady
            ? t("Ready")
            : hasHealthError
              ? t("Connection error")
              : t("Connecting")}
        </div>
      </div>
    </header>
  );
}
