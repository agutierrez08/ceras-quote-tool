# Notes for Claude

Read README.md first: it holds the plan, data model and decisions.

## Publishing
- The app is one file, `index.html`, published as a claude.ai artifact.
- Artifact slug: `cf4cda67-082a-45e5-a8e0-a5e0c6fa7eaf` (title "CERAS Quote Tool"). Republish with `publish_files` using that slug and the live version from `get_artifact`; never create a new artifact for the same app.
- Capabilities declared: `db` with rule `{path:"", read:"interact", write:"interact"}`, and `user` with scope `profile`. If a new version needs another capability, declare first, then publish.
- The data lives in the artifact's database. Never hardcode seed data in the page; write it with `db_write`.
- The artifact is shared **public**: every publish or db_write must pass `shared_live: "public"` (and `artifact_title` on publishes). Check `get_artifact` first, the owner may change it.
- The artifact has two files: `index.html` and `catalogo.json`. Publish with patch mode so the other file stays.

## "Actualizar catálogo" button
- The page's button sends a comment to Claude (`comments.sendToClaude`) with the text "Actualiza el catálogo de precios (Supermercados Nacional y La Sirena)…" and writes `config/catalogo` `{at, by}` in the db so every viewer sees "pedido en curso".
- That comment wakes the cloud session watching the artifact. At the start of any new session on this repo, call `watch` with the artifact slug so the button keeps working.
- When woken by that request: read the thread (`read_comments`), refresh the catalog as below, then reply in the thread with the new date, the product count and how many linked supplies changed price.
- Only Editors and the owner can send it (`canSendToClaude()` must be "available"); others don't see the button.

## Refreshing prices (Nacional and La Sirena)
1. `python3 scripts/catalogo.py` (about 3 min; needs network access to supermercadosnacional.com and www.sirena.do, which the `ceras-quote-tool` cloud environment allows). If a store fails or returns fewer than 200 products, its products from the previous catalog are kept and its `tiendas.<N|S>.ok` is false: mention that in the reply. `--solo N|S` refreshes one store.
2. Validate the file (codes digits, or "S"+digits for La Sirena; names without `<>` or URLs, prices numeric, `u` a plain slug), then `publish_files` with only `{"as":"catalogo.json"}` against the live version.
3. Commit `catalogo.json` and push, so git keeps a price history.
- Package size is parsed from product names (`parse_size`); packaging items count units, "(Aprox. …)" notes are ignored, "Zanahoria, Lb" means sold per pound. La Sirena items sold by weight (`measurementUnit` lb) are priced per lb.

## Conventions
- All UI text in Spanish; money as RD$ via `Intl.NumberFormat("es-DO", {currency:"DOP"})`.
- Units convert through base units (g, ml, unidad) in the `UNITS` table in `index.html`; add new units there.
- Values from the database are untrusted: escape them before putting them in HTML.
- Keep existing document fields and ids when changing the data model, so saved data keeps loading.
- Build in small steps the owner can test; verify math with an example before publishing.

## Owner preferences
- First-time coder: explain what was done in plain words and share one or two good practices with each step.
