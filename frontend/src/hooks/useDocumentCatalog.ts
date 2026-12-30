/** Manage catalog filters, debouncing and pagination. */

import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError, getDocuments } from "../api/client";
import type { DocumentItem } from "../api/types";

export function useDocumentCatalog(open: boolean, onClose: () => void) {
  const [query, setQuery] = useState("");
  const [collection, setCollection] = useState("");
  const [role, setRole] = useState("");
  const [items, setItems] = useState<DocumentItem[]>([]);
  const [collections, setCollections] = useState<string[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Discard stale responses on filter changes to keep results from different queries separate.
  const requestId = useRef(0);

  useEffect(() => {
    if (!open) return;
    const currentRequest = ++requestId.current;
    // Debounce input to avoid reloading the catalog on every keystroke.
    const timeout = window.setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const response = await getDocuments({
          query,
          collection,
          role,
          offset: 0,
        });
        if (requestId.current !== currentRequest) return;
        setItems(response.items);
        setCollections(response.collections);
        setTotal(response.total);
      } catch (fetchError) {
        if (requestId.current === currentRequest) {
          setItems([]);
          setTotal(0);
          setError(documentErrorMessage(fetchError));
        }
      } finally {
        if (requestId.current === currentRequest) setLoading(false);
      }
    }, 250);
    return () => window.clearTimeout(timeout);
  }, [collection, open, query, role]);

  useEffect(() => {
    if (!open) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [onClose, open]);

  const groupedItems = useMemo(() => {
    const groups = new Map<string, DocumentItem[]>();
    for (const item of items) {
      groups.set(item.collection, [
        ...(groups.get(item.collection) ?? []),
        item,
      ]);
    }
    return Array.from(groups.entries());
  }, [items]);

  const loadMore = async () => {
    if (loadingMore || items.length >= total) return;
    const currentRequest = ++requestId.current;
    setLoadingMore(true);
    setError(null);
    try {
      const response = await getDocuments({
        query,
        collection,
        role,
        offset: items.length,
      });
      if (requestId.current === currentRequest) {
        setItems((current) => [...current, ...response.items]);
        setCollections(response.collections);
        setTotal(response.total);
      }
    } catch (fetchError) {
      if (requestId.current === currentRequest) {
        setError(documentErrorMessage(fetchError));
      }
    } finally {
      if (requestId.current === currentRequest) setLoadingMore(false);
    }
  };

  return {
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
  };
}

function documentErrorMessage(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Could not load the document list.";
}
