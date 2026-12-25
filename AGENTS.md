# AGENTS.md — Open Resume Kit Rules

## Privacy & Separation of Concerns
- Edit **only** `resume.data.json` when updating content, tailoring roles, or adding projects.
- **Do not** modify `resume.template.html` CSS/layout when editing resume text.
- **Never** commit real phone numbers, emails, addresses, `contact.local.json`, `resume.html`, or `resume.pdf`.

## Quality Rules
- Keep bullets active, factual, and concise (never invent metrics, dates, employers, or skills).
- Target 2 balanced A4 pages. Run `python3 render_resume.py --render-pdf` after edits.
