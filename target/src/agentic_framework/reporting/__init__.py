"""reporting — data-driven reports. Every number derives from the metrics JSON.

Closes GAP-06 (no hardcoded prose/numbers) and GAP-07 (no false "interoperability
implemented" claim — the report states only what the data shows).
"""

from .report import load_metrics, generate_text_report, generate_html_report, main

__all__ = ["load_metrics", "generate_text_report", "generate_html_report", "main"]
