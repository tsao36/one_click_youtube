"""Ken Burns camera motion for still images, rendered with FFmpeg zoompan."""
from __future__ import annotations

import math
import random
import re
import unicodedata
from pathlib import Path

from rendering.ffmpeg_utils import duration, run_ffmpeg

MOTIONS = ["slow_zoom_in", "slow_zoom_out", "pan_left", "pan_right", "pan_up", "pan_down", "push_in", "pull_out", "static"]
_WEIGHTS = {"slow_zoom_in": 3, "slow_zoom_out": 2.5, "pan_left": 2, "pan_right": 2, "pan_up": 1,
            "pan_down": 1, "push_in": 1.5, "pull_out": 1.2, "static": 0.3}


def choose_motions(n: int, seed: int = 0, hints: list[str | None] | None = None) -> list[str]:
    """Pick varied motions: never the same as the previous scene, avoid repeating within 3 scenes."""
    rnd = random.Random(seed)
    out: list[str] = []
    for i in range(n):
        hint = hints[i] if hints and i < len(hints) else None
        recent = out[-3:]
        if hint in MOTIONS and (not out or hint != out[-1]):
            out.append(hint)
            continue
        cands = [m for m in MOTIONS if m not in recent] or MOTIONS
        weights = [_WEIGHTS[m] for m in cands]
        out.append(rnd.choices(cands, weights=weights, k=1)[0])
    return out


def zoompan_expr(motion: str, frames: int, zoom: float, frame_offset: int = 0,
                 total_frames: int | None = None) -> tuple[str, str, str]:
    """Return (z, x, y) zoompan expressions. Motion is eased (smoothstep) and subtle."""
    n1 = max(1, (total_frames or frames) - 1)
    p = f"(on/{n1})" if total_frames is None else f"min(1,(on+{max(0, frame_offset)})/{n1})"
    s = f"({p}*{p}*(3-2*{p}))"
    zc = "iw/2-(iw/zoom/2)"
    yc = "ih/2-(ih/zoom/2)"
    dz = zoom - 1.0
    if motion == "slow_zoom_in":
        return f"1+{dz:.4f}*{s}", zc, yc
    if motion == "slow_zoom_out":
        return f"{zoom:.4f}-{dz:.4f}*{s}", zc, yc
    if motion == "push_in":
        zz = dz + 0.04
        return f"1+{zz:.4f}*{s}", zc, "(ih-ih/zoom)*0.42"
    if motion == "pull_out":
        zz = dz + 0.04
        return f"{1 + zz:.4f}-{zz:.4f}*{s}", zc, "(ih-ih/zoom)*0.42"
    zp = f"{max(1.06, zoom - 0.02):.4f}"
    if motion == "pan_left":
        return zp, f"(iw-iw/zoom)*(1-{s})", yc
    if motion == "pan_right":
        return zp, f"(iw-iw/zoom)*{s}", yc
    if motion == "pan_up":
        return zp, zc, f"(ih-ih/zoom)*(1-{s})"
    if motion == "pan_down":
        return zp, zc, f"(ih-ih/zoom)*{s}"
    return "1", "0", "0"  # static


def render_ken_burns(image: Path, output: Path, seconds: float, motion: str, width: int, height: int,
                     fps: int, zoom: float = 1.08, oversample: int = 2, encoder_args: list[str] | None = None,
                     frame_offset: int = 0, total_frames: int | None = None) -> None:
    frames = max(2, math.ceil(seconds * fps) + 1)
    ow, oh = width * oversample, height * oversample
    z, x, y = zoompan_expr(motion, frames, zoom, frame_offset=frame_offset, total_frames=total_frames)
    
    # Detect if image is 9:16 or 16:9 and adjust orientation framing automatically
    is_mismatched = False
    try:
        from core.image_utils import detect_image_orientation
        det = detect_image_orientation(image)
        is_mismatched = (det["is_portrait"] != (height > width))
    except Exception:
        is_mismatched = False

    if is_mismatched:
        vf = (f"split[fg][bg];[bg]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},gblur=sigma=30[bg_blur];"
              f"[fg]scale={ow}:{oh}:force_original_aspect_ratio=decrease[fg_scaled];"
              f"[bg_blur][fg_scaled]overlay=(W-w)/2:(H-h)/2,"
              f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={width}x{height}:fps={fps},"
              f"setsar=1,format=yuv420p")
    else:
        vf = (f"scale={ow}:{oh}:force_original_aspect_ratio=increase:flags=lanczos,crop={ow}:{oh},"
              f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={width}x{height}:fps={fps},"
              f"setsar=1,format=yuv420p")
    enc = encoder_args or ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", "4", "-pix_fmt", "yuv420p"]
    output.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(["-threads", "4", "-filter_threads", "4", "-i", str(image), "-vf", vf, "-frames:v", str(frames), "-r", str(fps), *enc, "-an", str(output)])


def render_video_clip(src: Path, output: Path, seconds: float, width: int, height: int, fps: int,
                      src_duration: float, encoder_args: list[str] | None = None) -> None:
    """Conform an AI-generated clip to the slot: scale/crop, gentle slow-down (<=1.5x), then hold last frame."""
    frames = max(2, math.ceil(seconds * fps) + 1)
    slow = 1.0
    if src_duration < seconds:
        slow = min(1.5, seconds / max(0.1, src_duration))
    hold = max(0.0, seconds - src_duration * slow) + 0.5
    vf = (f"setpts={slow:.4f}*PTS,fps={fps},scale={width}:{height}:force_original_aspect_ratio=increase,"
          f"crop={width}:{height},tpad=stop_mode=clone:stop_duration={hold:.3f},setsar=1,format=yuv420p")
    enc = encoder_args or ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", "4", "-pix_fmt", "yuv420p"]
    run_ffmpeg(["-threads", "4", "-i", str(src), "-vf", vf, "-frames:v", str(frames), "-r", str(fps), *enc, "-an", str(output)])


def render_talking_avatar_clip(
    src: Path,
    output: Path,
    seconds: float,
    lead_in: float,
    width: int,
    height: int,
    fps: int,
    encoder_args: list[str] | None = None,
    speech_duration: float | None = None,
) -> None:
    """Conform a lip-synced talking avatar clip: EXACT 1.0x playback speed, lead_in start padding, resting tail hold.

    Talking avatar clips are generated to strictly synchronize with narration audio.
    They start with lead_in padding (mouth closed) to align with audio onset.
    After speech finishes (speech_duration), the clip holds its resting closed-mouth frame via tpad stop_mode=clone
    so the avatar never moves its mouth when there is no sound or during slot transitions.
    """
    frames = max(2, math.ceil(seconds * fps) + 1)
    lead_s = max(0.0, float(lead_in))
    src_dur = duration(src)

    # If speech duration is known, cap talking footage at speech end so the avatar
    # never continues moving its mouth when sound has ended.
    play_dur = min(src_dur, float(speech_duration) + 0.05) if speech_duration and speech_duration > 0 else src_dur
    tail_hold = max(0.0, seconds - (lead_s + play_dur)) + 0.5

    pad_filters = []
    if lead_s > 0.005:
        pad_filters.append(f"tpad=start_mode=clone:start_duration={lead_s:.4f}")
    if tail_hold > 0.005:
        pad_filters.append(f"tpad=stop_mode=clone:stop_duration={tail_hold:.4f}")
    pad_str = ("," + ",".join(pad_filters)) if pad_filters else ""

    vf = (
        f"settb=AVTB,setpts=PTS-STARTPTS,fps={fps},"
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height}"
        f"{pad_str},setsar=1,format=yuv420p"
    )
    enc = encoder_args or ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", "4", "-pix_fmt", "yuv420p"]
    in_args = ["-t", f"{play_dur:.4f}", "-i", str(src)] if play_dur < src_dur - 0.05 else ["-i", str(src)]
    run_ffmpeg(["-threads", "4", *in_args, "-vf", vf, "-frames:v", str(frames), "-r", str(fps), *enc, "-an", str(output)])


def _best_chinese_font_file() -> str:
    """Pick best font supporting Chinese and English on Windows for FFmpeg drawtext."""
    for cand in ["C:/Windows/Fonts/msjhbd.ttc", "C:/Windows/Fonts/msjh.ttc", "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/segoeuib.ttf"]:
        if Path(cand).exists():
            return cand.replace("\\", "/").replace(":", "\\:").replace(" ", "\\ ")
    return "C\\:/Windows/Fonts/segoeuib.ttf"


def render_title_card(text_file: Path, output: Path, seconds: float, width: int, height: int, fps: int,
                      background: Path | None = None, encoder_args: list[str] | None = None) -> None:
    """Title card: optional darkened background image + centered text (text read from a file)."""
    frames = max(2, math.ceil(seconds * fps) + 1)
    font = _best_chinese_font_file()
    tf = str(text_file).replace("\\", "/").replace(":", "\\:")
    draw = (f"drawtext=fontfile='{font}':textfile='{tf}':fontcolor=white:fontsize={height // 12}:"
            f"x=(w-text_w)/2:y=(h-text_h)/2:shadowcolor=black@0.6:shadowx=3:shadowy=3,"
            f"fade=t=in:st=0:d=0.6")
    enc = encoder_args or ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p"]
    if background and background.exists():
        vf = (f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
              f"loop=-1:1:0,eq=brightness=-0.25:saturation=0.8,gblur=sigma=6,{draw},setsar=1,format=yuv420p")
        run_ffmpeg(["-i", str(background), "-vf", vf, "-frames:v", str(frames), "-r", str(fps), *enc, "-an", str(output)])
    else:
        run_ffmpeg(["-f", "lavfi", "-i", f"color=c=0x101820:s={width}x{height}:r={fps}", "-vf", f"{draw},format=yuv420p",
                    "-frames:v", str(frames), *enc, "-an", str(output)])


def _phase_card_text_width(text: str) -> float:
    width = 0.0
    for char in text:
        if char.isspace():
            width += 0.35
        elif unicodedata.combining(char) or char in ("\u200d", "\ufe0f"):
            continue
        elif unicodedata.east_asian_width(char) in ("W", "F") or ord(char) >= 0x1F300:
            width += 1.0
        else:
            width += 0.58
    return width


def _wrap_phase_card_text(text: str, width: int, font_size: int) -> str:
    """Wrap phase-card text to a safe frame width, preferring pipe-separated clauses."""
    max_units = max(8.0, width * 0.82 / max(1, font_size))

    def wrap_clause(clause: str, line_limit: float) -> list[str]:
        tokens = re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*|.", clause)
        lines: list[str] = []
        current = ""
        for token in tokens:
            if token.isspace() and not current:
                continue
            pieces = list(token) if _phase_card_text_width(token) > line_limit else [token]
            for piece in pieces:
                candidate = current + piece
                if current and _phase_card_text_width(candidate) > line_limit:
                    lines.append(current.rstrip())
                    current = piece.lstrip()
                else:
                    current = candidate
        if current.strip():
            lines.append(current.strip())
        return lines or [""]

    output: list[str] = []
    for paragraph in text.splitlines() or [text]:
        clauses = [c.strip() for c in re.split(r"\s*[|｜]\s*", paragraph) if c.strip()]
        for clause in clauses:
            wrapped = wrap_clause(clause, max_units)
            output.extend(wrapped)
    return "\n".join(output)


def render_phase_turn_card(text: str, output: Path, seconds: float, width: int, height: int, fps: int,
                           encoder_args: list[str] | None = None, background_image: Path | None = None) -> None:
    """Render an interstitial over the upcoming scene's opaque image, with a vivid caption."""
    frames = max(2, math.ceil(seconds * fps) + 1)
    font = _best_chinese_font_file()
        
    text = "".join(char for char in text.strip() if unicodedata.category(char) != "So")

    fs = max(24, height // 14)
    line_spacing = max(8, fs // 4)
    text = _wrap_phase_card_text(text, width, fs)
    while fs > 18 and len(text.splitlines()) * (fs + line_spacing) > height * 0.72:
        fs -= 2
        line_spacing = max(6, fs // 4)
        text = _wrap_phase_card_text(text, width, fs)
    output.parent.mkdir(parents=True, exist_ok=True)
    tf = output.parent / f"{output.stem}_text.txt"
    tf.write_text(text, encoding="utf-8")
    tf_str = str(tf.resolve()).replace("\\", "/").replace(":", "\\:").replace(" ", "\\ ")
    fade_d = 0.35
    alpha_expr = f"if(lt(t,{fade_d}),t/{fade_d},if(gt(t,{seconds - fade_d}),({seconds}-t)/{fade_d},1))"

    # Match the editorial transition-card treatment: keep the full-bleed image
    # visible under a translucent dark veil, then center the high-contrast title.
    # A negative eq brightness crushes shadows to black and makes only the
    # bright center of the image appear to fill the frame.
    veil = "drawbox=x=0:y=0:w=iw:h=ih:color=black@0.38:t=fill"
    draw = (f"{veil},drawbox=x=(iw-240)/2:y=ih*0.34:w=240:h=6:color=0xF5B942:t=fill,"
            f"drawtext=fontfile='{font}':textfile='{tf_str}':fontcolor=white:borderw=4:bordercolor=black:fontsize={fs}:"
            f"line_spacing={line_spacing}:x=(w-text_w)/2:y=(h-text_h)*0.43:fix_bounds=1:alpha='{alpha_expr}'")
            
    enc = encoder_args or ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", "4", "-pix_fmt", "yuv420p"]
    
    if background_image and background_image.is_file():
        source = ["-loop", "1", "-framerate", str(fps), "-i", str(background_image)]
        base = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    else:
        source = ["-f", "lavfi", "-i", f"color=c=black:s={width}x{height}:r={fps}"]
        base = ""
    run_ffmpeg([
        "-threads", "4", *source,
        "-vf", f"{base}{',' if base else ''}{draw},format=yuv420p",
        "-frames:v", str(frames),
        "-r", str(fps),
        *enc, "-an", str(output)
    ])


def _hex_to_rgb_tuple(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.lstrip("#")
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def _wrap_pillow_lines(draw, text: str, font, max_width: int) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*|.", text)
    lines: list[str] = []
    current = ""
    for token in tokens:
        if token.isspace() and not current:
            continue
        candidate = current + token
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if current and (bbox[2] - bbox[0]) > max_width:
            lines.append(current.rstrip())
            current = token.lstrip()
        else:
            current = candidate
    if current.strip():
        lines.append(current.strip())
    return lines or [text]


def _load_pil_font(font_path: Path | None, size: int):
    from PIL import ImageFont
    if font_path is not None:
        try:
            return ImageFont.truetype(str(font_path), size)
        except OSError:
            pass
    for fb in (Path(r"C:\Windows\Fonts\msjhbd.ttc"), Path(r"C:\Windows\Fonts\arialbd.ttf")):
        if fb.is_file():
            try:
                return ImageFont.truetype(str(fb), size)
            except OSError:
                continue
    return ImageFont.load_default()


def _draw_rounded_card_shadow(
    canvas: "Image.Image",
    box: tuple[int, int, int, int],
    radius: int,
    offset: tuple[int, int] = (0, 6),
    alpha: int = 85,
) -> None:
    from PIL import Image, ImageDraw, ImageFilter

    x0, y0, x1, y1 = box
    ox, oy = offset
    pad = max(8, radius)
    sw = max(1, (x1 - x0) + pad * 2)
    sh = max(1, (y1 - y0) + pad * 2)
    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((pad, pad, sw - pad, sh - pad), radius=radius, fill=(10, 28, 28, alpha))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=max(3, radius // 3)))
    canvas.alpha_composite(shadow, (x0 - pad + ox, y0 - pad + oy))


def _draw_recommended_video_card(
    canvas: "Image.Image",
    box: tuple[int, int, int, int],
    rec_info: dict | None,
    font_path: Path | None,
    accent_rgb: tuple[int, int, int],
    highlight: bool = False,
) -> None:
    """Draw a rich, non-empty Recommended Video card over the bottom-left End Screen zone."""
    from PIL import Image, ImageDraw, ImageOps

    x0, y0, x1, y1 = box
    cw = max(16, x1 - x0)
    ch = max(16, y1 - y0)
    radius = max(8, int(round(cw * 0.055)))

    _draw_rounded_card_shadow(canvas, box, radius=radius, offset=(0, max(3, int(ch * 0.03))), alpha=95)

    # Clean non-overlapping layout: thumbnail fills top 72%, solid dark caption bar holds bottom 28%
    rec_title = str((rec_info or {}).get("title") or "精選推薦影片").strip()
    thumb_h = max(12, int(round(ch * 0.72)))
    footer_h = max(12, ch - thumb_h)
    thumb_raw = (rec_info or {}).get("thumbnail_path")
    thumb_img: Image.Image | None = None
    if thumb_raw:
        tp = Path(str(thumb_raw))
        if tp.is_file():
            try:
                with Image.open(tp) as im:
                    thumb_img = ImageOps.fit(im.convert("RGB"), (cw, thumb_h), method=Image.Resampling.LANCZOS)
            except Exception:
                thumb_img = None

    if thumb_img is None:
        # Styled gradient card with crisp play icon (never blank!)
        thumb_img = Image.new("RGB", (cw, thumb_h), (18, 58, 59))
        gd = ImageDraw.Draw(thumb_img)
        for yy in range(thumb_h):
            t = yy / max(1, thumb_h - 1)
            r = int(16 + 18 * t)
            g = int(56 + 44 * t)
            b = int(60 + 36 * t)
            gd.line([(0, yy), (cw, yy)], fill=(r, g, b))
        pcx, pcy = cw // 2, thumb_h // 2
        pr = max(10, int(min(cw, thumb_h) * 0.22))
        gd.ellipse((pcx - pr, pcy - pr, pcx + pr, pcy + pr), fill=(220, 38, 38))
        tri = [
            (pcx - int(pr * 0.28), pcy - int(pr * 0.42)),
            (pcx - int(pr * 0.28), pcy + int(pr * 0.42)),
            (pcx + int(pr * 0.46), pcy),
        ]
        gd.polygon(tri, fill=(255, 255, 255))

    card_rgba = Image.new("RGBA", (cw, ch), (12, 26, 30, 255))
    card_rgba.paste(thumb_img.convert("RGBA"), (0, 0))

    # Crisp solid dark footer bar with subtle gold top accent line — zero overlap with thumbnail text!
    tmp_draw = ImageDraw.Draw(card_rgba)
    tmp_draw.rectangle((0, thumb_h, cw, ch), fill=(12, 26, 30, 255))
    tmp_draw.line([(0, thumb_h), (cw, thumb_h)], fill=(*accent_rgb, 210), width=max(2, int(round(ch * 0.01))))

    # Top-left pill badge (vector play triangle + "推薦觀看" so no font ever shows a tofu glyph)
    badge_fs = max(10, int(round(ch * 0.082)))
    badge_font = _load_pil_font(font_path, badge_fs)
    badge_text = "推薦觀看"
    bb = tmp_draw.textbbox((0, 0), badge_text, font=badge_font)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    bx0, by0 = max(6, int(cw * 0.032)), max(6, int(ch * 0.042))
    bpad_x, bpad_y = max(6, int(cw * 0.022)), max(3, int(ch * 0.018))
    tri_s = max(6, int(round(bh * 0.72)))
    tri_gap = max(4, int(round(bh * 0.35)))
    pill_h = bh + bpad_y * 2
    pill_w = bpad_x * 2 + tri_s + tri_gap + bw
    tmp_draw.rounded_rectangle(
        (bx0, by0, bx0 + pill_w, by0 + pill_h),
        radius=max(6, pill_h // 2),
        fill=(220, 38, 38, 248),
        outline=(255, 255, 255, 230),
        width=max(1, int(round(ch * 0.006))),
    )
    tx0 = bx0 + bpad_x
    tcy = by0 + pill_h // 2
    tmp_draw.polygon(
        [(tx0, tcy - tri_s // 2), (tx0, tcy + tri_s // 2), (tx0 + tri_s, tcy)],
        fill=(255, 255, 255, 255),
    )
    tmp_draw.text(
        (tx0 + tri_s + tri_gap - bb[0], by0 + bpad_y - bb[1]),
        badge_text,
        font=badge_font,
        fill=(255, 255, 255, 255),
    )

    # Clean title centered inside solid dark footer bar (up to 2 crisp wrapped lines)
    title_fs = max(11, int(round(footer_h * 0.27)))
    title_font = _load_pil_font(font_path, title_fs)
    max_tw = int(cw * 0.90)
    lines = _wrap_pillow_lines(tmp_draw, rec_title, title_font, max_tw)
    if len(lines) > 2:
        lines = lines[:2]
        if len(lines[1]) > 2:
            lines[1] = lines[1][:-1].rstrip() + "…"
    t_gap = max(2, title_fs // 5)
    t_heights = []
    t_boxes = []
    for ln in lines:
        tb = tmp_draw.textbbox((0, 0), ln, font=title_font)
        t_boxes.append(tb)
        t_heights.append(max(title_fs, tb[3] - tb[1]))
    total_th = sum(t_heights) + t_gap * max(0, len(lines) - 1)
    ty = thumb_h + max(3, (footer_h - total_th) // 2)
    tx = max(8, int(cw * 0.045))
    for ln, tb, lh in zip(lines, t_boxes, t_heights):
        tmp_draw.text((tx - tb[0], ty - tb[1]), ln, font=title_font, fill=(248, 250, 252, 255))
        ty += lh + t_gap

    # Clip card to rounded rectangle
    mask = Image.new("L", (cw, ch), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=radius, fill=255)
    canvas.paste(card_rgba, (x0, y0), mask)

    # Outer crisp border + optional golden highlight glow
    ov = ImageDraw.Draw(canvas)
    border_w = max(2, int(round(ch * 0.018)))
    if highlight:
        ov.rounded_rectangle(
            (x0 - border_w - 2, y0 - border_w - 2, x1 + border_w + 2, y1 + border_w + 2),
            radius=radius + border_w,
            outline=(*accent_rgb, 245),
            width=max(3, border_w + 2),
        )
    ov.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=radius,
        outline=(255, 255, 255, 255),
        width=border_w,
    )


def _draw_subscribe_avatar_badge(
    canvas: "Image.Image",
    cx: int,
    cy: int,
    radius: int,
    channel_info: dict | None,
    font_path: Path | None,
    accent_rgb: tuple[int, int, int],
    highlight: bool = False,
) -> None:
    """Draw a crisp circular channel avatar + YouTube Subscribe pill over the bottom-right End Screen zone."""
    from PIL import Image, ImageDraw, ImageFilter, ImageOps

    ch_title = str((channel_info or {}).get("title") or "曹曹瞭事").strip() or "曹曹瞭事"
    ch_handle = str((channel_info or {}).get("handle") or "@tsaotsao64").strip()
    avatar_raw = (channel_info or {}).get("avatar_path")

    # Soft drop shadow
    pad = max(10, radius // 6)
    sw = (radius + pad) * 2
    sh_img = Image.new("RGBA", (sw, sw), (0, 0, 0, 0))
    sh_d = ImageDraw.Draw(sh_img)
    sh_d.ellipse((pad, pad, sw - pad, sw - pad), fill=(10, 28, 28, 100))
    sh_img = sh_img.filter(ImageFilter.GaussianBlur(radius=max(3, pad // 2)))
    canvas.alpha_composite(sh_img, (cx - radius - pad, cy - radius - pad + max(3, radius // 18)))

    diam = max(16, radius * 2)
    av_img: Image.Image | None = None
    if avatar_raw:
        ap = Path(str(avatar_raw))
        if ap.is_file():
            try:
                with Image.open(ap) as im:
                    # Bias vertical crop slightly upward so faces stay centered
                    av_img = ImageOps.fit(
                        im.convert("RGB"),
                        (diam, diam),
                        method=Image.Resampling.LANCZOS,
                        centering=(0.5, 0.32),
                    )
            except Exception:
                av_img = None

    if av_img is None:
        av_img = Image.new("RGB", (diam, diam), (34, 87, 84))
        ad = ImageDraw.Draw(av_img)
        mono = ch_title[:1] or "曹"
        mfont = _load_pil_font(font_path, max(18, int(radius * 0.92)))
        bb = ad.textbbox((0, 0), mono, font=mfont)
        mw, mh = bb[2] - bb[0], bb[3] - bb[1]
        ad.text(((diam - mw) // 2 - bb[0], (diam - mh) // 2 - bb[1] - int(radius * 0.08)), mono, font=mfont, fill=(255, 255, 255))

    mask = Image.new("L", (diam, diam), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((0, 0, diam - 1, diam - 1), fill=255)
    canvas.paste(av_img.convert("RGBA"), (cx - radius, cy - radius), mask)

    draw = ImageDraw.Draw(canvas)
    ring_w = max(3, int(round(radius * 0.065)))
    if highlight:
        outer_w = max(4, int(round(radius * 0.075)))
        ro = radius + outer_w + 2
        draw.ellipse((cx - ro, cy - ro, cx + ro, cy + ro), outline=(*accent_rgb, 250), width=outer_w)
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=(255, 255, 255, 255), width=ring_w)

    # YouTube-red Subscribe pill overlapping the bottom rim of the circle
    sub_label = "訂閱頻道"
    sub_fs = max(12, int(round(radius * 0.24)))
    sub_font = _load_pil_font(font_path, sub_fs)
    sbb = draw.textbbox((0, 0), sub_label, font=sub_font)
    sw_txt, sh_txt = sbb[2] - sbb[0], sbb[3] - sbb[1]
    pad_x = max(10, int(round(radius * 0.18)))
    pad_y = max(5, int(round(radius * 0.085)))
    pill_w = max(int(radius * 1.28), sw_txt + pad_x * 2)
    pill_h = sh_txt + pad_y * 2
    px0 = cx - pill_w // 2
    py0 = cy + int(radius * 0.66)
    px1 = px0 + pill_w
    py1 = py0 + pill_h
    draw.rounded_rectangle((px0 + 1, py0 + 3, px1 + 1, py1 + 3), radius=pill_h // 2, fill=(0, 0, 0, 95))
    draw.rounded_rectangle(
        (px0, py0, px1, py1),
        radius=pill_h // 2,
        fill=(220, 38, 38, 255),
        outline=(255, 255, 255, 240),
        width=max(2, ring_w // 2),
    )
    draw.text(
        (cx - sw_txt // 2 - sbb[0], py0 + (pill_h - sh_txt) // 2 - sbb[1]),
        sub_label,
        font=sub_font,
        fill=(255, 255, 255, 255),
    )

    # Subtle handle label tucked safely beneath pill if canvas has room
    if ch_handle and (py1 + int(sub_fs * 1.15)) < canvas.height - 4:
        h_fs = max(10, int(round(radius * 0.155)))
        h_font = _load_pil_font(font_path, h_fs)
        hbb = draw.textbbox((0, 0), ch_handle, font=h_font)
        hw = hbb[2] - hbb[0]
        hx = cx - hw // 2 - hbb[0]
        hy = py1 + max(3, int(radius * 0.035)) - hbb[1]
        draw.text((hx + 1, hy + 1), ch_handle, font=h_font, fill=(10, 28, 28, 175))
        draw.text((hx, hy), ch_handle, font=h_font, fill=(255, 255, 255, 240))


def _is_default_zh_end_message(text: str) -> bool:
    from core.end_message import DEFAULT_END_MESSAGE_ZH
    norm_a = re.sub(r"[\s，。！？、,.!?；;]+", "", str(text or ""))
    norm_b = re.sub(r"[\s，。！？、,.!?；;]+", "", DEFAULT_END_MESSAGE_ZH)
    return bool(norm_a) and norm_a == norm_b


def _draw_custom_pills(
    canvas: "Image.Image",
    phrases: list[str],
    active_idx: int,
    area_box: tuple[int, int, int, int],
    font_path: Path | None,
    accent_rgb: tuple[int, int, int],
) -> None:
    """Draw cream rounded pills matching the editorial backdrop for custom end-message lines."""
    from PIL import ImageDraw

    ax0, ay0, ax1, ay1 = area_box
    aw = max(40, ax1 - ax0)
    ah = max(40, ay1 - ay0)
    display_lines = [p.strip() for p in phrases if p.strip()][:4]
    if not display_lines:
        return

    n = len(display_lines)
    gap = max(6, int(ah * (0.09 if n <= 3 else 0.06)))
    pill_h = max(24, min(int(ah * 0.28), (ah - gap * (n - 1)) // n))
    total_h = pill_h * n + gap * (n - 1)
    y_cursor = ay0 + (ah - total_h) // 2
    acx = (ax0 + ax1) // 2

    draw = ImageDraw.Draw(canvas)
    for i, line in enumerate(display_lines):
        fs = max(13, int(round(pill_h * 0.50)))
        pf = _load_pil_font(font_path, fs)
        bb = draw.textbbox((0, 0), line, font=pf)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        while fs > 11 and tw > int(aw * 0.88):
            fs -= 1
            pf = _load_pil_font(font_path, fs)
            bb = draw.textbbox((0, 0), line, font=pf)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pad_x = max(14, int(pill_h * 0.42))
        pw = min(aw, max(int(aw * 0.46), tw + pad_x * 2))
        px0 = acx - pw // 2
        py0 = y_cursor
        px1 = px0 + pw
        py1 = py0 + pill_h
        is_active = (active_idx == i)
        draw.rounded_rectangle((px0 + 1, py0 + 3, px1 + 1, py1 + 3), radius=pill_h // 2, fill=(10, 35, 34, 70))
        fill_col = (255, 252, 240, 255) if is_active else (245, 241, 224, 246)
        outline_col = (*accent_rgb, 255) if is_active else (255, 255, 255, 210)
        draw.rounded_rectangle(
            (px0, py0, px1, py1),
            radius=pill_h // 2,
            fill=fill_col,
            outline=outline_col,
            width=max(2, int(pill_h * (0.075 if is_active else 0.04))),
        )
        draw.text(
            (acx - tw // 2 - bb[0], py0 + (pill_h - th) // 2 - bb[1]),
            line,
            font=pf,
            fill=(24, 34, 42, 255),
        )
        y_cursor += pill_h + gap


def render_end_message_frame(
    text: str,
    width: int,
    height: int,
    *,
    phrase_index: int = 0,
    phrases: list[str] | None = None,
    font_name: str = "jf-openhuninn-2.1",
    text_color: str = "#FFFFFF",
    bg_color: str = "#4B9D91",
    accent_color: str = "#F3D34A",
    font_size: int = 54,
    style: str = "template_backdrop",
    backdrop_image: Path | str | None = None,
    recommended_video: dict | None = None,
    channel_info: dict | None = None,
) -> "Image.Image":
    """Compose a single crisp End Message frame (shared by live preview API and FFmpeg card renderer)."""
    from PIL import Image, ImageDraw, ImageOps
    from core.end_message import resolve_end_message_font_path, sanitize_hex_color, split_end_message_phrases

    phrase_list = phrases if phrases is not None else split_end_message_phrases(text)
    if not phrase_list:
        phrase_list = ["感謝您的收看"]
    font_path = resolve_end_message_font_path(font_name)
    accent_rgb = _hex_to_rgb_tuple(sanitize_hex_color(accent_color, "#F3D34A"))

    backdrop_path: Path | None = None
    if style != "minimal" and backdrop_image:
        bp = Path(str(backdrop_image))
        if bp.is_file():
            backdrop_path = bp

    # Mode A: Landscape (16:9) using the exact uploaded editorial collage 底圖
    if backdrop_path is not None and width >= height:
        with Image.open(backdrop_path) as raw_bg:
            base = ImageOps.fit(raw_bg.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS)
        canvas = base.convert("RGBA")

        # Determine active focus zone for subtle golden highlight synced to TTS phrasing
        is_hold = phrase_index >= len(phrase_list)
        use_default_baked = _is_default_zh_end_message(text)
        highlight_endscreen = is_hold or (phrase_index >= max(0, len(phrase_list) - 2))

        if use_default_baked:
            # Keep the exact baked "感謝您的收看" & 3 cream pills, adding a subtle golden ring around the active line
            pill_boxes = [
                (int(0.608 * width), int(0.371 * height), int(0.959 * width), int(0.426 * height)),
                (int(0.653 * width), int(0.448 * height), int(0.914 * width), int(0.503 * height)),
                (int(0.669 * width), int(0.524 * height), int(0.899 * width), int(0.579 * height)),
            ]
            ov = ImageDraw.Draw(canvas)
            hl_w = max(2, int(round(height * 0.0045)))
            active_pill = None
            if phrase_index in (1, 2):
                active_pill = 0
            elif phrase_index == 3:
                active_pill = 1
            elif phrase_index >= 4 and not is_hold:
                active_pill = 2
            if active_pill is not None:
                px0, py0, px1, py1 = pill_boxes[active_pill]
                pad = max(3, hl_w)
                ov.rounded_rectangle(
                    (px0 - pad, py0 - pad, px1 + pad, py1 + pad),
                    radius=max(10, (py1 - py0) // 2 + pad),
                    outline=(*accent_rgb, 240),
                    width=hl_w,
                )
            elif phrase_index == 0:
                hx0, hy0, hx1, hy1 = int(0.612 * width), int(0.215 * height), int(0.960 * width), int(0.348 * height)
                ov.line([(hx0 + int(0.03 * width), hy1), (hx1 - int(0.03 * width), hy1)], fill=(*accent_rgb, 215), width=max(2, hl_w))
        else:
            # Replace baked 3-pill strip cleanly with exact teal backdrop RGB(75, 157, 145) + custom cream pills
            fill_d = ImageDraw.Draw(canvas)
            ax0, ay0, ax1, ay1 = int(0.606 * width), int(0.362 * height), int(0.964 * width), int(0.590 * height)
            fill_d.rectangle((ax0, ay0, ax1, ay1), fill=(75, 157, 145, 255))
            active_custom = -1 if is_hold else min(max(0, phrase_index), 3)
            _draw_custom_pills(
                canvas,
                phrase_list,
                active_custom,
                (ax0, ay0, ax1, ay1),
                font_path,
                accent_rgb,
            )

        # Populate Bottom-Left Recommended Video slot (completely covers dashed placeholder)
        rec_box = (
            int(round(0.043 * width)),
            int(round(0.674 * height)),
            int(round(0.320 * width)),
            int(round(0.955 * height)),
        )
        _draw_recommended_video_card(
            canvas,
            rec_box,
            recommended_video,
            font_path,
            accent_rgb,
            highlight=highlight_endscreen,
        )

        # Populate Bottom-Right Subscribe circle (completely covers dashed placeholder)
        sub_cx = int(round(0.8716 * width))
        sub_cy = int(round(0.8177 * height))
        sub_r = int(round(0.141 * height))
        _draw_subscribe_avatar_badge(
            canvas,
            sub_cx,
            sub_cy,
            sub_r,
            channel_info,
            font_path,
            accent_rgb,
            highlight=highlight_endscreen,
        )
        return canvas.convert("RGB")

    # Mode B: Portrait (9:16 YouTube Shorts) with matching editorial teal palette & non-empty End Screen cards
    if backdrop_path is not None and height > width:
        canvas = Image.new("RGBA", (width, height), (75, 157, 145, 255))
        with Image.open(backdrop_path) as raw_bg:
            bg_rgb_img = raw_bg.convert("RGB")
            bw_src, bh_src = bg_rgb_img.size
            # Top decorative strip cropping the vibrant #5分鐘瞭解 + 3 hexagonal photos cleanly
            crop_h = int(bh_src * 0.64)
            crop_w = int(bw_src * 0.415)
            top_strip = ImageOps.fit(
                bg_rgb_img.crop((0, 0, crop_w, crop_h)),
                (width, int(height * 0.30)),
                method=Image.Resampling.LANCZOS,
                centering=(0.45, 0.50),
            )
            canvas.paste(top_strip.convert("RGBA"), (0, 0))
            fade = Image.new("RGBA", (width, int(height * 0.075)), (0, 0, 0, 0))
            fd = ImageDraw.Draw(fade)
            for yy in range(fade.height):
                a = int(255 * (yy / max(1, fade.height - 1)))
                fd.line([(0, yy), (width, yy)], fill=(75, 157, 145, a))
            canvas.alpha_composite(fade, (0, int(height * 0.225)))

        # Headline
        hdr_font = _load_pil_font(font_path, max(28, int(width * 0.095)))
        hd = ImageDraw.Draw(canvas)
        hdr = "感謝您的收看"
        hbb = hd.textbbox((0, 0), hdr, font=hdr_font)
        hw = hbb[2] - hbb[0]
        hx = (width - hw) // 2 - hbb[0]
        hy = int(height * 0.31) - hbb[1]
        hd.text((hx + 2, hy + 3), hdr, font=hdr_font, fill=(24, 52, 50, 200))
        hd.text((hx, hy), hdr, font=hdr_font, fill=(*accent_rgb, 255))

        # Cream pills in the middle (skip duplicating headline line)
        portrait_pills = [ln for ln in phrase_list if ln.strip() != hdr][:4] or phrase_list[:4]
        active_custom = -1 if phrase_index >= len(phrase_list) else min(max(0, phrase_index - 1), len(portrait_pills) - 1)
        _draw_custom_pills(
            canvas,
            portrait_pills,
            active_custom,
            (int(width * 0.08), int(height * 0.38), int(width * 0.92), int(height * 0.59)),
            font_path,
            accent_rgb,
        )

        # Side-by-side Recommended Video + Subscribe circle safely above Shorts bottom UI
        rec_box = (int(width * 0.08), int(height * 0.63), int(width * 0.60), int(height * 0.80))
        _draw_recommended_video_card(
            canvas,
            rec_box,
            recommended_video,
            font_path,
            accent_rgb,
            highlight=(phrase_index >= max(0, len(phrase_list) - 1)),
        )
        _draw_subscribe_avatar_badge(
            canvas,
            int(width * 0.79),
            int(height * 0.715),
            int(width * 0.125),
            channel_info,
            font_path,
            accent_rgb,
            highlight=(phrase_index >= max(0, len(phrase_list) - 1)),
        )
        return canvas.convert("RGB")

    # Mode C: Minimal solid-color style (preserves exact bg_color corners for backward compatibility)
    bg_hex = sanitize_hex_color(bg_color, "#FFFFFF")
    fg_hex = sanitize_hex_color(text_color, "#111111")
    bg_rgb = _hex_to_rgb_tuple(bg_hex)
    fg_rgb = _hex_to_rgb_tuple(fg_hex)
    img = Image.new("RGBA", (width, height), (*bg_rgb, 255))
    phrase = ""
    if 0 <= phrase_index < len(phrase_list):
        phrase = phrase_list[phrase_index]
    elif phrase_list:
        phrase = phrase_list[-1]

    scaled_fs = max(18, int(round(max(24, min(120, int(font_size))) * (height / 1080.0))))
    if phrase:
        draw = ImageDraw.Draw(img)
        max_text_w = int(width * 0.78)
        max_text_h = int(height * 0.42)
        center_y = int(height * (0.44 if height > width else 0.38))
        cur_fs = scaled_fs
        pil_font = _load_pil_font(font_path, cur_fs)
        wrapped = _wrap_pillow_lines(draw, phrase, pil_font, max_text_w)
        line_gap = max(6, cur_fs // 4)
        while cur_fs > 18:
            line_heights = []
            for ln in wrapped:
                bb = draw.textbbox((0, 0), ln, font=pil_font)
                line_heights.append(max(cur_fs, bb[3] - bb[1]))
            total_h = sum(line_heights) + line_gap * max(0, len(wrapped) - 1)
            if total_h <= max_text_h:
                break
            cur_fs -= 2
            pil_font = _load_pil_font(font_path, cur_fs)
            wrapped = _wrap_pillow_lines(draw, phrase, pil_font, max_text_w)
            line_gap = max(4, cur_fs // 4)

        line_metrics = []
        for ln in wrapped:
            bb = draw.textbbox((0, 0), ln, font=pil_font)
            line_metrics.append((ln, bb[2] - bb[0], max(cur_fs, bb[3] - bb[1]), bb[0], bb[1]))
        total_h = sum(m[2] for m in line_metrics) + line_gap * max(0, len(line_metrics) - 1)
        y_cursor = center_y - total_h // 2
        for ln, lw, lh, bx0, by0 in line_metrics:
            x_pos = (width - lw) // 2 - bx0
            y_pos = y_cursor - by0
            draw.text((x_pos, y_pos), ln, font=pil_font, fill=(*fg_rgb, 255))
            y_cursor += lh + line_gap

    if recommended_video:
        rec_box = (
            int(round(0.05 * width)),
            int(round(0.64 * height)),
            int(round(0.33 * width)),
            int(round(0.92 * height)),
        )
        _draw_recommended_video_card(img, rec_box, recommended_video, font_path, accent_rgb, highlight=False)
    if channel_info:
        _draw_subscribe_avatar_badge(
            img,
            int(round(0.86 * width)),
            int(round(0.78 * height)),
            int(round(0.115 * height)),
            channel_info,
            font_path,
            accent_rgb,
            highlight=False,
        )
    return img.convert("RGB")


def render_end_message_card(
    text: str,
    output: Path,
    seconds: float,
    width: int,
    height: int,
    fps: int,
    *,
    font_name: str = "jf-openhuninn-2.1",
    text_color: str = "#111111",
    bg_color: str = "#FFFFFF",
    accent_color: str = "#F3D34A",
    font_size: int = 54,
    audio_lead_in: float = 0.25,
    audio_duration: float | None = None,
    style: str = "template_backdrop",
    backdrop_image: Path | str | None = None,
    recommended_video: dict | None = None,
    channel_info: dict | None = None,
    encoder_args: list[str] | None = None,
) -> None:
    """Render a customizable thanks/subscribe end-message scene synced sequentially to TTS phrases."""
    import shutil
    import uuid
    from core.end_message import split_end_message_phrases

    phrases = split_end_message_phrases(text)
    if not phrases:
        phrases = ["感謝您的收看"]

    seconds = max(1.0, float(seconds))
    lead = max(0.0, min(float(audio_lead_in), seconds * 0.2))
    speech_dur = min(
        max(0.5, float(audio_duration)) if audio_duration and audio_duration > 0 else max(0.5, seconds - lead - 0.8),
        max(0.5, seconds - lead),
    )

    weights = [max(2, len(re.sub(r"\s+", "", ph))) for ph in phrases]
    total_w = max(1, sum(weights))

    # Never emit a blank empty slide during lead-in / tail-hold; keep full populated backdrop visible
    slide_specs: list[tuple[int, float]] = []
    if lead >= 0.05:
        slide_specs.append((0, lead))
    for p_idx, w in enumerate(weights):
        slide_specs.append((p_idx, speech_dur * (w / total_w)))
    tail_rem = seconds - (lead + speech_dur)
    if tail_rem >= 0.05:
        slide_specs.append((len(phrases), tail_rem))

    output.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = output.parent / f".em_slides_{uuid.uuid4().hex[:10]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    try:
        manifest_lines = ["ffconcat version 1.0"]
        last_png: Path | None = None
        for idx, (p_idx, dur) in enumerate(slide_specs):
            img = render_end_message_frame(
                text=text,
                width=width,
                height=height,
                phrase_index=p_idx,
                phrases=phrases,
                font_name=font_name,
                text_color=text_color,
                bg_color=bg_color,
                accent_color=accent_color,
                font_size=font_size,
                style=style,
                backdrop_image=backdrop_image,
                recommended_video=recommended_video,
                channel_info=channel_info,
            )
            png_path = tmp_dir / f"slide_{idx:03d}.png"
            img.save(png_path, format="PNG")
            posix_p = str(png_path.resolve()).replace("\\", "/").replace("'", "'\\''")
            manifest_lines.append(f"file '{posix_p}'")
            manifest_lines.append(f"duration {max(0.04, dur):.4f}")
            last_png = png_path

        if last_png is not None:
            posix_last = str(last_png.resolve()).replace("\\", "/").replace("'", "'\\''")
            manifest_lines.append(f"file '{posix_last}'")

        manifest = tmp_dir / "slides.ffconcat"
        manifest.write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")

        frames = max(2, math.ceil(seconds * fps) + 1)
        enc = encoder_args or ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", "4", "-pix_fmt", "yuv420p"]
        vf = f"fps={fps},fade=t=in:st=0:d=0.25,setsar=1,format=yuv420p"
        run_ffmpeg([
            "-threads", "4", "-f", "concat", "-safe", "0", "-i", str(manifest),
            "-vf", vf, "-frames:v", str(frames), "-r", str(fps), *enc, "-an", str(output),
        ])
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

