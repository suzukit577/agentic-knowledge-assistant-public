/** 公開してよい項目だけで資料を検索・選択する一覧画面 */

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
  // 通信処理はhookへ閉じ、ここでは確認済みの表示項目だけを扱う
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
        aria-label="Close document list"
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
            <p className="eyebrow">Searchable documents</p>
            <h2 id="document-drawer-title">Available documents</h2>
          </div>
          <button
            type="button"
            className="drawer-close"
            onClick={onClose}
            autoFocus
          >
            Close
          </button>
        </header>

        <p className="document-drawer-description">
          Browse downloaded public documents and supported files you added.
        </p>

        <div className="document-filters">
          <label>
            <span>Search documents</span>
            <input
              type="search"
              value={query}
              maxLength={200}
              placeholder="Title or category"
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>
          <label>
            <span>Collection</span>
            <select
              value={collection}
              onChange={(event) => setCollection(event.target.value)}
            >
              <option value="">All collections</option>
              {collections.map((collectionName) => (
                <option value={collectionName} key={collectionName}>
                  {collectionLabel(collectionName)}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Document type</span>
            <select
              value={role}
              onChange={(event) => setRole(event.target.value)}
            >
              <option value="">All types</option>
              <option value="guideline">Standard guidelines</option>
              <option value="commentary">Commentary</option>
              <option value="guidebook">Practical guide</option>
              <option value="glossary">Glossary</option>
              <option value="template_bundle">Template</option>
              <option value="reference_bundle">Reference model</option>
              <option value="user_document">Added documents</option>
            </select>
          </label>
        </div>

        <div
          className="document-result-heading"
          role="status"
          aria-live="polite"
        >
          <strong>{loading ? "Searching…" : `${total}`}</strong>
          {!loading && total > 0 && <span>{items.length} shown</span>}
        </div>

        {error && (
          <p className="document-error" role="alert">
            {error}
          </p>
        )}
        {!loading && !error && total === 0 && (
          <p className="document-empty">
            No supported documents match your filters.
          </p>
        )}

        <div className="document-groups">
          {groupedItems.map(([collectionName, documents]) => (
            <section className="document-group" key={collectionName}>
              <h3>{collectionLabel(collectionName)}</h3>
              <ul>
                {documents.map((document) => (
                  <li key={document.document_id}>
                    <div className="document-item-heading">
                      <span className="document-extension">
                        {document.extension.replace(".", "").toUpperCase()}
                      </span>
                      <div>
                        <strong>{document.title}</strong>
                        <span>{roleLabel(document.role)}</span>
                      </div>
                    </div>
                    {document.publisher && (
                      <p className="document-publisher">
                        Publisher: {document.publisher}
                      </p>
                    )}
                    {document.source_url && (
                      <p className="document-source-links">
                        <a
                          href={document.source_url}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Official source
                        </a>
                        {document.license_url && (
                          <a
                            href={document.license_url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            {document.license_name ?? "Terms of use"}
                          </a>
                        )}
                      </p>
                    )}
                    <div className="document-capabilities">
                      {document.capabilities.map((capability) => (
                        <span key={capability}>
                          {CAPABILITY_LABELS[capability]}
                        </span>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => onUseDocument(document)}
                    >
                      Ask about this document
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
            {loadingMore ? "Loading…" : "Show more"}
          </button>
        )}

        <p className="document-catalog-note">
          This list shows files in supported formats. Encrypted or damaged files
          may be unreadable. You cannot open or download local originals here.
        </p>
      </aside>
    </div>
  );
}
