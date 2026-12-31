export type CitationStatus = "cited" | "partial" | "invisible";

export interface SamplePage {
  id: string;
  label: string;
  category: string;
  description: string;
  content: string;
}

export interface SubscoreEntry {
  score: number;
  max: number;
}

export type SubscoresMap = Record<string, SubscoreEntry>;

export interface PassageItem {
  passage_id: string;
  index: number;
  heading: string;
  heading_level: number;
  text: string;
  word_count: number;
  fact_count: number;
  fact_matches: string[];
  fluff_matches: string[];
  has_orphan_opener: boolean;
  orphan_trigger: string | null;
  has_table: boolean;
  has_bullets: boolean;
  is_faq: boolean;
  first_sentence_words: number;
  citation_status: CitationStatus;
  cited_by_queries: string[];
  partial_by_queries: string[];
  max_hybrid_score: number;
}

export interface RankedPassageMatch {
  passage_id: string;
  heading: string;
  hybrid_score: number;
  dense_score: number;
  bm25_score: number;
  overlap_tokens: string[];
}

export interface CitationMatrixRow {
  query_id: string;
  intent: string;
  persona: string;
  text: string;
  status: CitationStatus;
  winning_passage_id: string | null;
  winning_heading: string | null;
  top_score: number;
  ranked_passages: RankedPassageMatch[];
}

export interface JsonLdFindings {
  blocks_found: number;
  valid_blocks: number;
  invalid_blocks: number;
  detected_types: string[];
  recommended_types_present: string[];
  has_date_modified: boolean;
  has_date_published: boolean;
  date_value: string | null;
  has_author_or_publisher: boolean;
  author_value: string | null;
  errors: string[];
  recommendations: string[];
}

export interface AuditRecord {
  audit_id: string;
  workspace_id?: string;
  source_label: string;
  source_mode: "paste" | "url" | "sample";
  source_url?: string | null;
  input_format?: string;
  document_title?: string;
  engine_mode?: string;
  total_words_before?: number;
  total_words_after?: number;
  original_score: number;
  rewritten_score: number;
  score_delta: number;
  coverage_before: number;
  coverage_after: number;
  cited_queries_before: number;
  cited_queries_after: number;
  total_queries: number;
  subscores_before: SubscoresMap;
  subscores_after: SubscoresMap;
  passages: PassageItem[];
  passages_after: PassageItem[];
  queries: Array<{
    query_id: string;
    intent: string;
    persona: string;
    text: string;
    source?: string;
  }>;
  citation_matrix: CitationMatrixRow[];
  citation_matrix_after: CitationMatrixRow[];
  json_ld_findings: JsonLdFindings;
  json_ld_findings_after?: JsonLdFindings;
  original_markdown: string;
  rewritten_markdown: string;
  generated_jsonld: string;
  rewrite_notes: string[];
  fluff_count_before: number;
  fluff_count_after: number;
  fact_count_before: number;
  fact_count_after: number;
  cited_passage_count: number;
  partial_passage_count: number;
  invisible_passage_count: number;
  storage_backend?: string;
  created_at: string;
}

export interface AuditSummary {
  audit_id: string;
  source_label: string;
  source_mode: "paste" | "url" | "sample";
  source_url: string | null;
  original_score: number;
  rewritten_score: number;
  score_delta: number;
  coverage_before: number;
  coverage_after: number;
  passage_count: number;
  has_valid_jsonld: boolean;
  created_at: string;
}

export interface AuditListResponse {
  items: AuditSummary[];
  total: number;
  limit: number;
  offset: number;
  storage_backend: string;
}
