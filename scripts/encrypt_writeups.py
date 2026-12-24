import argparse
import base64
import hashlib
import json
import os
import secrets
import smtplib
import string
from email.message import EmailMessage
from pathlib import Path
from bs4 import BeautifulSoup
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Util.Padding import pad
from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parent.parent
WRITEUPS_DIR = REPO_ROOT / "writeups"

LOCKED_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="ctf-title" content="{title}">
    <meta name="ctf-status" content="{status}">
    <meta name="ctf-pass-hash" content="{pass_hash}">
    <meta name="ctf-platform" content="{platform}">
    <meta name="ctf-difficulty" content="{difficulty}">
    <meta name="ctf-category" content="{category}">
    <meta name="ctf-description" content="{description}">
    <meta name="ctf-tags" content="{tags}">
    <meta name="ctf-tools" content="{tools}">
    <meta name="ctf-proof" content="{proof}">
    <meta name="ctf-mitre" content="{ctf_mitre}">
    <meta name="ctf-date" content="{ctf_date}">
    <title>{title}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/crypto-js/4.1.1/crypto-js.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
</head>
<body class="bg-slate-950 text-slate-200 font-sans antialiased selection:bg-cyan-500 selection:text-slate-950 min-h-screen flex items-center justify-center">
    <div id="decrypted-wrapper" class="hidden w-full max-w-4xl mx-auto px-4 py-12 sm:px-6 lg:px-8">
        <a href="../writeups.html" class="inline-flex items-center gap-2 text-slate-400 hover:text-cyan-400 text-sm font-mono mb-8 transition-colors">
            <i class="fa-solid fa-arrow-left text-xs"></i> Back to Writeups Dashboard
        </a>
        <article id="decrypted-content" class="prose prose-invert max-w-none space-y-6"></article>
    </div>

    <div id="unlock-card" class="bg-[#0B1120] border border-cyan-800/60 rounded-2xl max-w-md w-full p-8 shadow-2xl">
        <div class="text-center mb-6">
            <div class="w-12 h-12 bg-amber-950/40 border border-amber-800/60 rounded-full flex items-center justify-center mx-auto mb-3">
                <i class="fas fa-lock text-amber-400 text-lg"></i>
            </div>
            <h2 class="text-xl font-bold font-sans text-cyan-400">{title}</h2>
            <p class="text-xs font-mono text-slate-400 mt-1">Password protected per Platform Guidelines - Password available on recruiter request</p>
        </div>
        <form id="decrypt-form" class="space-y-4">
            <div>
                <label for="page-password" class="block font-mono text-xs text-cyan-600/90 mb-2 uppercase">Enter Passcode to Decrypt</label>
                <input type="password" id="page-password" placeholder="••••••••" required autofocus
                       class="w-full bg-slate-900 border border-slate-800 rounded-xl px-4 py-3 font-mono text-cyan-400 focus:outline-none focus:border-cyan-400 text-center tracking-widest">
            </div>
            <div id="decrypt-error" class="hidden font-mono text-xs text-rose-400 bg-rose-950/30 border border-rose-800/60 p-2.5 rounded-lg text-center">
                <i class="fas fa-exclamation-triangle mr-1"></i> Decryption Failed: Invalid Passcode
            </div>
            <button type="submit" class="w-full py-3 rounded-xl font-mono text-sm font-semibold text-slate-950 bg-cyan-400 hover:bg-cyan-300 transition-all flex items-center justify-center gap-2">
                <i class="fas fa-key text-xs"></i> Decrypt Writeup
            </button>
        </form>
    </div>

    <script id="encrypted-payload" type="application/json">{ciphertext_json}</script>
    <script>
        document.getElementById('decrypt-form').addEventListener('submit', function(e) {{
            e.preventDefault();
            const pass = document.getElementById('page-password').value.trim();
            const payload = JSON.parse(document.getElementById('encrypted-payload').textContent);
            const errorBox = document.getElementById('decrypt-error');
            try {{
                const key = CryptoJS.SHA256(pass);
                const iv = CryptoJS.enc.Hex.parse(payload.iv);
                const decrypted = CryptoJS.AES.decrypt(payload.ciphertext, key, {{
                    iv: iv, mode: CryptoJS.mode.CBC, padding: CryptoJS.pad.Pkcs7
                }});
                const decryptedText = decrypted.toString(CryptoJS.enc.Utf8);
                if (!decryptedText) throw new Error("Invalid decryption output");
                document.getElementById('unlock-card').classList.add('hidden');
                document.body.classList.remove('min-h-screen', 'flex', 'items-center', 'justify-center');
                document.getElementById('decrypted-content').innerHTML = decryptedText;
                document.getElementById('decrypted-wrapper').classList.remove('hidden');
            }} catch (err) {{
                errorBox.classList.remove('hidden');
                document.getElementById('page-password').select();
            }}
        }});
    </script>
</body>
</html>
"""

def get_meta(soup: BeautifulSoup, name: str) -> str:
    tag = soup.find("meta", attrs={"name": name})
    return tag["content"].strip() if tag and tag.get("content") else ""

def generate_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))

def encrypt_html_content(html_content: str, password: str) -> str:
    key = hashlib.sha256(password.strip().encode("utf-8")).digest()
    iv = get_random_bytes(16)
    cipher = AES.new(key, AES.MODE_CBC, iv)
    encrypted_bytes = cipher.encrypt(pad(html_content.encode("utf-8"), AES.block_size))
    return json.dumps({
        "iv": iv.hex(),
        "ciphertext": base64.b64encode(encrypted_bytes).decode("utf-8")
    })

def send_password_email(title: str, filename: str, password: str, pass_hash: str) -> None:
    smtp_email = os.getenv("SMTP_EMAIL")
    smtp_pass = os.getenv("SMTP_APP_PASSWORD")
    if not smtp_email or not smtp_pass:
        print(f"[!] SMTP_EMAIL or SMTP_APP_PASSWORD missing in .env — skipping email for {title}.")
        print(f"    Password: {password}")
        return

    msg = EmailMessage()
    msg["Subject"] = f"[Novic.10] Encrypted Writeup Password: {title}"
    msg["From"] = smtp_email
    msg["To"] = smtp_email
    msg.set_content(
        f"Your Active CTF writeup has been AES-256-CBC encrypted.\n\n"
        f"Title     : {title}\n"
        f"File      : writeups/{filename}\n"
        f"Password  : {password}\n"
        f"SHA-256   : {pass_hash}\n"
    )

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(smtp_email, smtp_pass)
        smtp.send_message(msg)
    print(f"[+] Emailed password for '{title}' to {smtp_email}")

def encrypt_file(html_path: Path, custom_password: str | None = None, dry_run: bool = False) -> None:
    raw_html = html_path.read_text(encoding="utf-8", errors="ignore")
    if "encrypted-payload" in raw_html or "CryptoJS.AES.decrypt" in raw_html:
        print(f"[-] Skipping already-encrypted file: {html_path.name}")
        return

    soup = BeautifulSoup(raw_html, "html.parser")
    status = get_meta(soup, "ctf-status")
    if status.lower() != "active":
        print(f"[-] Skipping Retired writeup: {html_path.name}")
        return

    article = soup.find("article")
    if not article:
        print(f"[!] No <article> tag found in {html_path.name} — skipping.")
        return

    title = get_meta(soup, "ctf-title") or html_path.stem
    password = custom_password or generate_password(16)
    pass_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()

    if dry_run:
        print(f"[DRY-RUN] Would encrypt {html_path.name} | title={title!r} | pass={password}")
        return

    ciphertext_json = encrypt_html_content(article.decode_contents(), password)
    locked_html = LOCKED_TEMPLATE.format(
        title=title,
        status=status,
        pass_hash=pass_hash,
        platform=get_meta(soup, "ctf-platform"),
        difficulty=get_meta(soup, "ctf-difficulty"),
        category=get_meta(soup, "ctf-category"),
        description=get_meta(soup, "ctf-description"),
        tags=get_meta(soup, "ctf-tags"),
        tools=get_meta(soup, "ctf-tools"),
        proof=get_meta(soup, "ctf-proof"),
        ctf_mitre=get_meta(soup, "ctf-mitre"),
        ctf_date=get_meta(soup, "ctf-date"),
        ciphertext_json=ciphertext_json,
    )

    html_path.write_text(locked_html, encoding="utf-8")
    print(f"[✔] Encrypted {html_path.name} (SHA-256: {pass_hash[:12]}...)")
    send_password_email(title, html_path.name, password, pass_hash)

def main():
    parser = argparse.ArgumentParser(description="Encrypt Active CTF HTML writeups and email passwords.")
    parser.add_argument("-f", "--file", help="Encrypt a single HTML file (e.g., writeups/Awesome.html)")
    parser.add_argument("--password", help="Use a custom password instead of generating a random one")
    parser.add_argument("--dry-run", action="store_true", help="Preview without modifying files or sending email")
    args = parser.parse_args()

    targets = [Path(args.file)] if args.file else sorted(p for p in WRITEUPS_DIR.glob("*.html") if p.name != "index.html")
    for path in targets:
        encrypt_file(path, custom_password=args.password, dry_run=args.dry_run)

if __name__ == "__main__":
    main()