"""Application entry point: launches the web dashboard or CLI automated pipeline."""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from core.config import ROOT
from core.hardware import detect_system
from core.logging_setup import log, setup_logging
from core.pipeline import get_pipeline
from core.project_manager import Project


if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def print_banner(status: dict) -> None:
    print("=" * 60)
    print("   LOCAL-FIRST AI YOUTUBE VIDEO GENERATOR")
    print("=" * 60)
    print(f"OS:     {status['os']}")
    print(f"CPU:    {status['cpu']}")
    print(f"RAM:    {status['ram_avail_gb']} GB free / {status['ram_gb']} GB total")
    print(f"GPU:    {status['gpu']} ({status['vram_gb']} GB VRAM)")
    print(f"FFmpeg: {'[OK] Present (' + status['ffmpeg_path'] + ')' if status['ffmpeg'] else '[X] Missing'}")
    print(f"AMF:    {'[OK] Hardware accelerated' if status['h264_amf'] else '[X] CPU fallback (libx264)'}")
    print(f"Comfy:  {'[OK] Online (' + status['comfyui_device'] + ')' if status['comfyui'] else '[X] Offline (placeholder fallback)'}")
    print(f"Ollama: {'[OK] Online (' + str(len(status['ollama_models'])) + ' models)' if status['ollama'] else '[X] Offline'}")
    print("=" * 60)


def run_cli(topic: str, duration: float, language: str, voice: str, style: str, ai_pct: float) -> None:
    print(f"\n[+] Creating project for topic: '{topic}' ({duration} mins)...")
    overrides = {
        "video": {
            "duration_minutes": duration,
            "language": language,
            "visual_style": style,
        },
        "animation": {
            "ai_video_percentage": ai_pct,
        },
        "voice_profile": voice,
    }
    p = Project.create(topic=topic, overrides=overrides)
    pipeline = get_pipeline(p)
    pipeline.run()

    final_path = p.abs(p.data.outputs.get("final"))
    print("\n" + "=" * 60)
    print(" VIDEO GENERATION COMPLETE!")
    print(f" Final MP4: {final_path}")
    print("=" * 60)


def _listening_pids_on_port(port: int) -> set[int]:
    """Return PIDs currently bound/listening on the given TCP port."""
    pids: set[int] = set()
    try:
        import psutil
        for conn in psutil.net_connections(kind="inet"):
            if (
                conn.laddr
                and conn.laddr.port == port
                and not conn.raddr
                and conn.status in (psutil.CONN_LISTEN, psutil.CONN_NONE)
                and conn.pid
            ):
                pids.add(int(conn.pid))
        return pids
    except Exception:
        pass

    if sys.platform == "win32":
        try:
            out = subprocess.check_output(
                ["netstat", "-ano", "-p", "TCP"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 5 and parts[3].upper() in ("LISTENING", "BOUND"):
                    local_addr = parts[1]
                    if local_addr.rsplit(":", 1)[-1] == str(port):
                        try:
                            pids.add(int(parts[4]))
                        except ValueError:
                            pass
        except Exception:
            pass
    return pids


def _is_port_free(port: int, host: str = "127.0.0.1", ignore_pids: set[int] | None = None) -> bool:
    remaining = _listening_pids_on_port(port) - (ignore_pids or {os.getpid()})
    if remaining:
        return False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def stop_existing_backend(port: int, timeout_s: float = 5.0) -> None:
    """Stop any existing backend server listening on `port` so the launcher always restarts fresh."""
    pids = _listening_pids_on_port(port)
    if not pids:
        return

    protected_pids: set[int] = {os.getpid()}
    try:
        import psutil
        cur = psutil.Process(os.getpid())
        for ancestor in cur.parents():
            protected_pids.add(ancestor.pid)
    except Exception:
        psutil = None

    pids -= protected_pids
    if not pids:
        return

    root_targets: dict[int, object] = {}
    if psutil is not None:
        for pid in pids:
            try:
                proc = psutil.Process(pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            target = proc
            try:
                parent = proc.parent()
                if parent and parent.pid not in protected_pids:
                    pname = (parent.name() or "").lower()
                    pcmd = " ".join(parent.cmdline() or []).lower()
                    if "python" in pname and any(tok in pcmd for tok in ("app.py", "uvicorn", "api_server")):
                        target = parent
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            root_targets[target.pid] = target

        if not root_targets:
            return

        pid_list = ", ".join(str(p) for p in sorted(root_targets))
        print(f"\n[*] Found existing backend server on port {port} (PID: {pid_list}). Restarting...", flush=True)
        log.info("Restarting existing backend server on port %s (PIDs: %s)", port, pid_list)

        to_wait = []
        for target in root_targets.values():
            try:
                children = target.children(recursive=True)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                children = []
            for p in [*children, target]:
                if p.pid in protected_pids:
                    continue
                try:
                    p.terminate()
                    to_wait.append(p)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

        _, alive = psutil.wait_procs(to_wait, timeout=min(3.0, timeout_s))
        for p in alive:
            try:
                p.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        if alive:
            psutil.wait_procs(alive, timeout=2.0)

        if sys.platform == "win32" and not _is_port_free(port, ignore_pids=protected_pids):
            for pid in root_targets:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
    else:
        pid_list = ", ".join(str(p) for p in sorted(pids))
        print(f"\n[*] Found existing backend server on port {port} (PID: {pid_list}). Restarting...", flush=True)
        for pid in pids:
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if _is_port_free(port, ignore_pids=protected_pids):
            print(f"[+] Previous backend server on port {port} stopped.", flush=True)
            return
        time.sleep(0.15)
    log.warning("Port %s still appears busy after waiting %.1fs", port, timeout_s)


def main():
    setup_logging()
    status = detect_system()
    print_banner(status)

    parser = argparse.ArgumentParser(description="Local-First AI Video Generator")
    parser.add_argument("--cli", action="store_true", help="Run directly from CLI without web UI")
    parser.add_argument("--topic", type=str, default="Why Wi-Fi becomes slow in crowded airports", help="Video topic")
    parser.add_argument("--duration", type=float, default=10.0, help="Duration in minutes (e.g. 10 or 0.5)")
    parser.add_argument("--language", type=str, default="English", help="Narration language")
    parser.add_argument("--voice", type=str, default="default_local", help="Voice profile name")
    parser.add_argument("--style", type=str, default="cinematic_documentary", help="Visual style")
    parser.add_argument("--ai-video", type=float, default=10.0, help="Percentage of scenes with AI video (0-20)")
    parser.add_argument("--port", type=int, default=8000, help="Web server port")
    parser.add_argument("--no-browser", action="store_true", help="Do not open web browser automatically")

    args = parser.parse_args()

    if args.cli:
        run_cli(args.topic, args.duration, args.language, args.voice, args.style, args.ai_video)
    else:
        import uvicorn
        stop_existing_backend(args.port)
        url = f"http://127.0.0.1:{args.port}"
        print(f"\n[+] Starting Web Dashboard at {url}")
        if not args.no_browser:
            import threading
            threading.Timer(1.5, lambda: webbrowser.open(url)).start()
        watch_dirs = [
            str(ROOT / "core"),
            str(ROOT / "generators"),
            str(ROOT / "api_routes"),
            str(ROOT / "providers"),
            str(ROOT / "rendering"),
            str(ROOT / "ui"),
        ]
        exclude_patterns = [
            "projects/*",
            "data/*",
            "logs/*",
            "cache/*",
            "temp/*",
            "tmp/*",
            "*.mp3",
            "*.mp4",
            "*.wav",
            "*.png",
            "*.jpg",
            "*.webm",
            "*.json",
            ".venv*",
            "node_modules*",
        ]
        uvicorn.run(
            "api_server:app",
            host="127.0.0.1",
            port=args.port,
            reload=True,
            reload_dirs=watch_dirs,
            reload_excludes=exclude_patterns,
            log_level="info",
        )


if __name__ == "__main__":
    main()
