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
    font_size: int = 54,
    audio_lead_in: float = 0.25,
    audio_duration: float | None = None,
    encoder_args: list[str] | None = None,
) -> None:
    """Render a customizable thanks/subscribe end-message scene synced sequentially to TTS phrases."""
    import shutil
    import uuid
    from PIL import Image, ImageDraw
    from core.end_message import resolve_end_message_font_path, sanitize_hex_color, split_end_message_phrases

    bg_hex = sanitize_hex_color(bg_color, "#FFFFFF")
    fg_hex = sanitize_hex_color(text_color, "#111111")
    bg_rgb = _hex_to_rgb_tuple(bg_hex)
    fg_rgb = _hex_to_rgb_tuple(fg_hex)

    phrases = split_end_message_phrases(text)
    if not phrases:
        phrases = [""]

    scaled_fs = max(18, int(round(max(24, min(120, int(font_size))) * (height / 1080.0))))
    font_path = resolve_end_message_font_path(font_name)

    seconds = max(1.0, float(seconds))
    lead = max(0.0, min(float(audio_lead_in), seconds * 0.2))
    speech_dur = min(
        max(0.5, float(audio_duration)) if audio_duration and audio_duration > 0 else max(0.5, seconds - lead - 0.8),
        max(0.5, seconds - lead),
    )

    weights = [max(2, len(re.sub(r"\s+", "", ph))) for ph in phrases]
    total_w = max(1, sum(weights))

    slide_specs: list[tuple[str, float]] = []
    if lead >= 0.05:
        slide_specs.append(("", lead))
    for ph, w in zip(phrases, weights):
        slide_specs.append((ph, speech_dur * (w / total_w)))
    tail_rem = seconds - (lead + speech_dur)
    if tail_rem >= 0.05:
        slide_specs.append(("", tail_rem))

    output.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = output.parent / f".em_slides_{uuid.uuid4().hex[:10]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    try:
        manifest_lines = ["ffconcat version 1.0"]
        max_text_w = int(width * 0.78)
        max_text_h = int(height * 0.42)
        center_y = int(height * (0.44 if height > width else 0.38))

        last_png: Path | None = None
        for idx, (phrase, dur) in enumerate(slide_specs):
            img = Image.new("RGB", (width, height), bg_rgb)
            if phrase:
                draw = ImageDraw.Draw(img)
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
                    draw.text((x_pos, y_pos), ln, font=pil_font, fill=fg_rgb)
                    y_cursor += lh + line_gap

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

