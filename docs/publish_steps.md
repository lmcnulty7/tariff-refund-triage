# Publishing: the steps the owner runs

This project never pushes and never adds a remote. `make public` prepares a filtered copy with one commit; everything that touches GitHub, Cloudflare or Azure below is done by hand. Decisions behind these steps: DECISIONS.md D059 to D063.

## Before the first publish

1. **Tear down Azure.** `make azure-down`, then confirm in the Azure portal that the resource group `rg-tariff-refund-triage` is gone. The tracked ADF definitions name the SQL server, so it should not be running when they become public. `make azure-up` recreates everything later.
2. **Set the commit author.** In `config/site.yaml` set `public_author_email` to your GitHub noreply address (GitHub, Settings, Emails, "Keep my email addresses private"; it ends in `@users.noreply.github.com`). Commit that change.
3. **Build the snapshot.** `make all` (tests must pass, `git status` clean), then `make public`. The scan lets one personal email address through: `author_email` in `config/site.yaml`, the address shown on the home page; any other personal address stops the snapshot. It exports the committed files to `dist/public/`, drops the paths in `.publicignore`, scans the result and makes one commit. If the scan prints "FOUND", fix the source file, commit, and rerun.
4. **Look before you push.** In `dist/public/`:
   - `git log --format='%an %ae %s'` shows one commit with the noreply address.
   - `git ls-files` is the complete list of what becomes public.
   - `ls -a` shows no `CLAUDE.md`, `PROGRESS.md`, `KICKOFF.md`, `SETUP.md`, `.claude` or `.env`.

## Publish the repository

5. From `dist/public/`, either:
   - `gh repo create tariff-refund-triage --public --source . --push`, or
   - create an empty public repository named `tariff-refund-triage` on github.com (no README, no license), then `git remote add origin https://github.com/<user>/tariff-refund-triage.git` and `git push -u origin main`.
6. Open the repository page. The README should open with the headline, the synthetic-data note and the "Live site" line (a placeholder until step 9).

## Connect Cloudflare Pages

7. Cloudflare dashboard, "Workers & Pages", "Create application", continue to Pages ("Get started" or "Continue to Pages"), "Import an existing Git repository", GitHub, pick the repository, "Begin setup".
8. In "Set up builds and deployments":
   - Project name: `tariff-refund-triage` (this becomes `tariff-refund-triage.pages.dev` if the name is free).
   - Production branch: `main`.
   - Framework preset: none. Build command: leave empty.
   - Build output directory: `site`.
   - "Save and Deploy". If the first deployment shows the repository root instead of the report, open the project's build settings, set "Root directory" to `site` and the build output directory to `/`, and redeploy.
9. Copy the site address. In the working repo (not `dist/public/`) set `site_url` in `config/site.yaml`, run `make docs site`, commit, then `make public` again. It adds one "Update snapshot" commit in `dist/public/`; `git push` from there. The README now links to the live site, and Cloudflare redeploys on that push.

## Check

10. Ask for a wrong address (for example `/no-such-page`): the "Page not found" page must answer, with the menu. Open the site on a phone: the menu, the title, the synthetic-data line and the first card on the first screen; the menu's Code item opens the repository. On the IEEPA page: the headline and three numbers, then the top 10, with the "Rules as of" note lower down.
11. The numbers on the site equal the numbers in the README.
12. Pin the repository on your GitHub profile.

## Every later update

`make all`, commit, `make public`, then `git push` from `dist/public/`. Do not add a remote to the working repo: its history holds the private files.
