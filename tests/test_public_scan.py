"""The public-snapshot scan: one personal address may be published, the one in config/site.yaml; no other."""
import re
import subprocess

from common.paths import ROOT

SCRIPT = (ROOT / "scripts" / "make_public_snapshot.sh").read_text()
SCAN = re.search(r"^scan\(\) \{.*?^\}$", SCRIPT, flags=re.S | re.M).group(0)
PATTERN = re.search(r"""scan "a personal email domain" "-iE" '([^']+)' "\$ALLOW_EMAIL\"""", SCRIPT).group(1)
# Made-up addresses, put together here so that no personal address is written out in this file: the scan
# reads this file too, and it must stay clean.
DOMAIN = "@" + "gmail" + ".com"
ALLOWED = "owner" + DOMAIN        # stands in for author_email
OTHER = "someone.else" + DOMAIN   # any other personal address


def run(tmp_path, text: str, allow: str = ALLOWED) -> tuple[int, str]:
    (tmp_path / "page.html").write_text(text)
    code = f"""SELF=none; OUT={tmp_path}; fail=0
{SCAN}
scan "a personal email domain" "-iE" '{PATTERN}' "{allow}"
exit $fail"""
    r = subprocess.run(["bash", "-c", code], capture_output=True, text=True)
    return r.returncode, r.stderr


def test_the_script_passes_the_configured_address_to_the_scan():
    assert 'load_site()["author_email"]' in SCRIPT and '"$addr" != "$ALLOW_EMAIL"' in SCRIPT


def test_only_the_allowed_address_gets_through(tmp_path):
    assert run(tmp_path, f'<a href="mailto:{ALLOWED}">Email</a>\n')[0] == 0
    assert run(tmp_path, "no address here\n")[0] == 0
    code, err = run(tmp_path, f"{OTHER}\n")
    assert code == 1 and "FOUND a personal email domain" in err
    assert run(tmp_path, f"{ALLOWED} and {OTHER} on one line\n")[0] == 1
    assert run(tmp_path, f"other.{ALLOWED}\n")[0] == 1                     # a longer address is not the allowed one
    assert run(tmp_path, f'<a href="mailto:{ALLOWED}">Email</a>\n', allow="")[0] == 1  # nothing configured: blocked
