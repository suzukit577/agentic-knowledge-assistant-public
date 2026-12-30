import { useText } from "../language";
/** List and filter documents by fields approved for display. */

import type { DocumentItem } from "../api/types";
import {
  CAPABILITY_LABELS,
  collectionLabel,
  roleLabel,
} from "../documentPresentation";
import { useDocumentCatalog } from "../hooks/useDocumentCatalog";

type DocumentsDrawerProps = {
  open: boolean;
  onClose: () => void;
  onUseDocument: (document: DocumentItem) => void;
};

export function DocumentsDrawer({
  open,
  onClose,
  onUseDocument,
}: DocumentsDrawerProps) {
  const t = useText();
  // The hook handles requests. Render only the fields selected for display.
  const {
    query,
    setQuery,
    collection,
    setCollection,
    role,
    setRole,
    items,
    collections,
    total,
    loading,
    loadingMore,
    error,
    groupedItems,
    loadMore,
  } = useDocumentCatalog(open, onClose);

  if (!open) {
    return null;
  }

  return (
    <div className="document-drawer-layer">
      <button
        type="button"
        className="document-drawer-backdrop"
        aria-label={t("Close document list")}
        onClick={onClose}
      />
      <aside
        id="document-drawer"
        className="document-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="document-drawer-title"
      >
        <header className="document-drawer-heading">
          <div>
            <p className="eyebrow">{t("Searchable documents")}</p>
            <h2 id="document-drawer-title">{t("Available documents")}</h2>
          </div>
          <button
            type="button"
            className="drawer-close"
            onClick={onClose}
            autoFocus
          >
            {t("Close")}
          </button>
        </header>

        <p className="document-drawer-description">
          {t(
            "Browse downloaded public documents and supported files you added.",
          )}
        </p>

        <div className="document-filters">
          <label>
            <span>{t("Search documents")}</span>
            <input
              type="search"
              value={query}
              maxLength={200}
              placeholder={t("Title or category")}
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>
          <label>
            <span>{t("Collection")}</span>
            <select
              value={collection}
              onChange={(event) => setCollection(event.target.value)}
            >
              <option value="">{t("All collections")}</option>
              {collections.map((collectionName) => (
                <option value={collectionName} key={collectionName}>
                  {t(collectionLabel(collectionName))}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>{t("Document type")}</span>
            <select
              value={role}
              onChange={(event) => setRole(event.target.value)}
            >
              <option value="">{t("All types")}</option>
              <option value="guideline">{t("Standard guidelines")}</option>
              <option value="commentary">{t("Commentary")}</option>
              <option value="guidebook">{t("Practical guide")}</option>
              <option value="glossary">{t("Glossary")}</option>
              <option value="template_bundle">{t("Template")}</option>
              <option value="reference_bundle">{t("Reference model")}</option>
              <option value="user_document">{t("Added documents")}</option>
            </select>
          </label>
        </div>

        <div
          className="document-result-heading"
          role="status"
          aria-live="polite"
        >
          <strong>{loading ? t("Searching…") : `${total}`}</strong>
          {!loading && total > 0 && (
            <span>
              {items.length} {t("shown")}
            </span>
          )}
        </div>

        {error && (
          <p className="document-error" role="alert">
            {t(error)}
          </p>
        )}
        {!loading && !error && total === 0 && (
          <p className="document-empty">
            {t("No supported documents match your filters.")}
          </p>
        )}

        <div className="document-groups">
          {groupedItems.map(([collectionName, documents]) => (
            <section className="document-group" key={collectionName}>
              <h3>{t(collectionLabel(collectionName))}</h3>
              <ul>
                {documents.map((document) => (
                  <li key={document.document_id}>
                    <div className="document-item-heading">
                      <span className="document-extension">
                        {document.extension.replace(".", "").toUpperCase()}
                      </span>
                      <div>
                        <strong>{document.title}</strong>
                        <span>{t(roleLabel(document.role))}</span>
                      </div>
                    </div>
                    {document.publisher && (
                      <p className="document-publisher">
                        {t("Publisher:")} {document.publisher}
                      </p>
                    )}
                    {document.source_url && (
                      <p className="document-source-links">
                        <a
                          href={document.source_url}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {t("Official source")}
                        </a>
                        {document.license_url && (
                          <a
                            href={document.license_url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            {document.license_name ?? t("Terms of use")}
                          </a>
                        )}
                      </p>
                    )}
                    <div className="document-capabilities">
                      {document.capabilities.map((capability) => (
                        <span key={capability}>
                          {t(CAPABILITY_LABELS[capability])}
                        </span>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => onUseDocument(document)}
                    >
                      {t("Ask about this document")}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>

        {items.length < total && (
          <button
            type="button"
            className="document-load-more"
            disabled={loadingMore}
            onClick={() => void loadMore()}
          >
            {loadingMore ? t("Loading…") : t("Show more")}
          </button>
        )}

        <p className="document-catalog-note">
          {t(
            "This list shows files in supported formats. Encrypted or damaged files may be unreadable. You cannot open or download local originals here.",
          )}
        </p>
      </aside>
    </div>
  );
}
