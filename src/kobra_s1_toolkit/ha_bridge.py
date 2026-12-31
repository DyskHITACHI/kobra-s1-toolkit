"""Lightweight live REST API + responsive web dashboard for Kobra S1 & Home Assistant."""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CACHE_LOCK = threading.Lock()
CACHE: dict = {
    "online": False,
    "state": "offline",
    "filename": "",
    "progress_pct": 0.0,
    "current_layer": 0,
    "total_layers": 0,
    "eta_min": 0,
    "nozzle_temp": 0.0,
    "nozzle_target": 0.0,
    "bed_temp": 0.0,
    "bed_target": 0.0,
    "fan_pct": 0,
    "filament_m": 0.0,
    "updated_at": 0,
}


def poll_loop(moonraker_url: str, interval_s: float = 5.0) -> None:
    query = f"{moonraker_url.rstrip('/')}/printer/objects/query?print_stats&virtual_sdcard&extruder&heater_bed&fan"
    while True:
        try:
            with urllib.request.urlopen(query, timeout=4) as r:
                st = json.loads(r.read().decode("utf-8")).get("result", {}).get("status", {})
            ps = st.get("print_stats", {})
            vsd = st.get("virtual_sdcard", {})
            ext = st.get("extruder", {})
            bed = st.get("heater_bed", {})
            fan = st.get("fan", {})
            prog = float(vsd.get("progress", 0) or 0) * 100.0
            elapsed = float(ps.get("print_duration", 0) or 0)
            eta_min = int(max(0, (elapsed / (prog / 100.0) - elapsed) / 60)) if 1.0 < prog < 100.0 and elapsed > 10 else 0
            info = ps.get("info") or {}
            with CACHE_LOCK:
                CACHE.update({
                    "online": True,
                    "state": ps.get("state", "standby"),
                    "filename": ps.get("filename", ""),
                    "progress_pct": round(prog, 1),
                    "current_layer": int(info.get("current_layer") or 0),
                    "total_layers": int(info.get("total_layer") or 0),
                    "eta_min": eta_min,
                    "nozzle_temp": round(float(ext.get("temperature") or 0), 1),
                    "nozzle_target": round(float(ext.get("target") or 0), 1),
                    "bed_temp": round(float(bed.get("temperature") or 0), 1),
                    "bed_target": round(float(bed.get("target") or 0), 1),
                    "fan_pct": int(round(float(fan.get("speed") or 0) * 100)),
                    "filament_m": round(float(ps.get("filament_used") or 0) / 1000.0, 2),
                    "updated_at": int(time.time()),
                })
        except OSError:
            with CACHE_LOCK:
                CACHE["online"] = False
                CACHE["state"] = "offline"
        time.sleep(interval_s)


DASHBOARD_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kobra S1 Live Bridge</title>
<style>
body{font-family:system-ui,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:1.5rem}
.card{max-width:640px;margin:0 auto;background:#1e293b;border-radius:16px;padding:1.25rem;box-shadow:0 12px 30px #0006}
.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:.75rem;margin-top:1rem}
.stat{background:#0f172a;border-radius:10px;padding:.75rem}
.bar{height:10px;background:#334155;border-radius:99px;overflow:hidden;margin:.75rem 0}
.bar>div{height:100%;background:#38bdf8;transition:width .3s}
nav{text-align:right}
button{border:1px solid #7dd3fc;background:#0f172a;color:#fff;padding:.65rem 1rem;border-radius:9px;font:inherit;cursor:pointer}
button[aria-pressed=true]{background:#7dd3fc;color:#0f172a}
#fn{overflow-wrap:anywhere}
</style></head><body>
<div class="card">
  <nav aria-label="Language / Język">
    <button lang="en" aria-pressed="true" onclick="language(false)">English</button>
    <button lang="pl" aria-pressed="false" onclick="language(true)">Polski</button>
  </nav>
  <h2>Kobra S1 Bridge <span id="st">...</span></h2>
  <div id="fn">-</div>
  <div class="bar"><div id="pg" style="width:0%"></div></div>
  <div class="grid">
    <div class="stat"><span data-pl="Dysza">Nozzle</span>: <strong id="nz">-</strong></div>
    <div class="stat"><span data-pl="Stół">Bed</span>: <strong id="bd">-</strong></div>
    <div class="stat"><span data-pl="Postęp">Progress</span>: <strong id="pr">-</strong></div>
    <div class="stat"><span data-pl="Warstwy / pozostało">Layers / ETA</span>: <strong id="ly">-</strong></div>
  </div>
  <a id="guide" style="display:block;color:#7dd3fc;margin-top:1.25rem" href="/scan.html">Scan to CAD · LiDAR, photos and AI prompts →</a>
</div>
<script>
let polish=false, latest;
const labels=[...document.querySelectorAll('[data-pl]')].map(node=>[node,node.textContent]);
function language(pl){
  polish=pl;
  document.documentElement.lang=pl?'pl':'en';
  document.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.lang===document.documentElement.lang)));
  labels.forEach(([node,en])=>node.textContent=pl?node.dataset.pl:en);
  const link=document.getElementById('guide');
  link.href=pl?'/scan.html?lang=pl':'/scan.html';
  link.textContent=pl?'Od skanu do CAD · LiDAR, zdjęcia i prompty AI →':'Scan to CAD · LiDAR, photos and AI prompts →';
  if(latest) render(latest);
}
async function tick(){
  const d=await (await fetch('/api/status')).json();
  latest=d;
  render(d);
}
function render(d){
  const state=d.online?d.state:'offline';
  const names={offline:'brak połączenia',standby:'gotowa',printing:'drukuje',paused:'wstrzymano',complete:'ukończono',error:'błąd',cancelled:'anulowano'};
  st.textContent=polish?(names[state]||state):state;
  fn.textContent=d.filename||(polish?'Brak zadania':'Idle');
  pg.style.width=(d.progress_pct||0)+'%';
  nz.textContent=`${d.nozzle_temp} / ${d.nozzle_target} C`;
  bd.textContent=`${d.bed_temp} / ${d.bed_target} C`;
  pr.textContent=`${d.progress_pct}%`;
  ly.textContent=`${d.current_layer}/${d.total_layers} (${d.eta_min}m)`;
}
tick(); setInterval(tick,3000);
</script></body></html>"""


def make_handler(cam_path: Path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            if self.path == "/api/status":
                with CACHE_LOCK:
                    body = json.dumps(CACHE).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/api/camera.jpg":
                if cam_path.is_file():
                    data = cam_path.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    self.send_response(404)
                    self.end_headers()
            else:
                body = (Path(__file__).with_name("scan.html").read_bytes()
                        if self.path.split("?", 1)[0] == "/scan.html" else DASHBOARD_HTML.encode("utf-8"))
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)

        def log_message(self, fmt, *args):
            return

    return Handler


def main() -> int:
    port = int(os.environ.get("KOBRA_BRIDGE_PORT", "8787"))
    host = os.environ.get("KOBRA_BRIDGE_HOST", "0.0.0.0")
    moonraker = os.environ.get("KOBRA_MOONRAKER") or (f"http://{os.environ['KOBRA_IP']}:7125" if os.environ.get("KOBRA_IP") else "")
    cam_path = Path(os.environ.get("KOBRA_CAM_PATH", "./last_check.jpg"))
    if moonraker:
        threading.Thread(target=poll_loop, args=(moonraker,), daemon=True).start()
    print(f"kobra-ha-bridge listening on http://{host}:{port} (moonraker={moonraker or 'unset'})")
    ThreadingHTTPServer((host, port), make_handler(cam_path)).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
