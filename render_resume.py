#!/usr/bin/env python3
"""Render resume.html and resume.pdf from resume.data.json + locked resume.template.html.

Personal contact info is NEVER committed to the repo. Supply it at build time via:
    --secret-source file      Local gitignored contact.local.json (default)
    --secret-source keychain  macOS Keychain (service: --secret-name)
    --secret-source gcp       Google Cloud Secret Manager
    --secret-source azure     Azure Key Vault (--azure-vault required)
    --secret-source env       RESUME_CONTACT_JSON environment variable

Zero third-party dependencies required (Python 3 standard library only).
"""

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import urllib.request

DATA_FILE = "resume.data.json"
TEMPLATE_FILE = "resume.template.html"
CONTACT_FILE = "contact.local.json"
OUTPUT_HTML = "resume.html"
OUTPUT_PDF = "resume.pdf"


def esc(val: str) -> str:
    return html.escape(str(val or ""))


def _run_secret_cmd(cmd: list[str], label: str) -> dict:
    try:
        raw = subprocess.check_output(cmd, text=True, stderr=subprocess.PIPE).strip()
    except FileNotFoundError:
        sys.exit(f"CLI for {label} not found: {cmd[0]}")
    except subprocess.CalledProcessError as exc:
        sys.exit(f"Failed to read secret from {label}: {exc.stderr.strip() or exc}")
    return json.loads(raw)


def load_contact(args: argparse.Namespace) -> dict:
    src = args.secret_source
    if src == "file":
        if not os.path.exists(CONTACT_FILE):
            sys.exit(f"Missing {CONTACT_FILE}. Copy contact.local.example.json to {CONTACT_FILE} or choose another --secret-source.")
        with open(CONTACT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    if src == "keychain":
        return _run_secret_cmd(["security", "find-generic-password", "-s", args.secret_name, "-w"], "macOS Keychain")
    if src == "gcp":
        cmd = ["gcloud", "secrets", "versions", "access", "latest", f"--secret={args.secret_name}"]
        if args.gcp_project:
            cmd.append(f"--project={args.gcp_project}")
        return _run_secret_cmd(cmd, "Google Cloud Secret Manager")
    if src == "azure":
        if not args.azure_vault:
            sys.exit("--azure-vault is required for --secret-source azure.")
        return _run_secret_cmd(
            ["az", "keyvault", "secret", "show", "--vault-name", args.azure_vault, "--name", args.secret_name, "--query", "value", "-o", "tsv"],
            "Azure Key Vault",
        )
    if src == "env":
        raw = os.environ.get("RESUME_CONTACT_JSON", "").strip()
        if not raw:
            sys.exit("Set RESUME_CONTACT_JSON when using --secret-source env.")
        return json.loads(raw)
    sys.exit(f"Unsupported secret source: {src}")


def sync_github_projects(data: dict, username: str) -> int:
    url = f"https://api.github.com/users/{username}/repos?sort=updated&per_page=100"
    req = urllib.request.Request(url, headers={"User-Agent": "open-resume-kit/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        repos = [r for r in json.loads(resp.read().decode("utf-8")) if not r.get("fork") and not r.get("archived")]
    existing = {p.get("name", "").lower() for p in data.get("featured_projects", [])}
    existing_urls = {p.get("url", "").rstrip("/").lower() for p in data.get("featured_projects", [])}
    added = 0
    for r in repos:
        if r["name"].lower() in existing or r["html_url"].rstrip("/").lower() in existing_urls:
            continue
        data.setdefault("featured_projects", []).append({
            "name": r["name"],
            "dates": (r.get("updated_at") or "")[:7],
            "subtitle": f"Open Source  |  {r.get('language') or 'Software'}",
            "description": r.get("description") or "Add a concise 1-line summary.",
            "metrics": [],
            "url": r["html_url"],
        })
        added += 1
    return added


def render_roles(roles: list[dict]) -> str:
    out = []
    for role in roles:
        bullets = "".join(
            f'<li><strong>{esc(b["lead"])}:</strong> {esc(b["text"])}</li>'
            if b.get("lead") else f'<li>{esc(b["text"])}</li>'
            for b in role.get("bullets", [])
        )
        out.append(
            f'<div class="role-block">'
            f'<div class="role-head"><span class="role-company">{esc(role["company"])}</span>'
            f'<span class="role-date">{esc(role["dates"])}</span></div>'
            f'<p class="role-title">{esc(role["title"])}</p>'
            f'<ul class="bullets">{bullets}</ul></div>'
        )
    return "\n".join(out)


def render_html(data: dict, contact: dict, template: str) -> str:
    pills = "".join(f'<span class="pill">{esc(s)}</span>' for s in data.get("ai_skills", []))
    eng = "".join(
        f'<div class="side-group"><div class="side-group-label">{esc(g["label"])}</div>'
        f'<p class="side-list">{esc(g["items"])}</p></div>'
        for g in data.get("engineering_groups", [])
    )
    edu = "".join(
        f'<div class="edu-item"><p class="edu-degree">{esc(e["degree"])}</p>'
        f'<p class="edu-school">{esc(e["school"])} &nbsp;|&nbsp; {esc(e["dates"])}</p></div>'
        for e in data.get("education", [])
    )
    pt = data.get("patent_and_thesis", {})
    pt_html = ""
    if pt.get("patent"):
        pt_html += f'<strong>Patent:</strong> {esc(pt["patent"])}<br><br>'
    if pt.get("thesis"):
        pt_html += f'<strong>Thesis:</strong> {esc(pt["thesis"])}'

    projects = []
    for p in data.get("featured_projects", []):
        title_html = f'<a href="{esc(p["url"])}">{esc(p["name"])}</a>' if p.get("url") else esc(p["name"])
        metrics_html = "".join(
            f'<div class="metric-chip"><strong>{esc(m["value"])}</strong> {esc(m["label"])}</div>'
            for m in p.get("metrics", [])
        )
        m_row = f'<div class="metric-row">{metrics_html}</div>' if metrics_html else ""
        projects.append(
            f'<div class="highlight-card">'
            f'<div class="role-head"><span class="role-company">{title_html}</span>'
            f'<span class="role-date">{esc(p.get("dates", ""))}</span></div>'
            f'<p class="role-title">{esc(p.get("subtitle", ""))}</p>'
            f'<ul class="bullets"><li>{esc(p.get("description", ""))}</li></ul>'
            f'{m_row}</div>'
        )

    earlier = "".join(
        f'<div class="earlier-card"><div class="role-head">'
        f'<span class="role-company">{esc(e["company"])}</span>'
        f'<span class="role-date">{esc(e["dates"])}</span></div>'
        f'<p class="role-title" style="margin-bottom:4px;">{esc(e["title"])}</p>'
        f'<p>{esc(e["keywords"])}</p></div>'
        for e in data.get("earlier_experience", [])
    )

    replacements = {
        "{{NAME}}": esc(data.get("name", "")),
        "{{ROLE_HEADLINE}}": esc(data.get("role_headline", "")),
        "{{GITHUB_URL}}": esc(data.get("github_url", "")),
        "{{GITHUB_DISPLAY}}": esc(data.get("github_display", "")),
        "{{PHONE}}": esc(contact.get("phone", "")),
        "{{EMAIL}}": esc(contact.get("email", "")),
        "{{LOCATION}}": esc(contact.get("location", "")),
        "{{VISA_STATUS}}": esc(contact.get("visa_status", "")),
        "{{SUMMARY}}": esc(data.get("summary", "")),
        "{{AI_SKILLS_HTML}}": pills,
        "{{ENG_GROUPS_HTML}}": eng,
        "{{EDUCATION_HTML}}": edu,
        "{{PATENT_THESIS_HTML}}": pt_html,
        "{{RECENT_EXPERIENCE_HTML}}": render_roles(data.get("recent_experience", [])),
        "{{PROJECTS_HTML}}": "\n".join(projects),
        "{{PRIOR_EXPERIENCE_HTML}}": render_roles(data.get("prior_experience", [])),
        "{{EARLIER_EXPERIENCE_HTML}}": earlier,
        "{{FOOTER_NOTE}}": esc(data.get("footer_note", "")),
    }
    out = template
    for k, v in replacements.items():
        out = out.replace(k, v)
    return out


def export_pdf() -> None:
    chrome = (
        shutil.which("google-chrome")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
        or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    )
    if not chrome or not os.path.exists(chrome):
        print("Chrome/Chromium not found. Open resume.html in Chrome -> Print -> Save as PDF.")
        return
    subprocess.run(
        [chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
         f"--print-to-pdf={os.path.abspath(OUTPUT_PDF)}", f"file://{os.path.abspath(OUTPUT_HTML)}"],
        check=True,
    )
    print(f"Exported PDF: {os.path.abspath(OUTPUT_PDF)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--secret-source", choices=["file", "keychain", "gcp", "azure", "env"], default="file")
    parser.add_argument("--secret-name", default="resume-contact")
    parser.add_argument("--gcp-project", default="")
    parser.add_argument("--azure-vault", default="")
    parser.add_argument("--sync-github", default="", help="GitHub username to pull new public repos into resume.data.json")
    parser.add_argument("--render-pdf", action="store_true")
    args = parser.parse_args()

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        tpl = f.read()

    if args.sync_github:
        added = sync_github_projects(data, args.sync_github)
        if added:
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            print(f"Added {added} new GitHub project(s) to {DATA_FILE}.")
        else:
            print("No new public GitHub repos to add.")

    contact = load_contact(args)
    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(render_html(data, contact, tpl))
    print(f"Rendered {OUTPUT_HTML} using secret source '{args.secret_source}'.")

    if args.render_pdf:
        export_pdf()


if __name__ == "__main__":
    main()
