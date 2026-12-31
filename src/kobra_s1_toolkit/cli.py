"""CLI for Anycubic Kobra S1 Combo (Rinkhals / Moonraker) with on-demand camera handoff and safe smart-plug power-off."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

MJPG_APP = "/useremain/rinkhals/.current/home/rinkhals/apps/30-mjpg-streamer/app.sh"


def get_config() -> dict[str, str]:
    printer_ip = os.environ.get("KOBRA_IP", "").strip()
    moonraker = os.environ.get("KOBRA_MOONRAKER", f"http://{printer_ip}:7125" if printer_ip else "").rstrip("/")
    ssh_key = os.environ.get("KOBRA_SSH_KEY", str(Path.home() / ".ssh" / "id_kobra_ed25519"))
    return {"printer_ip": printer_ip, "moonraker": moonraker, "ssh_key": ssh_key}


def camera_urls(printer_ip: str) -> list[str]:
    return [
        f"http://{printer_ip}:8080/?action=snapshot",
        f"http://{printer_ip}:4409/webcam/?action=snapshot",
        f"http://{printer_ip}/webcam/?action=snapshot",
    ]


def mr(method: str, path: str, data: bytes | None = None, headers: dict | None = None) -> dict:
    moonraker = get_config()["moonraker"]
    if not moonraker:
        raise RuntimeError("Missing KOBRA_IP or KOBRA_MOONRAKER environment variable.")
    req = urllib.request.Request(f"{moonraker}{path}", data=data, method=method, headers=headers or {})
    with urllib.request.urlopen(req, timeout=10) as r:
        body = r.read().decode("utf-8", "replace")
        return json.loads(body) if body else {}


def query_status() -> dict:
    info = mr("GET", "/printer/info").get("result", {})
    objs = mr(
        "GET",
        "/printer/objects/query?extruder&heater_bed&print_stats&virtual_sdcard&display_status",
    ).get("result", {}).get("status", {})
    return {"info": info, "status": objs}


def fmt_time(sec: float) -> str:
    sec = int(max(0, sec or 0))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m:02d}m {s:02d}s" if h else f"{m}m {s:02d}s"


def evaluate_safe_off(status_obj: dict, max_safe_temp: float = 50.0) -> tuple[bool, str]:
    """Return (allowed, reason) before cutting smart-plug power."""
    ext = status_obj.get("extruder", {})
    ps = status_obj.get("print_stats", {})
    temp = float(ext.get("temperature", 999))
    pstate = str(ps.get("state", "unknown")).lower()
    if pstate in ("printing", "paused"):
        return False, f"REFUSED: Print is currently {pstate}."
    if temp >= max_safe_temp:
        return False, f"REFUSED: Nozzle too hot ({temp:.1f} C >= {max_safe_temp:.0f} C)."
    return True, f"Safe to power off (nozzle {temp:.1f} C, state {pstate})."


def printer_ssh(remote_cmd: str, timeout: int = 20) -> subprocess.CompletedProcess:
    cfg = get_config()
    if not cfg["printer_ip"]:
        raise RuntimeError("Missing KOBRA_IP environment variable.")
    return subprocess.run(
        [
            "ssh",
            "-i", cfg["ssh_key"],
            "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=5",
            "-o", "StrictHostKeyChecking=accept-new",
            f"root@{cfg['printer_ip']}",
            remote_cmd,
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def fetch_snapshot_direct(timeout: float = 3.0) -> tuple[bytes, str] | None:
    ip = get_config()["printer_ip"]
    if not ip:
        return None
    for url in camera_urls(ip):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                img = r.read()
                if len(img) > 1000 and img[:2] == b"\xff\xd8":
                    return img, url
        except OSError:
            pass
    return None


def cmd_status(one_line: bool = False) -> None:
    cfg = get_config()
    try:
        d = query_status()
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Kobra S1 | OFFLINE | {exc}")
        raise SystemExit(1)

    info = d["info"]
    st = d["status"]
    ext = st.get("extruder", {})
    bed = st.get("heater_bed", {})
    ps = st.get("print_stats", {})
    vsd = st.get("virtual_sdcard", {})
    ds = st.get("display_status", {})

    prog = min(100.0, max(0.0, max(float(vsd.get("progress", 0) or 0), float(ds.get("progress", 0) or 0)) * 100.0))
    elapsed = float(ps.get("print_duration", 0) or 0)
    eta_str = ""
    if 1.0 < prog < 100.0 and elapsed > 10:
        eta_str = fmt_time(max(0.0, elapsed / (prog / 100.0) - elapsed))
    elif prog >= 100.0:
        eta_str = "0m 00s"

    layer_info = ps.get("info") or {}
    cur_l, tot_l = layer_info.get("current_layer"), layer_info.get("total_layer")
    fil_m = float(ps.get("filament_used", 0) or 0) / 1000.0
    count = int(prog * 24 / 100)
    bar = "[" + "#" * count + "-" * (24 - count) + "]"

    nt, ntg = ext.get("temperature"), ext.get("target")
    bt, btg = bed.get("temperature"), bed.get("target")
    fn = ps.get("filename") or ""
    pst = ps.get("state")

    if one_line:
        parts = [f"{pst}", f"nozzle {nt}/{ntg}C", f"bed {bt}/{btg}C"]
        if fn:
            parts.append(f"{bar} {prog:.1f}%")
            if tot_l:
                parts.append(f"L {cur_l}/{tot_l}")
            if eta_str:
                parts.append(f"ETA {eta_str}")
            parts.append(fn)
        print(" | ".join(parts))
        return

    print(f"Printer:   {info.get('device_type', 'Kobra S1')} @ {cfg['printer_ip'] or cfg['moonraker']}")
    print(f"State:     {info.get('state')} | Print: {pst}")
    print(f"Nozzle:    {nt} C (target {ntg} C)")
    print(f"Bed:       {bt} C (target {btg} C)")
    if fn:
        print(f"File:      {fn}")
        print(f"Progress:  {bar} {prog:.1f}% | Elapsed: {fmt_time(elapsed)}" + (f" | ETA: {eta_str}" if eta_str else ""))
        if tot_l:
            print(f"Layers:    {cur_l} / {tot_l}")
        if fil_m > 0:
            print(f"Filament:  {fil_m:.2f} m")


def cmd_cam(out_path: str) -> None:
    got = fetch_snapshot_direct(timeout=2.0)
    if got:
        img, url = got
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_bytes(img)
        print(f"OK {out_path} ({len(img)} bytes, direct) from {url}")
        return

    cfg = get_config()
    if not os.path.isfile(cfg["ssh_key"]):
        sys.stderr.write(f"ERROR: mjpg-streamer is off and SSH key {cfg['ssh_key']} is missing.\n")
        sys.exit(1)

    started_here = False
    try:
        r = printer_ssh(f"{MJPG_APP} start >/dev/null 2>&1")
        if r.returncode != 0:
            sys.stderr.write(f"ERROR: Could not start mjpg-streamer: {r.stderr.strip()}\n")
            sys.exit(1)
        started_here = True

        deadline = time.time() + 10.0
        while time.time() < deadline:
            got = fetch_snapshot_direct(timeout=2.5)
            if got:
                img, _url = got
                Path(out_path).parent.mkdir(parents=True, exist_ok=True)
                Path(out_path).write_bytes(img)
                print(f"OK {out_path} ({len(img)} bytes, on-demand) — gkcam restored")
                return
            time.sleep(0.5)
        sys.stderr.write("ERROR: Timed out waiting for on-demand camera frame.\n")
        sys.exit(1)
    finally:
        if started_here:
            restore_sh = (
                f"{MJPG_APP} stop >/dev/null 2>&1 || true\n"
                "sleep 1\n"
                "killall -9 gkcam 2>/dev/null || true\n"
                "P=$(ps | awk '/gkapi/{print $1; exit}')\n"
                "LD=$(tr '\\0' '\\n' < /proc/$P/environ 2>/dev/null | grep '^LD_LIBRARY_PATH=' | cut -d= -f2-)\n"
                "cd /userdata/app/gk\n"
                "LD_LIBRARY_PATH=\"${LD:-/userdata/app/gk:/ac_lib/lib/third_lib:/lib:/usr/lib:/oem/usr/lib:/oem/lib}\" "
                "nohup ./gkcam >/tmp/gkcam-restart.log 2>&1 </dev/null &\n"
                "sleep 1\n"
            )
            subprocess.run(
                [
                    "ssh", "-i", cfg["ssh_key"],
                    "-o", "BatchMode=yes",
                    "-o", "ConnectTimeout=5",
                    "-o", "StrictHostKeyChecking=accept-new",
                    f"root@{cfg['printer_ip']}",
                    "sh -s",
                ],
                input=restore_sh,
                text=True,
                timeout=25,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )


def _ha_plug(action: str) -> tuple[bool, str]:
    ha_url = os.environ.get("HA_URL", "").rstrip("/")
    entity = os.environ.get("HA_PLUG_ENTITY", "switch.printer_plug")
    token = os.environ.get("HA_TOKEN", "").strip()
    token_file = os.environ.get("HA_TOKEN_FILE", "")
    if not token and token_file and os.path.isfile(token_file):
        token = Path(token_file).read_text(encoding="utf-8").strip()
    if not ha_url or not token:
        return False, "Missing HA_URL or HA_TOKEN / HA_TOKEN_FILE."
    if action == "status":
        req = urllib.request.Request(f"{ha_url}/api/states/{entity}", headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return True, json.loads(r.read().decode("utf-8")).get("state", "unknown")
    payload = json.dumps({"entity_id": entity}).encode("utf-8")
    req = urllib.request.Request(
        f"{ha_url}/api/services/switch/turn_{action}",
        data=payload,
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return True, f"HTTP {r.status}"


def cmd_safe_off() -> None:
    try:
        ok, st = _ha_plug("status")
        if ok and st.lower() == "off":
            print("Smart plug is already off.")
            return
    except OSError:
        pass

    try:
        d = query_status()
    except (OSError, ValueError, RuntimeError) as exc:
        sys.stderr.write(f"REFUSED: Cannot reach Moonraker to verify nozzle temp ({exc}).\n")
        sys.exit(2)

    allowed, reason = evaluate_safe_off(d["status"], max_safe_temp=float(os.environ.get("KOBRA_SAFE_OFF_TEMP", "50")))
    if not allowed:
        sys.stderr.write(reason + "\n")
        sys.exit(2)

    ok, msg = _ha_plug("off")
    if not ok:
        sys.stderr.write(f"ERROR: {msg}\n")
        sys.exit(2)
    print(f"{reason} Power off sent ({msg}).")


def cmd_upload(file_path: str, start: bool = False) -> None:
    if not os.path.isfile(file_path):
        sys.stderr.write(f"File not found: {file_path}\n")
        sys.exit(2)
    boundary = "----KobraUploadBoundary7MA4YWxkTrZu0gW"
    fname = os.path.basename(file_path)
    fdata = Path(file_path).read_bytes()
    parts = [
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="file"; filename="{fname}"\r\n'.encode(),
        b"Content-Type: application/octet-stream\r\n\r\n",
        fdata,
        b"\r\n",
    ]
    if start:
        parts += [
            f"--{boundary}\r\n".encode(),
            b'Content-Disposition: form-data; name="print"\r\n\r\ntrue\r\n',
        ]
    parts.append(f"--{boundary}--\r\n".encode())
    res = mr(
        "POST",
        "/server/files/upload",
        data=b"".join(parts),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    print(json.dumps(res, indent=2))


def main() -> int:
    usage = "Usage: kobra <status|watch|live|cam [out.jpg]|upload <file>|print <file>|pause|resume|cancel|safe-off>"
    if len(sys.argv) < 2:
        print(usage)
        return 2
    cmd = sys.argv[1].lower()
    if cmd == "status":
        cmd_status(one_line=False)
    elif cmd == "watch":
        cmd_status(one_line=True)
    elif cmd == "live":
        try:
            while True:
                try:
                    cmd_status(one_line=True)
                except SystemExit:
                    pass
                sys.stdout.flush()
                time.sleep(10)
        except KeyboardInterrupt:
            return 0
    elif cmd == "cam":
        cmd_cam(sys.argv[2] if len(sys.argv) >= 3 else "last_cam.jpg")
    elif cmd == "upload" and len(sys.argv) >= 3:
        cmd_upload(sys.argv[2], start=False)
    elif cmd == "print" and len(sys.argv) >= 3:
        arg = sys.argv[2]
        if os.path.isfile(arg):
            cmd_upload(arg, start=True)
        else:
            print(json.dumps(mr("POST", f"/printer/print/start?filename={urllib.parse.quote(arg)}"), indent=2))
    elif cmd in ("pause", "resume", "cancel"):
        print(json.dumps(mr("POST", f"/printer/print/{cmd}"), indent=2))
    elif cmd == "safe-off":
        cmd_safe_off()
    else:
        print(usage)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
