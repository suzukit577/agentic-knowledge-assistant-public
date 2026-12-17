/** APIの識別子を、画面で読みやすい資料種別・機能名へ変換する */

import type { DocumentCapability } from "./api/types";

// APIの識別子と表示文言を分け、文言変更が通信仕様へ影響しないようにする
export const CAPABILITY_LABELS: Record<DocumentCapability, string> = {
  semantic_search: "Semantic search",
  text_inspection: "Read text",
  table_analysis: "Analyze table",
  style_inspection: "Check formatting",
  image_inspection: "Inspect image",
  notebook_inspection: "Read notebook",
  multi_document_comparison: "Compare documents",
  deterministic_calculation: "Calculate",
};

export function roleLabel(role: string): string {
  const labels: Record<string, string> = {
    guideline: "Standard guidelines",
    commentary: "Commentary",
    guidebook: "Practical guide",
    glossary: "Glossary",
    template: "Template",
    template_bundle: "Template",
    reference_bundle: "Reference model",
    user_document: "Added documents",
  };
  return labels[role] ?? role;
}

/** 内部のcorpus IDを、利用者が出典を判断できる正式名称へ変換する */
export function collectionLabel(collection: string): string {
  const labels: Record<string, string> = {
    "digital-agency-guidelines":
      "Standard Guidelines for Promoting a Digital Society",
    "government-interoperability-framework":
      "Government Interoperability Framework (GIF)",
    "user-documents": "Added documents",
  };
  return labels[collection] ?? collection;
}
