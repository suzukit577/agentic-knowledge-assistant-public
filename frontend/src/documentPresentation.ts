/** Map API identifiers to readable document types and capability names. */

import type { DocumentCapability } from "./api/types";

// Separate labels from identifiers so wording changes leave the API unchanged.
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

/** Show official source names for internal corpus IDs. */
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
