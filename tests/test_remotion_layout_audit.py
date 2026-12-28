"""Unit tests for the Remotion static layout & SVG text-overflow auditor."""
from __future__ import annotations

from pathlib import Path

from core.config import ROOT
from core.remotion_layout_audit import (
    audit_remotion_tsx_directory,
    audit_remotion_tsx_file,
    estimate_text_width_px,
)


def test_estimate_text_width_distinguishes_cjk_and_ascii():
    cjk_w = estimate_text_width_px("理性警戒區（繞過）", 36)
    ascii_w = estimate_text_width_px("Hello1234", 36)
    assert cjk_w > 320  # 9 fullwidth chars * 36 * 1.06 ~= 343px
    assert ascii_w < cjk_w


def test_catches_fixed_width_svg_rect_text_overflow(tmp_path: Path):
    bad_tsx = tmp_path / "BadOverlay.tsx"
    bad_tsx.write_text(
        """
        export const Bad = () => (
          <svg width="1920" height="1080" viewBox="0 0 1920 1080">
            <rect x="810" y="560" width="300" height="84" rx="18" fill="#000" />
            <text x="960" y="614" textAnchor="middle" fontSize="36">理性警戒區（繞過）</text>
          </svg>
        );
        """,
        encoding="utf-8",
    )
    findings = audit_remotion_tsx_file(bad_tsx)
    fails = [f for f in findings if f["severity"] == "fail"]
    assert len(fails) == 1
    assert fails[0]["kind"] == "svg_text_overflow"
    assert "理性警戒區（繞過）" in fails[0]["message"]


def test_auto_sizing_html_pill_passes_cleanly(tmp_path: Path):
    good_tsx = tmp_path / "GoodOverlay.tsx"
    good_tsx.write_text(
        """
        export const Good = () => (
          <div style={{ display: "inline-flex", padding: "16px 32px", borderRadius: 18 }}>
            <span style={{ fontSize: 36, whiteSpace: "nowrap" }}>理性警戒區（繞過）</span>
          </div>
        );
        """,
        encoding="utf-8",
    )
    findings = audit_remotion_tsx_file(good_tsx)
    assert findings == []


def test_haircut_sleep_composition_has_zero_fail_overflows():
    target = ROOT / "remotion-video" / "src" / "haircut-sleep"
    if not target.exists():
        return
    res = audit_remotion_tsx_directory(target)
    assert res["passed"], f"Found Remotion overflow failures: {res['findings']}"
