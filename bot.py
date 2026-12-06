
import os
import imaplib
import email
import re
import hashlib
import requests

from bs4 import BeautifulSoup
from email.header import decode_header

GMAIL = os.environ["GMAIL_ADDRESS"]
PASSWORD = os.environ["GMAIL_APP_PASSWORD"]
WEBHOOK = os.environ["DISCORD_WEBHOOK_URL"]

MAX_PRICE = 500

def decode(value):
    if not value:
        return ""
    result = ""
    for part, enc in decode_header(value):
        if isinstance(part, bytes):
            result += part.decode(enc or "utf-8", errors="replace")
        else:
            result += part
    return result

def send_discord(title, price, url):
    requests.post(
        WEBHOOK,
        json={
            "embeds": [{
                "title": "🔥 RTX 4070 Ti trouvée !",
                "description": (
                    f"**{title}**\n"
                    f"💰 **{price} €**\n\n"
                    f"[Voir l'annonce]({url})"
                ),
                "color": 5763719
            }]
        },
        timeout=20
    ).raise_for_status()

def main():
    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    mail.login(GMAIL, PASSWORD)
    mail.select("INBOX")

    status, data = mail.search(None, "UNSEEN")

    for mail_id in data[0].split():
        status, content = mail.fetch(mail_id, "(RFC822)")
        if status != "OK":
            continue

        msg = email.message_from_bytes(content[0][1])
        sender = decode(msg.get("From", "")).lower()

        if "leboncoin" not in sender:
            continue

        html = ""
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                raw = part.get_payload(decode=True)
                if raw:
                    html = raw.decode(
                        part.get_content_charset() or "utf-8",
                        errors="replace"
                    )
                    break

        soup = BeautifulSoup(html, "html.parser")

        for link in soup.find_all("a", href=True):
            url = link["href"]

            if not re.search(r"leboncoin\.fr/", url, re.I):
                continue

            title = link.get_text(" ", strip=True)
            parent = link

            for _ in range(4):
                if parent.parent:
                    parent = parent.parent

            details = parent.get_text(" ", strip=True)
            text = (title + " " + details).lower()
            compact = re.sub(r"\s+", "", text)

            if not any(k in compact for k in (
                "4070ti", "4070tisuper"
            )):
                continue

            match = re.search(
                r"(\d[\d\s]*)\s*€",
                details
            )

            if not match:
                continue

            price = int(match.group(1).replace(" ", ""))

            if 0 < price <= MAX_PRICE:
                send_discord(
                    title or "RTX 4070 Ti",
                    price,
                    url
                )

        mail.store(mail_id, "+FLAGS", "\\Seen")

    mail.logout()

if __name__ == "__main__":
    main()
