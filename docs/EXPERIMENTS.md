# Experiments & Innovation — Drone Security Analyst

All experiments were executed reproducibly using `scripts/run_experiments.py` against the actual `FrameProcessingPipeline` and `SecurityRuleEngine`.

## Experiment 1: Multi-Frame Event Correlation Compression
- **Setup**: Executed `full_day_patrol` (12 sequential frames across 6 zones).
- **Measured Result**: 12 raw frame observations compressed into **7 correlated events** (41.7% reduction in operator review items) while preserving all supporting `frame_id` links, and generated **4 distinct alerts** (`RULE_RESTRICTED_AREA_ENTRY`, `RULE_REPEATED_VEHICLE_ENTRY`, `RULE_NIGHTTIME_LOITERING`, `RULE_NIGHTTIME_BOUNDARY_ACTIVITY`).
- **Takeaway**: Grouping consecutive frames of the same tracked entity prevents alert fatigue from frame-by-frame notifications while maintaining full frame-level auditability.

## Experiment 2: Nighttime Loitering Threshold Sensitivity
- **Setup**: Executed `nighttime_intrusion` (4 frames; person loiters at `Main Gate` for 360 seconds = 6 minutes) across three `min_duration_seconds` thresholds: `180s`, `300s`, `420s`.
- **Measured Results**:
  - `180s`: **3 alerts** (triggers `RULE_NIGHTTIME_LOITERING`, `RULE_NIGHTTIME_BOUNDARY_ACTIVITY`, `RULE_RESTRICTED_AREA_ENTRY`).
  - `300s`: **3 alerts** (triggers all 3 rules; matches 5-minute security policy).
  - `420s`: **2 alerts** (`RULE_NIGHTTIME_LOITERING` is **not** triggered because 360s < 420s).
- **False-Positive vs. False-Negative Trade-off**: Lowering the threshold (`180s`) increases sensitivity to brief stops (higher false-positive risk for delivery drivers or guards), whereas raising it (`420s`) introduces false negatives for 5–6 minute loitering incidents. `300s` balances operational security with low noise.

## Experiment 3: Missing Telemetry Resilience
- **Setup**: Executed `incomplete_telemetry_edge` (3 frames, with `E002` omitting telemetry).
- **Measured Result**: `frames=3`, `events=2`, `alerts=0`, `incomplete_frames=1`. Frame `E002` was processed and indexed with `context_status="incomplete_context"` rather than failing ingestion or fabricating GPS coordinates.

## Experiment 4: Deterministic Rule Engine vs. AI-Assisted Interpretation
- **Design Comparison**:
  - **Deterministic Rule Engine**: Evaluates `alert_rules` with exact numeric thresholds and timestamps, guaranteeing 100% reproducible, explainable `reason` strings and duplicate suppression.
  - **AI-Assisted Layer**: Handles natural-language perception fallback/enhancement and tool-grounded operator Q&A, never overriding deterministic security rules.
