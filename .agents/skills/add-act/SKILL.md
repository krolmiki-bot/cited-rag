---
name: add-act
description: Add an official Polish act by original ELI address, rebuild the index, and verify a cited excerpt.
---

# Add an act

Use a clean disposable checkout for exploratory additions. This workflow supports official consolidated type T PDFs with the existing parser's layout. It requires internet to ELI, curl and Poppler pdftotext.

1. Confirm the original ELI address, unique lowercase filename key and official title with the user. Run `make setup` if the local environment and models are not prepared.
2. Add the act with the following command, substituting the three arguments:
   ```sh
   .venv/bin/python -m cited_rag.fetch_isap --add DU/1964/93 civil "Kodeks cywilny"
   ```
   This appends one extracted text and its metadata in `corpus/manifest.json` without refreshing existing texts. Check the source URL, checksum and parsed text against the official PDF. Stop and report unsupported PDF layouts or extraction errors.
3. Update the index incrementally (only the new act is embedded; the output line must say `embedded` for the new fragments and `reused` for the old ones), then run `make test`:
   ```sh
   .venv/bin/python -m cited_rag.cli index --corpus corpus --db .cache/index.sqlite
   ``` Inspect the manifest diff and confirm the old entries and texts are unchanged.
4. Ask a question specific to a distinctive provision of the added act:
   ```sh
   .venv/bin/python -m cited_rag.cli ask "Kiedy człowiek nabywa zdolność prawną?" --retrieval-only --rerank
   ```
   Verify the new act's citation, excerpt and official source link. Report actual output or failure; never invent citations.
5. Keep the frozen test split untouched. Adding a statute changes corpus scope and can invalidate old metrics or refusal labels. New acts do not enter README results without new dev questions and explicit review of the benchmark scope. Do not tune on test. Do not commit exploratory additions.
