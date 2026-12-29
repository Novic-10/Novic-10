import json
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup

REPO_ROOT = Path(__file__).resolve().parent.parent
WRITEUPS_DIR = REPO_ROOT / "writeups"
OUTPUT_FILE = WRITEUPS_DIR / "index.json"

MITRE_PATTERN = re.compile(r"\b(T1\d{3}(?:\.\d{3})?)\b")

PLATFORM_SHORT = {
    "Blue Team Labs Online": "BTLO",
    "TryHackMe": "THM",
    "CyberDefenders": "CD",
    "LetsDefend": "LD",
    "Hack The Box": "HTB",
}

def get_meta(soup: BeautifulSoup, name: str) -> str:
    tag = soup.find("meta", attrs={"name": name})
    return tag["content"].strip() if tag and tag.get("content") else ""

def parse_writeup(html_path: Path) -> dict:
    raw_html = html_path.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(raw_html, "html.parser")
    text = soup.get_text(" ", strip=True)

    # Read structured <meta name="ctf-*"> tags directly
    title = get_meta(soup, "ctf-title") or (soup.find("h1").get_text(strip=True) if soup.find("h1") else html_path.stem)
    status = get_meta(soup, "ctf-status") or ("Active" if "CryptoJS" in raw_html or "AES-256" in raw_html else "Retired")
    platform = get_meta(soup, "ctf-platform") or "Blue Team Labs Online"
    difficulty = get_meta(soup, "ctf-difficulty") or "Medium"
    category = get_meta(soup, "ctf-category") or "Incident Response"
    date_completed = get_meta(soup, "ctf-date") or "2026-12-23"
    ctf_tools = get_meta(soup, "ctf-tools")
    ctf_tags = get_meta(soup, "ctf-tags")
    ctf_cardtags = get_meta(soup, "ctf-cardtags")

    if ctf_tools:
        tools = [t.strip().lstrip("#").upper() for t in ctf_tools.split(",") if t.strip()]
    elif ctf_tags:
        if "," in ctf_tags:
            tools = [t.strip().lstrip("#").upper() for t in ctf_tags.split(",") if t.strip()]
        else:
            tools = [t.strip().lstrip("#").upper() for t in re.split(r"[\s#]+", ctf_tags) if t.strip()]
    else:
        tools = []

    if ctf_cardtags:
        if "," in ctf_cardtags:
            cardtags = [t.strip().lstrip("#").upper() for t in ctf_cardtags.split(",") if t.strip()]
        else:
            cardtags = [t.strip().lstrip("#").upper() for t in re.split(r"[\s#]+", ctf_cardtags) if t.strip()]
    else:
        cardtags = []

# Grab Proof of Completion link (check unencrypted <meta> first, then <a> tags)
    proof_url = get_meta(soup, "ctf-proof")
    if not proof_url:
        for a in soup.find_all("a", href=True):
            if "proof" in a.get_text(" ", strip=True).lower():
                proof_url = a["href"].strip()
                break

# Extract MITRE ATT&CK technique IDs (prefer unencrypted <meta>, cap at 5)
    raw_mitre = get_meta(soup, "ctf-mitre")
    if raw_mitre:
        mitre_ids = [m.strip() for m in raw_mitre.split(",") if m.strip()][:5]
    else:
        mitre_ids = sorted(set(MITRE_PATTERN.findall(text)))[:5]

    print(f"  [>] {html_path.name}: {title} | {status} | {difficulty} | {category} | tools={tools} | cardtags={cardtags} | proof={bool(proof_url)}")

    return {
        "title": title,
        "file": f"writeups/{html_path.name}",
        "proof_url": proof_url,
        "platform": platform,
        "platform_short": PLATFORM_SHORT.get(platform, platform[:4].upper()),
        "status": status,
        "difficulty": difficulty,
        "category": category,
        "date": date_completed,
        "tools": tools,
        "cardtags": cardtags,
        "mitre": mitre_ids,
    }

def main():
    html_files = sorted(p for p in WRITEUPS_DIR.glob("*.html") if p.name != "index.html")
    print(f"[*] Scanning {len(html_files)} HTML file(s) in {WRITEUPS_DIR}")

    entries = [parse_writeup(p) for p in html_files]
    entries.sort(
            key=lambda x: (x.get("date", ""), (REPO_ROOT / x["file"]).stat().st_mtime),
            reverse=True
    )
    OUTPUT_FILE.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    print(f"[+] Wrote {len(entries)} entries -> {OUTPUT_FILE} (latest: {entries[0]['title'] if entries else 'none'})")

if __name__ == "__main__":
    main()