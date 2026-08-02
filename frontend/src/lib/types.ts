/**
 * 백엔드 OpenAPI 응답 중 화면이 사용하는 필드를 TypeScript 계약으로 옮긴다.
 * 금액 필드는 표시 전용이며, 이 타입에 계산 getter나 정책 기본값을 넣지 않는다.
 */
export type ScenarioCode =
  | "young_professional"
  | "family_manager"
  | "global_nomad"
  | "active_local";

export type DemoSession = {
  access_token: string;
  token_type: "bearer";
  expires_at: string;
  dataset_version: string;
  user: {
    id: string;
    name: string;
    scenario_code: ScenarioCode;
    scenario_name: string;
    age_band: string;
    gender: string;
    job: string;
    preferences: string[];
    lifestyle_summary: string;
    benefit_capture_rate: number;
    cohort_percentile: number;
    previous_month_spend_krw: number;
    home_location: { lat: number; lng: number };
    owned_cards: string[];
    payment_portfolio: Array<{
      issuer_code: string;
      product_code: string;
      label: string;
      is_kb: boolean;
    }>;
    synthetic: boolean;
    synthetic_activity_enabled: boolean;
    synthetic_dataset_version: string;
    synthetic_bootstrap_complete: boolean;
  };
  first_replay_id: string;
};

export type OriginCard = {
  issuer_code: string;
  issuer_name: string;
  product_code: string | null;
  product_name: string | null;
  display_name: string;
  disclosure_scope: "CUSTOMER_OWNED_TRANSACTION";
  benefits_inferred: false;
  source_url: string | null;
};

export type ReplayListItem = {
  id: string;
  transaction_id: string;
  occurred_at: string;
  merchant_name: string;
  merchant_category: string;
  amount_krw: number;
  actual_reward_krw: number | null;
  issuer_code: string;
  card_product_code: string | null;
  origin_card: OriginCard;
  source_system: string;
  synthetic: boolean;
  comparison_available: boolean;
  top_card_code: string | null;
  top_card_name: string | null;
  missed_benefit_krw: number | null;
  state: string;
  policy_snapshot: string;
};

export type ReplayList = {
  selected_month: string;
  available_months: Array<{
    value: string;
    label: string;
  }>;
  items: ReplayListItem[];
  summary: {
    monthly_missed_benefit_krw: number;
    monthly_captured_benefit_krw: number;
    monthly_potential_benefit_krw: number;
    benefit_capture_rate: number;
    replay_count: number;
    as_of: string;
  };
  briefing: {
    primary_action: NextBestAction;
    actions: NextBestAction[];
    customer_context: {
      scenario_name: string;
      owned_card_count: number;
    };
  };
};

export type NextBestAction = {
  kind:
    | "COMPLETE_PERFORMANCE"
    | "USE_OWNED_CARD"
    | "REVIEW_REPLAY"
    | "FIND_NEARBY";
  eyebrow: string;
  title: string;
  body: string;
  cta_label: string;
  href: string;
  card_code: string | null;
  card_name?: string | null;
  card_image_url?: string | null;
  card_accent?: string | null;
  amount_krw: number | null;
};

export type RuleTrace = {
  rule_id: string;
  label: string;
  outcome: string;
  reason: string;
  raw_benefit_krw: number;
  applied_benefit_krw: number;
  cap_before_krw: number;
  cap_after_krw: number;
};

export type RecommendationSignal = {
  code: string;
  label: string;
  score: number;
  weight: number;
  weighted_points: number;
  evidence: string;
  normalization: string;
};

export type RecommendationIntelligence = {
  score: number;
  grade: string;
  ready_for_application: boolean;
  summary: string;
  signals: RecommendationSignal[];
  algorithm_version: string;
  score_formula: string;
  application_rule: string;
};

export type Candidate = {
  card_code: string;
  card_name: string;
  card_type: "CREDIT" | "CHECK";
  expected_benefit_krw: number;
  actual_reward_krw: number | null;
  missed_benefit_krw: number | null;
  annual_net_benefit_krw: number;
  annual_fee_krw: number;
  confidence: number;
  policy_version: string;
  source_url: string;
  traces: RuleTrace[];
  reason_codes: string[];
  accent: string;
  tags: string[];
  intelligence: RecommendationIntelligence;
};

export type ReplayDetail = {
  id: string;
  transaction: {
    id: string;
    approval_id: string;
    occurred_at: string;
    merchant_name: string;
    merchant_category: string;
    amount_krw: number;
    actual_reward_krw: number | null;
    issuer_code: string;
    card_product_code: string | null;
    origin_card: OriginCard;
    state: string;
  };
  comparison_available: boolean;
  policy_snapshot: string;
  input_hash: string;
  output_hash: string;
  candidates: Candidate[];
  calculation_notice: string;
};

export type NavigatorData = {
  as_of: string;
  cards: Array<{
    card_code: string;
    card_name: string;
    previous_month_spend_krw: number;
    current_month_spend_krw: number;
    next_tier_spend_krw: number | null;
    remaining_to_tier_krw: number;
    performance_met: boolean;
    capture_rate: number;
    has_performance_tiers: boolean;
    all_tiers_met: boolean;
    highest_tier_spend_krw: number;
    tier_progress_percent: number;
    current_benefit_tier_spend_krw: number;
    current_benefit_labels: string[];
    projected_tier_spend_krw: number;
    projected_benefit_labels: string[];
    next_tier_benefit_labels: string[];
    performance_tiers: Array<{
      threshold_krw: number;
      benefit_rule_ids: string[];
      benefit_labels: string[];
      unlocked_benefit_labels: string[];
      current_benefit_achieved: boolean;
      next_month_status: "ACHIEVED" | "NEXT" | "LOCKED";
    }>;
    accent: string;
    image_url: string | null;
    meters: Array<{
      rule_id: string;
      label: string;
      used_krw: number;
      cap_krw: number;
      minimum_previous_spend_krw: number;
      available_this_month: boolean;
    }>;
  }>;
  guidance: NextBestAction;
};

export type MerchantPlace = {
  id: string;
  name: string;
  category: string;
  merchant_category: string;
  lat: number;
  lng: number;
  distance_m: number | null;
  recommended_card: string;
  card_code: string;
  card_image_url: string | null;
  estimated_benefit_krw: number;
  benefit_name: string;
  reason: string;
  source?: string;
};

export type CardSummary = {
  code: string;
  official_product_code: string | null;
  name: string;
  card_type: "CREDIT" | "CHECK";
  annual_fee_krw: number | null;
  description: string;
  accent: string;
  tags: string[];
  search_terms: string[];
  policy_version: string | null;
  source_url: string;
  application_url: string;
  source_checked_at: string;
  source_sha256: string | null;
  image_url: string | null;
  calculation_ready: boolean;
  recommendation_eligible: boolean;
};

export type PortfolioPlan = {
  card_codes: string[];
  total_benefit_krw: number;
  allocation: Array<{
    card_code: string;
    transaction_count: number;
    benefit_krw: number;
    categories: Record<string, { transaction_count: number; benefit_krw: number }>;
  }>;
};

export type OwnedPortfolioData = {
  period: "CURRENT_MONTH";
  transaction_count: number;
  assumptions: string[];
  current_usage: { total_benefit_krw: number };
  single_card: PortfolioPlan[];
  main_sub: PortfolioPlan[];
  best_plan: PortfolioPlan | null;
  recommendation: {
    kind: "KEEP_CURRENT" | "OPTIMIZE_OWNED_CARDS";
    additional_benefit_krw: number;
    reason: string;
  };
};

export type KbCardOption = {
  card_code: string;
  total_benefit_krw: number;
  additional_benefit_krw: number;
  moved_transaction_count?: number;
  moved_categories?: Array<{
    category: string;
    transaction_count: number;
    amount_krw: number;
    additional_benefit_krw: number;
  }>;
  replaces_card?: {
    issuer_code: string;
    card_product_code: string | null;
    display_name: string;
    transaction_count: number;
    amount_krw: number;
  } | null;
  periods: Array<{
    period: string;
    transaction_count: number;
    replacement_benefit_krw: number;
    add_on_benefit_krw: number;
  }>;
};

export type KbCardOptionsData = {
  requested_months: number;
  available_periods: string[];
  transaction_count: number;
  current_usage: { total_benefit_krw: number };
  primary_used_card: {
    issuer_code: string;
    card_product_code: string | null;
    display_name: string;
    transaction_count: number;
    amount_krw: number;
    categories: Array<{
      category: string;
      transaction_count: number;
      amount_krw: number;
    }>;
  } | null;
  assumptions: string[];
  limitations: string[];
  replacement_top5: KbCardOption[];
  add_on_top5: KbCardOption[];
};
