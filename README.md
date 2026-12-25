# Open Resume Kit (HTML → PDF, Privacy-First)

Reusable resume starter for **both developers and non-developers** using a sample fictional persona (`Alex Rivera`).

- **Developers & AI agents:** Edit `resume.data.json` (or point any LLM at `AGENTS.md`) and run `python3 render_resume.py --render-pdf`.
- **Non-developers:** Open `editor.html` in any browser to edit fields with a live preview, download JSON, or click **Print / Save PDF**.
- **Secrets:** Keep personal contact info out of Git using `--secret-source file|keychain|gcp|azure|env`.

## Quick Start

```bash
cp contact.local.example.json contact.local.json
python3 render_resume.py --render-pdf
```
