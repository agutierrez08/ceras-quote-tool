# Notes for Claude

Read README.md first: it holds the plan, data model and decisions.

## Publishing
- The app is one file, `index.html`, published as a claude.ai artifact.
- Artifact slug: `cf4cda67-082a-45e5-a8e0-a5e0c6fa7eaf` (title "CERAS Quote Tool"). Republish with `publish_files` using that slug and the live version from `get_artifact`; never create a new artifact for the same app.
- Capabilities declared: `db` with rule `{path:"", read:"interact", write:"interact"}`, and `user` with scope `profile`. If a new version needs another capability, declare first, then publish.
- The data lives in the artifact's database. Never hardcode seed data in the page; write it with `db_write`.

## Conventions
- All UI text in Spanish; money as RD$ via `Intl.NumberFormat("es-DO", {currency:"DOP"})`.
- Units convert through base units (g, ml, unidad) in the `UNITS` table in `index.html`; add new units there.
- Values from the database are untrusted: escape them before putting them in HTML.
- Keep existing document fields and ids when changing the data model, so saved data keeps loading.
- Build in small steps the owner can test; verify math with an example before publishing.

## Owner preferences
- First-time coder: explain what was done in plain words and share one or two good practices with each step.
