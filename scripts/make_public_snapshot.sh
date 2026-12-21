#!/usr/bin/env bash
# Build the public snapshot of this project in dist/public (DECISIONS.md D059).
#
#   1. export the tracked files at HEAD (uncommitted work is never published)
#   2. remove the paths listed in .publicignore
#   3. scan what is left; stop on a personal email domain, a home-folder path, a credential pattern,
#      the working repo's own committer addresses, or any term in the local .private_terms file
#   4. commit the result as one snapshot commit, authored with the noreply address in config/site.yaml
#
# It never pushes and never adds a remote: publishing is done by the owner from dist/public.
# Rerunning refreshes the same folder and adds one more snapshot commit on top.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
OUT="dist/public"
SELF="scripts/make_public_snapshot.sh"

if [ -n "$(git status --porcelain)" ]; then
    echo "public: the working tree has uncommitted changes; commit first, because the snapshot is taken from HEAD" >&2
    exit 1
fi

mkdir -p "$OUT"
find "$OUT" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
git archive HEAD | tar -x -C "$OUT"
while IFS= read -r p; do
    case "$p" in ''|\#*) continue ;; esac
    rm -rf "${OUT:?}/$p"
done < .publicignore

fail=0
scan() {  # scan <label> <grep flags> <pattern>
    local hits
    hits="$(grep -rIn $2 --exclude-dir=.git --exclude="$(basename "$SELF")" -e "$3" "$OUT" | cut -c1-200 || true)"
    if [ -n "$hits" ]; then
        echo "public: FOUND $1" >&2
        echo "$hits" | head -20 >&2
        fail=1
    fi
}
scan "a personal email domain" "-iE" '@(gmail|yahoo|hotmail|outlook|icloud|proton|protonmail)\.'
scan "a home-folder path" "-E" '/Users/[A-Za-z]|/home/[a-z]+/'
scan "a credential pattern" "-E" 'AccountKey=|SharedAccessSignature=|-----BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{20,}|github_pat_|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9]|[Pp]assword *[=:] *["'"'"'][^"'"'"'$ ]{6,}'
while IFS= read -r addr; do
    [ -n "$addr" ] && scan "a committer address of the working repo" "-F" "$addr"
done < <(git log --format='%ae%n%ce' | sort -u)
if [ -f .private_terms ]; then
    while IFS= read -r term; do
        case "$term" in ''|\#*) continue ;; esac
        scan "a term from .private_terms" "-iE" "$term"
    done < .private_terms
else
    echo "public: no .private_terms file, so no name denylist was applied"
fi
for p in CLAUDE.md KICKOFF.md SETUP.md PROGRESS.md .claude .env; do
    if [ -e "$OUT/$p" ]; then echo "public: FOUND $p in the snapshot" >&2; fail=1; fi
done
if [ "$fail" -ne 0 ]; then
    echo "public: scan failed; nothing was committed in $OUT" >&2
    exit 1
fi
echo "public: scan clean, $(find "$OUT" -type f -not -path '*/.git/*' | wc -l | tr -d ' ') files in $OUT"

NAME="$("$PY" -c 'import sys; sys.path.insert(0, "src"); from deliver.site import load_site; print(load_site()["public_author_name"])')"
EMAIL="$("$PY" -c 'import sys; sys.path.insert(0, "src"); from deliver.site import load_site; print(load_site()["public_author_email"])')"
case "$EMAIL" in
    *@users.noreply.github.com) ;;
    *) echo "public: set public_author_email in config/site.yaml to your GitHub noreply address (it ends in @users.noreply.github.com), commit, and rerun. The snapshot files are ready in $OUT but not committed." >&2
       exit 1 ;;
esac
[ -n "$NAME" ] || { echo "public: set public_author_name in config/site.yaml" >&2; exit 1; }

SRC="$(git rev-parse --short HEAD)"
cd "$OUT"
[ -d .git ] || git init -q -b main
git add -A
if git diff --cached --quiet; then
    echo "public: no change since the last snapshot commit"
else
    if git rev-parse -q --verify HEAD >/dev/null; then MSG="Update snapshot"; else MSG="Tariff Refund Triage: initial public snapshot"; fi
    git -c user.name="$NAME" -c user.email="$EMAIL" commit -q -m "$MSG"
    echo "public: committed in $OUT: $(git log -1 --format='%h %an <%ae> %s')"
fi
echo "public: built from working commit $SRC. Next steps are in docs/publish_steps.md (the owner pushes; this script does not)."
