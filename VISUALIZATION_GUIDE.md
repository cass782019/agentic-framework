# Visualization Organization Guide

## Overview
The evaluation results are presented through four complementary visualization suites, organized to eliminate duplication and provide comprehensive analysis from different perspectives.

---

## 📊 Chart Organization

### Dashboard (9 subplots) - `dashboard.png`
**Comprehensive Overview** - All essential metrics at a glance

| Chart | Shows | Purpose |
|-------|-------|---------|
| 1. Execution Time | Baseline vs Framework times (ms) | Performance comparison |
| 2. Latency Overhead % | Overhead percentage by scenario | Overhead assessment |
| 3. Trace Completeness | % of events captured | Coverage quality |
| 4. Trace Structure | Nodes and Edges count | Graph complexity |
| 5. Debugging Steps | Baseline vs Framework steps needed | Efficiency gain |
| 6. Debugging Improvement % | Speed improvement percentage | Benefit quantification |
| 7. Steps Captured | Baseline vs Framework steps executed | Execution detail |
| 8. Absolute Overhead | Overhead in milliseconds | Concrete overhead |
| 9. Summary Metrics | Key averages and assessment | Quick reference |

---

### Performance Comparison (4 subplots) - `performance_comparison.png`
**Cost-Benefit Analysis** - Deep dive into overhead and efficiency trade-offs

| Chart | Shows | Purpose | New/Unique |
|-------|-------|---------|-----------|
| 1. Baseline Impact | Baseline time vs overhead % overlay | Overhead relative to baseline | ✓ Unique |
| 2. Steps Impact | Scatter plot of steps vs overhead | Overhead correlation with complexity | ✓ Unique |
| 3. Efficiency Ratio | Debugging benefit per unit overhead | Cost-benefit metric | ✓ Unique |
| 4. Cost-Benefit | Overhead % vs Debugging benefit % | Overall trade-off analysis | ✓ Unique |

**Removed from original:** Execution Time (duplicate), Traceability metrics (duplicate), Debugging Efficiency (duplicate)

---

### Trace Analysis (4 subplots) - `trace_analysis.png`
**Advanced Trace Metrics** - Trace quality and structure analysis

| Chart | Shows | Purpose | New/Unique |
|-------|-------|---------|-----------|
| 1. Granularity | Nodes per Step ratio | Trace detail level | ✓ Unique |
| 2. Graph Density | Edge density metric (0-1 scale) | Trace connectivity | ✓ Unique |
| 3. Steps Captured | Baseline vs Framework steps | Execution completeness | Enhanced |
| 4. Complexity Index | Combined metric: (Nodes+Edges)/Steps | Overall trace complexity | ✓ Unique |

**Removed from original:** Nodes vs Edges (duplicate), Trace Completeness % (duplicate), Events Per Scenario (too similar)

---

### Overhead Analysis (4 subplots) - `overhead_analysis.png`
**Detailed Overhead Breakdown** - Comprehensive overhead assessment

| Chart | Shows | Purpose | New/Unique |
|-------|-------|---------|-----------|
| 1. % Overhead by Scenario | Percentage overhead (horizontal) | Scenario-level assessment | Enhanced |
| 2. Absolute Overhead by Scenario | Milliseconds overhead (horizontal) | Concrete impact | Enhanced |
| 3. Overhead as % of Baseline | Overhead relative to baseline time | Normalized comparison | ✓ Unique |
| 4. Cumulative Overhead | Running total across scenarios | Accumulated impact | ✓ Unique |

**Removed from original:** Overhead Distribution (redundant %), Overhead per Test (similar to chart 2), Overhead Percentage Comparison (similar to chart 1), Time Comparison (duplicate of dashboard)

---

## 🎯 Key Insights by Chart Type

### Unique to Performance Comparison
- **Efficiency Ratio**: Shows debugging benefit per unit overhead (cost-benefit sweet spot)
- **Steps Impact**: Reveals how complexity (number of steps) affects overhead
- **Cost-Benefit Trade-off**: Clear visualization of the value proposition

### Unique to Trace Analysis
- **Granularity**: Measures events captured per execution step
- **Graph Density**: Shows how interconnected trace nodes are
- **Complexity Index**: Combined metric for overall trace sophistication

### Unique to Overhead Analysis
- **Cumulative Impact**: How overhead compounds across scenarios
- **Overhead as % of Baseline**: Normalized view of performance impact

---

## 📈 Workflow for Result Analysis

1. **Start with Dashboard** → Get overall picture of all metrics
2. **Review Performance Comparison** → Understand cost-benefit ratio
3. **Study Trace Analysis** → Assess trace quality and granularity
4. **Examine Overhead Analysis** → Deep dive into performance impact

---

## 🚫 Eliminated Duplications

| Metric | Was In | Removed From | Reason |
|--------|--------|--------------|--------|
| Execution Time | Dashboard, Performance, Overhead | Performance, Overhead | Kept only in Dashboard |
| Trace Completeness % | Dashboard, Trace Analysis | Trace Analysis | Kept only in Dashboard |
| Nodes & Edges | Dashboard, Trace Analysis | Trace Analysis | Kept only in Dashboard |
| Debugging Efficiency | Dashboard, Performance | Performance | Kept only in Dashboard |
| Debugging Improvement % | Dashboard, Performance | Performance | Kept only in Dashboard |
| Overhead % | Dashboard, Performance, Overhead | Simplified in Performance | Dashboard shows simple %, others show deeper analysis |
| Overhead (ms) | Dashboard, Overhead | Simplified in Overhead | Dashboard shows simple ms, Overhead shows detailed breakdown |

---

## 📊 File Sizes
- **dashboard.png**: 703 KB (comprehensive 9-chart overview)
- **performance_comparison.png**: 530 KB (cost-benefit analysis)
- **trace_analysis.png**: 332 KB (trace quality metrics)
- **overhead_analysis.png**: 452 KB (detailed overhead breakdown)
- **Total**: ~2.0 MB

---

## 🔍 Chart Interpretation Tips

### Dashboard
- All metrics should be green (✓) or favorable for production readiness
- Summary box provides quick go/no-go assessment

### Performance Comparison
- **Efficiency Ratio > 100x**: Exceptional value (debugging benefit far exceeds overhead)
- **Steps Impact**: Upward trend = overhead increases with complexity
- **Cost-Benefit**: Points in upper-left quadrant = low overhead, high benefit

### Trace Analysis
- **Granularity**: Higher ratio = more events captured per step
- **Density**: Lower density = sparse, tree-like traces; Higher = highly interconnected
- **Complexity Index**: Use to compare overall trace sophistication

### Overhead Analysis
- **% Overhead**: Green bars (<0.5%) = excellent, Yellow (0.5-1%) = acceptable, Red (>1%) = concerning
- **Cumulative**: Shows total impact if all scenarios run sequentially
- **% of Baseline**: Normalizes overhead relative to baseline performance

---

## 📝 Generation & Updates

Run visualization generation:
```bash
python visualize_results.py
```

This will regenerate all four PNG files using metrics from `results/metrics_summary.json`.

All charts are configured to automatically use the latest metrics data without modification.

