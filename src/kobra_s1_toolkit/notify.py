"""Send 3D-printer alerts via Home Assistant mobile push and/or SMTP with snapshot attachment."""

from __future__ import annotations

import argparse
import email.message
import json
import mimetypes
import os
import smtplib
import sys
import urllib.request
from pathlib import Path


def send_ha_push(title: str, message: str) -> None:
    ha_url = os.environ.get("HA_URL", "").rstrip("/")
    service = os.environ.get("HA_NOTIFY_SERVICE", "").strip()
    token = os.environ.get("HA_TOKEN", "").strip()
    token_file = os.environ.get("HA_TOKEN_FILE", "")
    if not token and token_file and os.path.isfile(token_file):
        token = Path(token_file).read_text(encoding="utf-8").strip()
    if not ha_url or not service or not token:
        sys.stderr.write("HA push skipped: set HA_URL, HA_NOTIFY_SERVICE, and HA_TOKEN/HA_TOKEN_FILE.\n")
        return
    payload = {"title": title, "message": message}
    printer_url = os.environ.get("KOBRA_MAINSAIL_URL", "")
    if printer_url:
        payload["data"] = {"url": printer_url}
    req = urllib.request.Request(
        f"{ha_url}/api/services/notify/{service}",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        r.read()
    print(f"HA push sent via notify.{service}")


def send_smtp(subject: str, body: str, image_path: str | None = None) -> None:
    smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.environ.get("SMTP_PORT", "465"))
    mail_from = os.environ.get("SMTP_FROM", "")
    mail_to = os.environ.get("SMTP_TO", mail_from)
    password = os.environ.get("SMTP_PASSWORD", "")
    pass_file = os.environ.get("SMTP_PASSWORD_FILE", "")
    if not password and pass_file and os.path.isfile(pass_file):
        password = Path(pass_file).read_text(encoding="utf-8").strip()
    if not mail_from or not mail_to or not password:
        sys.stderr.write("SMTP skipped: set SMTP_FROM, SMTP_TO, and SMTP_PASSWORD/SMTP_PASSWORD_FILE.\n")
        return
    msg = email.message.EmailMessage()
    msg["Subject"] = subject
    msg["From"] = mail_from
    msg["To"] = mail_to
    msg.set_content(body)
    if image_path and os.path.isfile(image_path):
        ctype, _ = mimetypes.guess_type(image_path)
        maintype, subtype = (ctype or "image/jpeg").split("/", 1)
        msg.add_attachment(Path(image_path).read_bytes(), maintype=maintype, subtype=subtype, filename=os.path.basename(image_path))
    with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15) as smtp:
        smtp.login(mail_from, password)
        smtp.send_message(msg)
    print(f"SMTP alert sent to {mail_to}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Send Kobra S1 alerts via Home Assistant and/or SMTP")
    ap.add_argument("--title", required=True)
    ap.add_argument("--message", required=True)
    ap.add_argument("--image", default="")
    ap.add_argument("--channel", choices=["all", "ha", "smtp"], default="all")
    args = ap.parse_args()
    if args.channel in ("all", "ha"):
        send_ha_push(args.title, args.message)
    if args.channel in ("all", "smtp"):
        send_smtp(args.title, args.message, args.image or None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
