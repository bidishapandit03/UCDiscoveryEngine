export type EvidenceStrength = "strong" | "moderate" | "thin";

export type FieldTone = "demand" | "gap" | "churn" | "expectation";

export interface Quote {
  id: string;
  source_type: string;
  text: string;
}

export interface SplitRow {
  label: string;
  count: number;
  percent: number;
  display: string;
  smallN: boolean;
}

export interface SummaryStat {
  label: string;
  value: string;
  detail: string;
}

export interface SummaryInsight {
  label: string;
  value: string;
  detail: string;
}

export interface SummaryData {
  generatedAt: string;
  title: string;
  tagline: string;
  snapshot: string;
  stats: SummaryStat[];
  insights: SummaryInsight[];
  sourceNote: string;
  limitation: string;
}

export interface PipelineMetric {
  label: string;
  value: string | number;
}

export interface PipelineStage {
  id: string;
  number: string;
  title: string;
  summary: string;
  metrics: PipelineMetric[];
  details: string[];
}

export interface FunnelRow {
  label: string;
  value: number;
}

export interface SourceRow {
  source: string;
  label: string;
  raw: number;
  clean: number;
  booking: number;
  cleanPct: string;
  bookingPct: string;
  rawDisplay: string;
  bookingDisplay: string;
}

export interface PipelineData {
  generatedAt: string;
  title: string;
  intro: string;
  funnel: FunnelRow[];
  stages: PipelineStage[];
  customerSources: SourceRow[];
  documentSources: SourceRow[];
  limitation: string;
  sourceNote: string;
}

export interface FieldMeta {
  field: string;
  label: string;
  description: string;
  tone: FieldTone;
  count: number;
}

export interface ThemeSummary {
  id: string;
  field: string;
  fieldLabel: string;
  fieldDescription: string;
  tone: FieldTone;
  cluster: number;
  name: string;
  originalName: string;
  definition: string;
  size: number;
  fieldItems: number;
  sharePct: number;
  share: string;
  evidenceStrength: EvidenceStrength;
  confidence: string;
  coherent: boolean;
  splitSuggestion: string;
  mergedFrom: number[];
  quotes: Quote[];
  sourceSplits: SplitRow[];
  starSplits: SplitRow[];
  topSource: SplitRow | null;
  topStarBand: SplitRow | null;
  evidenceFile: string;
  limitation: string;
}

export interface ThemesData {
  generatedAt: string;
  limitation: string;
  fields: FieldMeta[];
  themes: ThemeSummary[];
  total: number;
}

export interface ThemeEvidence extends ThemeSummary {
  generatedAt: string;
  allSplits: Record<string, SplitRow[]>;
  reviewNote: string;
}

export interface Opportunity {
  id: string;
  title: string;
  themeId: string;
  field: string;
  fieldLabel: string;
  themeName: string;
  size: number;
  sharePct: number;
  evidenceStrength: EvidenceStrength;
  why: string;
  action: string;
  quotes: Quote[];
  limitation: string;
}

export interface OpportunitiesData {
  generatedAt: string;
  limitation: string;
  opportunities: Opportunity[];
}

export interface TopicValue {
  value: string;
  count: number;
  share_of_present_pct: number;
  evidence_strength: EvidenceStrength;
  quotes: Quote[];
}

export interface TopValueGroup {
  field: string;
  fieldLabel: string;
  values: TopicValue[];
}

export interface TopTheme {
  theme: string;
  cluster_ids: number[];
  count: number;
  share_of_themed_pct: number;
  evidence_strength: EvidenceStrength;
  quotes: Quote[];
}

export interface TopThemeGroup {
  field: string;
  fieldLabel: string;
  themes: TopTheme[];
}

export interface SegmentRow {
  segment: string;
  n: number;
  share_of_n_total_pct: number;
  evidence_strength: EvidenceStrength;
  status: string;
}

export interface SegmentTable {
  field: string;
  fieldLabel: string;
  title: string;
  rows: SegmentRow[];
}

export interface BiasFacts {
  n: number;
  rated_n: number;
  one_two_star_count: number;
  one_two_star_share_of_rated_pct: number;
  one_two_star_share_of_all_pct: number;
  star_band_counts: Record<string, number>;
  source_type_counts: Record<string, number>;
}

export interface QuestionResult {
  id: string;
  title: string;
  fields: string[];
  nPresent: number;
  nTotal: number;
  evidenceStrength: EvidenceStrength;
  nPresentByField: Record<string, number>;
  narrative: string;
  biasFacts: BiasFacts;
  limitation: string;
  topValues: TopValueGroup[];
  topThemes: TopThemeGroup[];
  segmentTables: SegmentTable[];
  comparisonThreshold: number | null;
  themeRebookComparison: unknown[];
  allThemeRebookCounts: unknown[];
  comparisonNote: string;
}

export interface QuestionsData {
  generatedAt: string;
  limitation: string;
  questions: QuestionResult[];
}

export interface AgreementMetric {
  field: string;
  label: string;
  n: number;
  matches: number;
  agreementPct: number;
  falsePositives: number;
  falseNegatives: number;
}

export interface BiasSourceRow {
  source: string;
  label: string;
  n: number;
  rated: string;
  oneTwoStar: string;
  oneTwoStarPct: string;
  fourFiveNoSignal: string;
  fourFiveNoSignalPct: string;
  notRatedPct: string;
}

export interface ValidationData {
  generatedAt: string;
  title: string;
  intro: string;
  golden: {
    promptVersion: string;
    goldRows: number;
    predictionRows: number;
    joinedRows: number;
    duplicateGoldIdsRemoved: number;
    duplicatePredictionIdsRemoved: number;
  };
  agreementMetrics: AgreementMetric[];
  quoteCheck: {
    checked: number;
    verbatim: number;
    verbatimPct: number;
    notVerbatim: number;
    exampleId: string;
    exampleQuote: string;
  };
  bias: {
    n: number;
    rated: number;
    oneTwoStar: number;
    oneTwoStarPct: number;
    fourFiveStar: number;
    fourFiveNoSignal: number;
    fourFiveNoSignalPct: number;
    notRated: number;
    notRatedPct: number;
    sourceRows: BiasSourceRow[];
  };
  knownFailures: string[];
  corrections: string[];
  limitations: string[];
  limitation: string;
}
