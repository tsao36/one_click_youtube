"""Static layout and SVG text-overflow auditor for Remotion TSX compositions.

Prevents clipped or overflowing CJK/English labels inside fixed-width `<svg><rect>`
boxes and `whiteSpace: "nowrap"` containers before launching expensive 1080p renders.

CLI usage:
    python -m core.remotion_layout_audit remotion-video/src/haircut-sleep
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_SVG_BLOCK_RE = re.compile(r"<svg\b[^>]*>(.*?)</svg>", re.S)
_RECT_RE = re.compile(r"<rect\b([^>]*)/?>", re.S)
_TEXT_RE = re.compile(r"<text\b([^>]*)>(.*?)</text>", re.S)
_ATTR_NUM_RE = r'{attr}\s*=\s*(?:["\']([\d.]+)["\']|\{{\s*([\d.]+)\s*\}})'
_CSS_WIDTH_RE = re.compile(r"width\s*:\s*(\d+(?:\.\d+)?)")
_CSS_FONTSIZE_RE = re.compile(r"fontSize\s*:\s*(\d+(?:\.\d+)?)")
_NOWRAP_RE = re.compile(r'whiteSpace\s*:\s*["\']nowrap["\']')
_DIV_LEAF_RE = re.compile(
    r"<(div|span)\b[^>]*style=\{\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}\}[^>]*>\s*([^<>{}]+?)\s*</\1>",
    re.S,
)


def _is_fullwidth_char(ch: str) -> bool:
    code = ord(ch)
    return (
        0x3000 <= code <= 0x303F  # CJK symbols & punctuation
        or 0x3400 <= code <= 0x4DBF  # CJK Extension A
        or 0x4E00 <= code <= 0x9FFF  # CJK Unified Ideographs
        or 0xF900 <= code <= 0xFAFF  # CJK Compatibility Ideographs
        or 0xFF00 <= code <= 0xFFEF  # Halfwidth & Fullwidth Forms
    )


def _has_cjk(text: str) -> bool:
    return any(_is_fullwidth_char(ch) for ch in text)


def estimate_text_width_px(text: str, font_size: float) -> float:
    """Conservatively estimate rendered pixel width for CJK/ASCII mixed text."""
    total = 0.0
    for ch in text:
        if ch.isspace():
            total += 0.30 * font_size
        elif _is_fullwidth_char(ch):
            total += 1.06 * font_size
        else:
            total += 0.62 * font_size
    return total


def _extract_num_attr(attrs: str, name: str) -> float | None:
    m = re.search(_ATTR_NUM_RE.format(attr=re.escape(name)), attrs)
    if not m:
        return None
    raw = m.group(1) or m.group(2)
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _line_of_offset(content: str, offset: int) -> int:
    return content.count("\n", 0, offset) + 1


def _rect_contains_text(rect: dict[str, float], tx: float, ty: float) -> bool:
    rx = rect["x"]
    ry = rect["y"]
    rw = rect["width"]
    rh = rect["height"]
    # Allow generous vertical margin for SVG baseline offset
    return (rx - 40 <= tx <= rx + rw + 40) and (ry - 20 <= ty <= ry + rh + 40)


def audit_remotion_tsx_file(path: Path) -> list[dict[str, Any]]:
    """Audit a single Remotion TSX file for SVG and fixed-width CSS text overflows."""
    findings: list[dict[str, Any]] = []
    content = path.read_text(encoding="utf-8", errors="replace")

    # 1. Inspect <svg>...</svg> blocks for <rect> + <text> pairs
    for svg_m in _SVG_BLOCK_RE.finditer(content):
        svg_body = svg_m.group(1)
        svg_base = svg_m.start()

        rects: list[dict[str, float]] = []
        for rm in _RECT_RE.finditer(svg_body):
            ra = rm.group(1)
            rw = _extract_num_attr(ra, "width")
            if rw is None or rw <= 0:
                continue
            rects.append({
                "x": _extract_num_attr(ra, "x") or 0.0,
                "y": _extract_num_attr(ra, "y") or 0.0,
                "width": rw,
                "height": _extract_num_attr(ra, "height") or 0.0,
            })

        if not rects:
            continue

        for tm in _TEXT_RE.finditer(svg_body):
            ta = tm.group(1)
            raw_text = tm.group(2).strip()
            # Skip pure JSX expressions like {n.label}
            if not raw_text or ("{" in raw_text and "}" in raw_text):
                continue
            font_size = _extract_num_attr(ta, "fontSize") or 16.0
            tx = _extract_num_attr(ta, "x")
            ty = _extract_num_attr(ta, "y")
            if tx is None or ty is None:
                continue

            # Find closest enclosing <rect>
            matching = [r for r in rects if _rect_contains_text(r, tx, ty)]
            if not matching:
                continue
            rect = min(matching, key=lambda r: r["width"] * max(1.0, r["height"]))
            est_w = estimate_text_width_px(raw_text, font_size)
            rw = rect["width"]
            line = _line_of_offset(content, svg_base + tm.start())

            if est_w + 20 > rw:
                findings.append({
                    "file": str(path),
                    "line": line,
                    "severity": "fail",
                    "kind": "svg_text_overflow",
                    "text": raw_text,
                    "font_size": font_size,
                    "estimated_width": round(est_w, 1),
                    "container_width": rw,
                    "message": (
                        f'SVG text overflow: "{raw_text}" estimated {est_w:.0f}px '
                        f"(fontSize={font_size:.0f}px) exceeds rect width={rw:.0f}px; "
                        "replace SVG <rect>+<text> with an auto-sizing HTML <div> pill."
                    ),
                })
            elif _has_cjk(raw_text) and (rw - est_w) < 36:
                findings.append({
                    "file": str(path),
                    "line": line,
                    "severity": "warning",
                    "kind": "svg_cjk_tight_margin",
                    "text": raw_text,
                    "font_size": font_size,
                    "estimated_width": round(est_w, 1),
                    "container_width": rw,
                    "message": (
                        f'SVG CJK label "{raw_text}" has tight margin inside rect width={rw:.0f}px '
                        f"(estimated {est_w:.0f}px); consider using an auto-sizing HTML <div> pill."
                    ),
                })

    # 2. Inspect fixed-width CSS containers with whiteSpace: "nowrap" and literal leaf text
    for dm in _DIV_LEAF_RE.finditer(content):
        style_str = dm.group(2)
        leaf_text = dm.group(3).strip()
        if not leaf_text or not _NOWRAP_RE.search(style_str):
            continue
        wm = _CSS_WIDTH_RE.search(style_str)
        fm = _CSS_FONTSIZE_RE.search(style_str)
        if not wm or not fm:
            continue
        cw = float(wm.group(1))
        fs = float(fm.group(1))
        est_w = estimate_text_width_px(leaf_text, fs)
        if est_w + 24 > cw:
            findings.append({
                "file": str(path),
                "line": _line_of_offset(content, dm.start()),
                "severity": "warning",
                "kind": "css_nowrap_overflow",
                "text": leaf_text,
                "font_size": fs,
                "estimated_width": round(est_w, 1),
                "container_width": cw,
                "message": (
                    f'CSS nowrap text "{leaf_text}" estimated {est_w:.0f}px '
                    f"(fontSize={fs:.0f}px) is tight/overflowing container width={cw:.0f}px."
                ),
            })

    return findings


def audit_remotion_tsx_directory(src_dir: Path) -> dict[str, Any]:
    """Audit all TSX files under a Remotion composition directory."""
    src_path = Path(src_dir)
    if not src_path.exists():
        raise FileNotFoundError(f"Remotion source directory not found: {src_path}")

    tsx_files = sorted(src_path.rglob("*.tsx"))
    all_findings: list[dict[str, Any]] = []
    for f in tsx_files:
        all_findings.extend(audit_remotion_tsx_file(f))

    fails = [x for x in all_findings if x["severity"] == "fail"]
    warnings = [x for x in all_findings if x["severity"] == "warning"]
    return {
        "directory": str(src_path),
        "files_scanned": len(tsx_files),
        "passed": len(fails) == 0,
        "fail_count": len(fails),
        "warning_count": len(warnings),
        "findings": all_findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Remotion TSX files for SVG/CSS text overflows.")
    parser.add_argument("target", help="Remotion TSX file or directory to scan")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if target.is_file():
        findings = audit_remotion_tsx_file(target)
        fails = [x for x in findings if x["severity"] == "fail"]
        warnings = [x for x in findings if x["severity"] == "warning"]
        result = {
            "directory": str(target),
            "files_scanned": 1,
            "passed": len(fails) == 0,
            "fail_count": len(fails),
            "warning_count": len(warnings),
            "findings": findings,
        }
    else:
        result = audit_remotion_tsx_directory(target)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if result["passed"] else "FAIL"
        print(
            f"[{status}] Scanned {result['files_scanned']} TSX file(s) in {result['directory']} "
            f"(fails={result['fail_count']}, warnings={result['warning_count']})"
        )
        for item in result["findings"]:
            rel = Path(item["file"]).name
            print(f"  [{item['severity'].upper():7s}] {rel}:{item['line']} — {item['message']}")

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
