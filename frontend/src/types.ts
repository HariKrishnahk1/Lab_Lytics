export const MEDICAL_DISCLAIMER =
  'LABLYTICS only helps you read and track values printed on your lab report. It does not diagnose conditions or recommend treatment. Please consult a qualified doctor for interpretation.';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'USER' | 'ADMIN';
  is_active: boolean;
  email_verified: boolean;
  preferred_language: 'en' | 'ta';
  created_at: string;
}

export interface ReportSummary {
  id: string;
  original_filename: string;
  mime_type: string;
  file_extension: string;
  file_size_bytes: number;
  page_count: number;
  status: string;
  error_code: string | null;
  error_message: string | null;
  report_type: string | null;
  report_type_name: string;
  report_date: string | null;
  lab_name: string | null;
  patient_age_display: string | null;
  patient_sex_display: string | null;
  is_verified: boolean;
  verified_at: string | null;
  created_at: string;
}

export interface ResultRow {
  id?: string;
  canonical_name: string;
  printed_test_name: string;
  value_numeric: number | null;
  value_text: string | null;
  unit: string | null;
  normalized_unit?: string | null;
  reference_low: number | null;
  reference_high: number | null;
  reference_text: string | null;
  range_status: string;
  range_status_label?: string;
  specimen?: string | null;
  method?: string | null;
  source_page: number;
  bbox?: number[] | null;
  confidence: number;
  field_status: 'OK' | 'NEEDS_REVIEW' | 'MISSING';
  is_verified?: boolean;
  verified_by?: string | null;
  verified_at?: string | null;
}

export interface ExtractionDraftResponse {
  report: ReportSummary;
  extraction_run: {
    id: string;
    parser_name: string;
    parser_version: string;
    extraction_method: string;
    blur_detected: boolean;
    low_res_warning: boolean;
    mean_confidence: number | null;
    needs_review_count: number;
    quality_metrics: {
      warnings?: string[];
      recognized_format?: boolean;
      pages?: Array<{
        page_number: number;
        method: string;
        confidence: number;
        blur_score?: number | null;
        blur_detected?: boolean;
        low_res_warning?: boolean;
      }>;
    };
    raw_ocr_preview: string;
  } | null;
  raw_ocr_rows: ResultRow[];
  rows: ResultRow[];
  disclaimer: string;
}

export interface CatalogGroup {
  report_type_code: string;
  report_type_name: string;
  tests: Array<{
    canonical_name: string;
    display_name: string;
    standard_unit: string;
    confirmed_count: number;
  }>;
}

export interface TrendPoint {
  upload_id: string;
  date: string;
  value: number | null;
  raw_value: number | null;
  unit: string | null;
  printed_unit: string | null;
  unit_mismatch: boolean;
  converted: boolean;
  reference_low: number | null;
  reference_high: number | null;
  reference_text: string | null;
  range_status: string;
  range_status_label: string;
  is_missing: boolean;
  is_outlier: boolean;
  outlier_rank: number | null;
  outlier_score: number | null;
  outlier_label: string | null;
}

export interface TrendResponse {
  disclaimer: string;
  canonical_name: string;
  display_name: string;
  unit: string | null;
  compatible_report_count: number;
  has_trend: boolean;
  trend_message: string | null;
  unit_mismatch_detected: boolean;
  change_indicator: 'increased' | 'decreased' | 'stable' | 'insufficient_data';
  change_percent: number | null;
  change_label: string;
  stability_threshold_pct: number;
  ml_analysis: {
    eligible: boolean;
    sample_count: number;
    min_samples_required: number;
    message: string;
    note: string;
  };
  points: TrendPoint[];
}
