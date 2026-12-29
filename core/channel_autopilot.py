"""Persistent YouTube Channel Autopilot CLI for 曹曹瞭事 (@tsaotsao64).

Manages live channel snapshots, conversion bio updates, mission-driven funnel comments,
Check-4 48h+ single-variable title optimization, daily quota tracking, and content
calendar replenishment toward the 10,000-subscriber goal.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.growth_checklist import MOBILE_TITLE_SAFE_UNITS, audit_mobile_title
from core.taiwan_mandarin import normalize_to_taiwan_mandarin
from core.youtube_uploader import get_youtube_service, invalidate_channel_info_cache

OPS_DIR = ROOT / "data" / "channel_growth_ops"
CONFIG_PATH = OPS_DIR / "config.json"
LEDGER_PATH = OPS_DIR / "ledger.json"
CALENDAR_PATH = OPS_DIR / "content_calendar.json"
GOAL_MD_PATH = OPS_DIR / "GOAL_REACHED.md"
PENDING_COMMENTS_JSON = OPS_DIR / "pending_pinned_comments.json"
PENDING_COMMENTS_MD = OPS_DIR / "PENDING_PINNED_COMMENTS.md"

TAIPEI_TZ = timezone(timedelta(hours=8), name="Asia/Taipei")


def _load_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _now_tpe() -> datetime:
    return datetime.now(TAIPEI_TZ)


def _parse_iso_duration(dur: str) -> int:
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", dur or "")
    if not m:
        return 0
    h = int(m.group(1) or 0)
    mn = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    return h * 3600 + mn * 60 + s


def _init_ledger() -> dict[str, Any]:
    return {
        "snapshots": [],
        "videos": {},
        "published_log": [],
        "comments_posted": {},
        "experiments_48h": [],
        "channel_bio_updates": [],
    }


def _load_ledger() -> dict[str, Any]:
    data = _load_json(LEDGER_PATH, None)
    if not isinstance(data, dict):
        data = _init_ledger()
    for k, v in _init_ledger().items():
        data.setdefault(k, v)
    return data


def _require_yt():
    yt = get_youtube_service()
    if yt is None:
        raise RuntimeError("YouTube API service unavailable — OAuth token missing or invalid.")
    return yt


def cmd_snapshot(_args: argparse.Namespace) -> int:
    cfg = _load_json(CONFIG_PATH, {})
    ledger = _load_ledger()
    yt = _require_yt()

    ch_resp = yt.channels().list(
        part="snippet,statistics,contentDetails,brandingSettings", mine=True
    ).execute()
    items = ch_resp.get("items") or []
    if not items:
        raise RuntimeError("No YouTube channel returned for authenticated account.")
    ch = items[0]
    stats = ch.get("statistics") or {}
    subs = int(stats.get("subscriberCount") or 0)
    views = int(stats.get("viewCount") or 0)
    vcount = int(stats.get("videoCount") or 0)
    target = int(cfg.get("target_subscribers") or 10000)
    baseline = int(cfg.get("baseline_subscribers") or 139)
    cutoff_date = str(cfg.get("personal_video_cutoff_date") or "2026-10-01")

    uploads_id = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    vid_ids: list[str] = []
    page_token = None
    while len(vid_ids) < 100:
        pl = yt.playlistItems().list(
            part="contentDetails",
            playlistId=uploads_id,
            maxResults=50,
            pageToken=page_token,
        ).execute()
        vid_ids.extend(it["contentDetails"]["videoId"] for it in pl.get("items", []))
        page_token = pl.get("nextPageToken")
        if not page_token:
            break

    now_utc = _now_utc()
    recent_vids: list[dict[str, Any]] = []
    for i in range(0, len(vid_ids), 50):
        vr = yt.videos().list(
            part="snippet,statistics,status,contentDetails",
            id=",".join(vid_ids[i : i + 50]),
        ).execute()
        for v in vr.get("items", []):
            sn = v.get("snippet") or {}
            st = v.get("statistics") or {}
            stt = v.get("status") or {}
            cd = v.get("contentDetails") or {}
            dur_s = _parse_iso_duration(cd.get("duration", ""))
            pub_iso = sn.get("publishedAt") or ""
            pub_date = pub_iso[:10]
            title = sn.get("title") or ""
            is_short = (0 < dur_s <= 180) and ("#shorts" in title.lower() or dur_s <= 65)
            vid_entry = {
                "id": v["id"],
                "title": title,
                "published_at": pub_iso,
                "pub_date": pub_date,
                "privacy": stt.get("privacyStatus"),
                "duration_sec": dur_s,
                "is_short": is_short,
                "views": int(st.get("viewCount") or 0),
                "likes": int(st.get("likeCount") or 0),
                "comments": int(st.get("commentCount") or 0),
                "last_checked": now_utc.isoformat(),
            }
            recent_vids.append(vid_entry)
            prev = ledger["videos"].get(v["id"], {})
            vid_entry["views_delta"] = vid_entry["views"] - int(prev.get("views", vid_entry["views"]))
            if "pillar" in prev:
                vid_entry["pillar"] = prev["pillar"]
            if "project_id" in prev:
                vid_entry["project_id"] = prev["project_id"]
            ledger["videos"][v["id"]] = vid_entry

    prev_snap = ledger["snapshots"][-1] if ledger["snapshots"] else None
    sub_delta = subs - int(prev_snap["subscribers"]) if prev_snap else 0
    view_delta = views - int(prev_snap["total_views"]) if prev_snap else 0

    snap = {
        "ts": now_utc.isoformat(),
        "ts_tpe": _now_tpe().isoformat(),
        "subscribers": subs,
        "sub_delta_from_prev": sub_delta,
        "sub_gain_total": subs - baseline,
        "sub_remaining": max(0, target - subs),
        "total_views": views,
        "view_delta_from_prev": view_delta,
        "video_count": vcount,
    }
    ledger["snapshots"].append(snap)
    ledger["snapshots"] = ledger["snapshots"][-180:]
    _save_json(LEDGER_PATH, ledger)

    goal_reached = subs >= target
    if goal_reached:
        GOAL_MD_PATH.write_text(
            f"# GOAL REACHED!\n\n- Channel: 曹曹瞭事 (@tsaotsao64)\n- Subscribers: {subs} (target {target})\n"
            f"- Total Views: {views}\n- Achieved at: {_now_tpe().isoformat()}\n",
            encoding="utf-8",
        )

    # Identify breakout winners & 48h+ stalled AI-pipeline videos
    ai_vids = [v for v in recent_vids if v["pub_date"] >= cutoff_date and v["privacy"] == "public"]
    breakouts = sorted(ai_vids, key=lambda x: x["views"], reverse=True)[:5]

    edited_ids = {
        e["video_id"]: e["changed_at"]
        for e in ledger.get("experiments_48h", [])
        if e.get("video_id")
    }
    eligible_48h: list[dict[str, Any]] = []
    for v in ai_vids:
        try:
            pub_dt = datetime.fromisoformat(v["published_at"].replace("Z", "+00:00"))
        except Exception:
            continue
        age_h = (now_utc - pub_dt).total_seconds() / 3600.0
        if age_h < 48.0:
            continue
        last_edit = edited_ids.get(v["id"])
        if last_edit:
            try:
                edit_dt = datetime.fromisoformat(last_edit.replace("Z", "+00:00"))
                if (now_utc - edit_dt).total_seconds() / 3600.0 < 48.0:
                    continue
            except Exception:
                pass
        if v["views"] < 150:
            mob = audit_mobile_title(v["title"], is_short=v["is_short"])
            eligible_48h.append({
                "id": v["id"],
                "pub_date": v["pub_date"],
                "age_hours": round(age_h, 1),
                "views": v["views"],
                "is_short": v["is_short"],
                "mobile_units": mob["display_units"],
                "will_truncate": mob["will_truncate"],
                "title": v["title"],
            })

    cur_desc = (ch.get("brandingSettings", {}).get("channel", {}).get("description") or "")
    cur_kw = (ch.get("brandingSettings", {}).get("channel", {}).get("keywords") or "")

    out = {
        "status": "GOAL_REACHED" if goal_reached else "RUNNING",
        "snapshot": snap,
        "channel_description_preview": cur_desc[:120],
        "channel_keywords": cur_kw,
        "breakout_winners": [
            {"id": b["id"], "views": b["views"], "likes": b["likes"], "is_short": b["is_short"], "title": b["title"]}
            for b in breakouts
        ],
        "eligible_48h_stalled": sorted(eligible_48h, key=lambda x: x["views"])[:10],
    }
    print(f"STATUS: {out['status']}")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_update_channel_bio(_args: argparse.Namespace) -> int:
    cfg = _load_json(CONFIG_PATH, {})
    ledger = _load_ledger()
    yt = _require_yt()

    new_desc = normalize_to_taiwan_mandarin(str(cfg.get("channel_bio_target") or "").strip())
    new_kw = str(cfg.get("channel_keywords_target") or "").strip()
    if not new_desc:
        raise ValueError("channel_bio_target missing in config.json")

    ch_resp = yt.channels().list(part="brandingSettings", mine=True).execute()
    ch = ch_resp["items"][0]
    bs = ch.get("brandingSettings") or {}
    ch_bs = dict(bs.get("channel") or {})
    old_desc = ch_bs.get("description", "")
    old_kw = ch_bs.get("keywords", "")

    ch_bs["description"] = new_desc
    if new_kw:
        ch_bs["keywords"] = new_kw
    body = {
        "id": ch["id"],
        "brandingSettings": {
            "channel": ch_bs,
        },
    }
    if "image" in bs:
        body["brandingSettings"]["image"] = bs["image"]

    yt.channels().update(part="brandingSettings", body=body).execute()
    invalidate_channel_info_cache()

    # Verify via re-fetch
    verify = yt.channels().list(part="brandingSettings,snippet", mine=True).execute()["items"][0]
    v_desc = verify.get("brandingSettings", {}).get("channel", {}).get("description", "")
    v_kw = verify.get("brandingSettings", {}).get("channel", {}).get("keywords", "")

    ledger["channel_bio_updates"].append({
        "ts": _now_utc().isoformat(),
        "old_description": old_desc,
        "new_description": v_desc,
        "old_keywords": old_kw,
        "new_keywords": v_kw,
    })
    _save_json(LEDGER_PATH, ledger)
    print(json.dumps({
        "ok": v_desc.strip() == new_desc.strip(),
        "old_description": old_desc,
        "verified_description": v_desc,
        "verified_keywords": v_kw,
    }, ensure_ascii=False, indent=2))
    return 0


def _write_pending_comments_md(items: list[dict[str, Any]]) -> None:
    lines = [
        "# Pending Pinned Funnel Comments (@tsaotsao64)",
        "",
        "OAuth token currently lacks `youtube.force-ssl` scope, so these mission-driven pinned comments are queued cleanly for 1-click copy-paste (all new uploads also embed the funnel link directly in the video description).",
        "",
    ]
    for idx, it in enumerate(items, 1):
        lines.extend([
            f"## {idx}. [{it['video_id']}]({it['video_url']})",
            f"- **Studio Comments**: {it['studio_comments_url']}",
            f"- **Queued**: {it['queued_at']}",
            f"- **Reason**: {it['reason']}",
            "",
            "```text",
            it["text"],
            "```",
            "",
        ])
    PENDING_COMMENTS_MD.parent.mkdir(parents=True, exist_ok=True)
    PENDING_COMMENTS_MD.write_text("\n".join(lines), encoding="utf-8")


def _queue_pending_comment(vid: str, text: str, reason: str) -> dict[str, Any]:
    items = _load_json(PENDING_COMMENTS_JSON, [])
    if not isinstance(items, list):
        items = []
    entry = {
        "video_id": vid,
        "video_url": f"https://www.youtube.com/watch?v={vid}",
        "studio_comments_url": f"https://studio.youtube.com/video/{vid}/comments",
        "text": text,
        "reason": reason,
        "queued_at": _now_tpe().isoformat(),
        "status": "pending",
    }
    updated = False
    for i, it in enumerate(items):
        if it.get("video_id") == vid:
            items[i] = entry
            updated = True
            break
    if not updated:
        items.append(entry)
    _save_json(PENDING_COMMENTS_JSON, items)
    _write_pending_comments_md(items)
    return entry


def cmd_flush_comments(_args: argparse.Namespace) -> int:
    items = _load_json(PENDING_COMMENTS_JSON, [])
    if not isinstance(items, list) or not items:
        print(json.dumps({"ok": True, "posted": 0, "remaining": 0, "message": "No pending comments."}))
        return 0

    token_file = ROOT / "data" / "youtube" / "token.json"
    token_scopes: list[str] = []
    if token_file.is_file():
        try:
            token_scopes = list(json.loads(token_file.read_text(encoding="utf-8")).get("scopes") or [])
        except Exception:
            token_scopes = []
    if "https://www.googleapis.com/auth/youtube.force-ssl" not in token_scopes:
        print(json.dumps({
            "ok": False,
            "needs_reauth": True,
            "pending_count": len(items),
            "message": "youtube.force-ssl is now added to core/youtube_uploader.py SCOPES — click Re-authorize once more to grant commentThreads permission.",
        }, ensure_ascii=False, indent=2))
        return 0

    cfg = _load_json(CONFIG_PATH, {})
    channel_id = cfg.get("channel_id") or "UC3ONvFTxvV9jtL6TYmIm4dA"
    ledger = _load_ledger()
    yt = _require_yt()
    remaining: list[dict[str, Any]] = []
    posted = 0
    skipped = 0

    for it in items:
        vid = str(it.get("video_id") or "").strip()
        text = normalize_to_taiwan_mandarin(str(it.get("text") or "").strip())
        if not vid or not text:
            continue
        if vid in ledger["comments_posted"]:
            skipped += 1
            continue
        try:
            threads = yt.commentThreads().list(part="snippet", videoId=vid, maxResults=50, order="time").execute()
            already = False
            for th in threads.get("items", []):
                top = th.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
                if (top.get("authorChannelId") or {}).get("value") == channel_id:
                    ledger["comments_posted"][vid] = {
                        "comment_id": th["id"],
                        "ts": _now_utc().isoformat(),
                        "text": top.get("textOriginal", ""),
                        "source": "detected_existing",
                    }
                    already = True
                    skipped += 1
                    break
            if already:
                continue
            res = yt.commentThreads().insert(
                part="snippet",
                body={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": text}}}},
            ).execute()
            ledger["comments_posted"][vid] = {
                "comment_id": res.get("id"),
                "ts": _now_utc().isoformat(),
                "text": text,
                "source": "autopilot_flushed",
            }
            posted += 1
        except Exception as exc:
            it["last_error"] = str(exc)
            remaining.append(it)

    _save_json(LEDGER_PATH, ledger)
    _save_json(PENDING_COMMENTS_JSON, remaining)
    _write_pending_comments_md(remaining)
    print(json.dumps({
        "ok": True,
        "posted": posted,
        "skipped": skipped,
        "remaining": len(remaining),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_post_comment(args: argparse.Namespace) -> int:
    cfg = _load_json(CONFIG_PATH, {})
    channel_id = cfg.get("channel_id") or "UC3ONvFTxvV9jtL6TYmIm4dA"
    ledger = _load_ledger()
    vid = args.video_id.strip()
    text = normalize_to_taiwan_mandarin(args.text.strip())
    if not vid or not text:
        raise ValueError("video-id and text are required")

    if vid in ledger["comments_posted"] and not args.force:
        print(json.dumps({"skipped": True, "reason": "already_in_ledger", "video_id": vid}, ensure_ascii=False))
        return 0

    token_file = ROOT / "data" / "youtube" / "token.json"
    token_scopes: list[str] = []
    if token_file.is_file():
        try:
            token_scopes = list(json.loads(token_file.read_text(encoding="utf-8")).get("scopes") or [])
        except Exception:
            token_scopes = []
    if "https://www.googleapis.com/auth/youtube.force-ssl" not in token_scopes:
        queued = _queue_pending_comment(vid, text, "missing youtube.force-ssl OAuth scope")
        print(json.dumps({"ok": True, "queued": True, **queued}, ensure_ascii=False, indent=2))
        return 0

    yt = _require_yt()
    # Check live comments on the video to avoid duplicate channel comments
    try:
        threads = yt.commentThreads().list(
            part="snippet", videoId=vid, maxResults=50, order="time"
        ).execute()
        for it in threads.get("items", []):
            top = it.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
            author_cid = (top.get("authorChannelId") or {}).get("value")
            if author_cid == channel_id and not args.force:
                existing_txt = top.get("textOriginal", "")
                ledger["comments_posted"][vid] = {
                    "comment_id": it["id"],
                    "ts": _now_utc().isoformat(),
                    "text": existing_txt,
                    "source": "detected_existing",
                }
                _save_json(LEDGER_PATH, ledger)
                print(json.dumps({"skipped": True, "reason": "channel_already_commented", "video_id": vid, "existing": existing_txt[:80]}, ensure_ascii=False))
                return 0
    except Exception as exc:
        if "insufficientPermissions" in str(exc) or "403" in str(exc):
            queued = _queue_pending_comment(vid, text, f"HTTP 403 insufficientPermissions on commentThreads.list")
            print(json.dumps({"ok": True, "queued": True, **queued}, ensure_ascii=False, indent=2))
            return 0
        print(f"Warning: could not list existing comments for {vid}: {exc}", file=sys.stderr)

    try:
        res = yt.commentThreads().insert(
            part="snippet",
            body={
                "snippet": {
                    "videoId": vid,
                    "topLevelComment": {
                        "snippet": {
                            "textOriginal": text,
                        }
                    },
                }
            },
        ).execute()
    except Exception as exc:
        if "insufficientPermissions" in str(exc) or "403" in str(exc):
            queued = _queue_pending_comment(vid, text, "HTTP 403 insufficientPermissions on commentThreads.insert")
            print(json.dumps({"ok": True, "queued": True, **queued}, ensure_ascii=False, indent=2))
            return 0
        raise

    cid = res.get("id")
    ledger["comments_posted"][vid] = {
        "comment_id": cid,
        "ts": _now_utc().isoformat(),
        "text": text,
        "source": "autopilot_inserted",
    }
    _save_json(LEDGER_PATH, ledger)
    print(json.dumps({"ok": True, "video_id": vid, "comment_id": cid, "text": text}, ensure_ascii=False, indent=2))
    return 0


def cmd_optimize_48h(args: argparse.Namespace) -> int:
    cfg = _load_json(CONFIG_PATH, {})
    cutoff_date = str(cfg.get("personal_video_cutoff_date") or "2026-10-01")
    ledger = _load_ledger()
    yt = _require_yt()
    vid = args.video_id.strip()
    new_title = normalize_to_taiwan_mandarin(args.new_title.strip())

    vr = yt.videos().list(part="snippet,statistics,status,contentDetails", id=vid).execute()
    items = vr.get("items") or []
    if not items:
        raise ValueError(f"Video {vid} not found")
    v = items[0]
    sn = dict(v.get("snippet") or {})
    st = v.get("statistics") or {}
    cd = v.get("contentDetails") or {}
    old_title = sn.get("title") or ""
    pub_iso = sn.get("publishedAt") or ""
    pub_date = pub_iso[:10]
    dur_s = _parse_iso_duration(cd.get("duration", ""))
    is_short = (0 < dur_s <= 180) and ("#shorts" in new_title.lower() or "#shorts" in old_title.lower() or dur_s <= 65)

    # Guardrail 1: never touch pre-cutoff personal/family videos
    if pub_date < cutoff_date:
        raise RuntimeError(f"BLOCKED: {vid} published {pub_date} is before cutoff {cutoff_date} (protected personal catalog).")

    # Guardrail 2: enforce >= 48h age
    pub_dt = datetime.fromisoformat(pub_iso.replace("Z", "+00:00"))
    age_h = (_now_utc() - pub_dt).total_seconds() / 3600.0
    if age_h < 48.0:
        raise RuntimeError(f"BLOCKED: {vid} is only {age_h:.1f}h old (< 48h Check-4 discipline).")

    # Guardrail 3: enforce >= 48h since last experiment on this video
    for exp in ledger.get("experiments_48h", []):
        if exp.get("video_id") == vid:
            edit_dt = datetime.fromisoformat(exp["changed_at"].replace("Z", "+00:00"))
            since_h = (_now_utc() - edit_dt).total_seconds() / 3600.0
            if since_h < 48.0:
                raise RuntimeError(f"BLOCKED: {vid} was edited {since_h:.1f}h ago (< 48h cooldown).")

    # Guardrail 4: verify mobile title safe width (check body excluding #Shorts)
    body_for_check = re.sub(r"\s*#shorts\b", "", new_title, flags=re.IGNORECASE).strip()
    mob = audit_mobile_title(body_for_check, is_short=is_short)
    if mob["display_units"] > MOBILE_TITLE_SAFE_UNITS:
        raise RuntimeError(
            f"BLOCKED: title too wide for mobile ({mob['display_units']} > {MOBILE_TITLE_SAFE_UNITS}): {new_title}"
        )

    if old_title == new_title:
        print(json.dumps({"skipped": True, "reason": "title_unchanged", "video_id": vid}, ensure_ascii=False))
        return 0

    views_before = int(st.get("viewCount") or 0)
    sn["title"] = new_title
    yt.videos().update(part="snippet", body={"id": vid, "snippet": sn}).execute()

    exp = {
        "video_id": vid,
        "changed_at": _now_utc().isoformat(),
        "variable": "title",
        "old_value": old_title,
        "new_value": new_title,
        "views_before": views_before,
        "mobile_units": mob["display_units"],
        "reason": args.reason or "48h+ single-variable mobile title optimization",
    }
    ledger["experiments_48h"].append(exp)
    if vid in ledger["videos"]:
        ledger["videos"][vid]["title"] = new_title
    _save_json(LEDGER_PATH, ledger)
    print(json.dumps({"ok": True, **exp}, ensure_ascii=False, indent=2))
    return 0


def cmd_next_slot(_args: argparse.Namespace) -> int:
    cfg = _load_json(CONFIG_PATH, {})
    ledger = _load_ledger()
    cal = _load_json(CALENDAR_PATH, [])
    today_tpe = _now_tpe().strftime("%Y-%m-%d")

    quota = cfg.get("daily_quota") or {"shorts": 2, "long": 1}
    today_pubs = [p for p in ledger.get("published_log", []) if p.get("date_tpe") == today_tpe]
    shorts_done = sum(1 for p in today_pubs if p.get("kind") == "short")
    longs_done = sum(1 for p in today_pubs if p.get("kind") == "long")

    remaining_shorts = max(0, int(quota.get("shorts", 2)) - shorts_done)
    remaining_longs = max(0, int(quota.get("long", 1)) - longs_done)

    planned = sorted([c for c in cal if c.get("status") == "planned"], key=lambda x: x.get("priority", 999))
    next_item = None
    if remaining_shorts > 0:
        next_item = next((c for c in planned if c.get("kind") == "short"), None)
    if next_item is None and remaining_longs > 0:
        next_item = next((c for c in planned if c.get("kind") == "long"), None)

    print(json.dumps({
        "date_tpe": today_tpe,
        "quota": quota,
        "published_today": {"shorts": shorts_done, "long": longs_done},
        "remaining_today": {"shorts": remaining_shorts, "long": remaining_longs},
        "planned_backlog_count": len(planned),
        "needs_refill": len(planned) < 10,
        "next_item": next_item,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_mark_published(args: argparse.Namespace) -> int:
    ledger = _load_ledger()
    cal = _load_json(CALENDAR_PATH, [])
    now_tpe = _now_tpe()
    today_tpe = now_tpe.strftime("%Y-%m-%d")

    matched = None
    for item in cal:
        if item.get("id") == args.calendar_id:
            item["status"] = "published"
            item["youtube_video_id"] = args.video_id
            item["project_id"] = args.project_id
            item["published_at"] = _now_utc().isoformat()
            item["title"] = args.title
            matched = item
            break
    _save_json(CALENDAR_PATH, cal)

    entry = {
        "calendar_id": args.calendar_id,
        "project_id": args.project_id,
        "video_id": args.video_id,
        "kind": args.kind,
        "pillar": (matched or {}).get("pillar") or args.pillar or "tech_ai",
        "title": args.title,
        "date_tpe": today_tpe,
        "published_at": _now_utc().isoformat(),
        "url": f"https://www.youtube.com/watch?v={args.video_id}",
    }
    ledger["published_log"].append(entry)
    ledger["videos"][args.video_id] = {
        **ledger["videos"].get(args.video_id, {}),
        "id": args.video_id,
        "title": args.title,
        "is_short": args.kind == "short",
        "pillar": entry["pillar"],
        "project_id": args.project_id,
        "published_at": entry["published_at"],
        "pub_date": today_tpe,
        "privacy": "public",
    }
    _save_json(LEDGER_PATH, ledger)
    print(json.dumps({"ok": True, "entry": entry}, ensure_ascii=False, indent=2))
    return 0


def cmd_refill_calendar(_args: argparse.Namespace) -> int:
    from agents.trend_researcher import discover_trending_topic

    cal = _load_json(CALENDAR_PATH, [])
    existing_topics = [str(c.get("topic") or c.get("title") or "") for c in cal]
    planned_count = sum(1 for c in cal if c.get("status") == "planned")
    if planned_count >= 10:
        print(json.dumps({"skipped": True, "planned_count": planned_count}, ensure_ascii=False))
        return 0
    item = discover_trending_topic(exclude_topics=existing_topics)
    next_idx = len(cal) + 1
    next_prio = max((c.get("priority", 0) for c in cal), default=0) + 1
    ts = datetime.now().strftime("%m%d%H%M")
    new_long = {
        "id": f"cal_{next_idx:03d}",
        "priority": next_prio,
        "kind": "long",
        "pillar": "tech_ai" if any(k in (item.get("category") or "") for k in ("科技", "AI", "半導體", "太空", "能源", "運算", "通訊")) else "science_geopolitics",
        "project_id": f"trend_long_{ts}_ap",
        "pipeline": "explainer_video_3d",
        "title": item["topic"][:32],
        "topic": item["topic"],
        "category_id": "28",
        "status": "planned",
        "proof": item.get("proof"),
        "youtube_video_id": None,
        "published_at": None,
    }
    cal.append(new_long)
    _save_json(CALENDAR_PATH, cal)
    print(json.dumps({"ok": True, "added": new_long}, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="YouTube Channel Autopilot for @tsaotsao64")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("snapshot")
    sub.add_parser("update-channel-bio")

    pc = sub.add_parser("post-comment")
    pc.add_argument("--video-id", required=True)
    pc.add_argument("--text", required=True)
    pc.add_argument("--force", action="store_true")

    po = sub.add_parser("optimize-48h")
    po.add_argument("--video-id", required=True)
    po.add_argument("--new-title", required=True)
    po.add_argument("--reason", default="")

    sub.add_parser("next-slot")

    pm = sub.add_parser("mark-published")
    pm.add_argument("--calendar-id", required=True)
    pm.add_argument("--project-id", required=True)
    pm.add_argument("--video-id", required=True)
    pm.add_argument("--kind", choices=["short", "long"], required=True)
    pm.add_argument("--title", required=True)
    pm.add_argument("--pillar", default="tech_ai")

    sub.add_parser("refill-calendar")
    sub.add_parser("flush-comments")

    args = p.parse_args()
    dispatch = {
        "snapshot": cmd_snapshot,
        "update-channel-bio": cmd_update_channel_bio,
        "post-comment": cmd_post_comment,
        "optimize-48h": cmd_optimize_48h,
        "next-slot": cmd_next_slot,
        "mark-published": cmd_mark_published,
        "refill-calendar": cmd_refill_calendar,
        "flush-comments": cmd_flush_comments,
    }
    return dispatch[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
