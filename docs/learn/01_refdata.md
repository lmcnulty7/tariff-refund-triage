# 01 Reference data: `src/common` and `src/refdata`

## What this module does

- Pulls the real-world inputs: HTSUS 10-digit lines and general rates from the USITC HTS REST API, US import aggregates by HS chapter and partner, and a live check that every IEEPA Chapter 99 heading exists.
- Every HTTP call goes through one function that tries twice, caches a good response under `data/raw/`, and falls back to the cache, so `make all` works offline.
- Output: `data/reference/hts_reference.csv` (1,756 rows), `us_imports_by_chapter_country.csv` (1,931 rows; fetched live and not committed since D068), `ieepa_ch99_verification.csv` (166 headings, all live). This is the only real data in the project; entry-level data built from it is synthetic.

## `src/common/paths.py`

**What it does.** Defines every folder as a `Path` relative to the repo root.

**Key lines.** `ROOT = Path(__file__).resolve().parents[2]` (`paths.py:4`): the file sits at `src/common/paths.py`, so two parents up is the repo root, wherever it is cloned. Every other module imports `RAW`, `REFERENCE`, `WAREHOUSE` and so on from here.

**Why.** No hard-coded absolute paths, so the fresh-clone test in M8 can run from a temp folder.

**Questions to expect.** "What breaks if you move this file?" The `parents[2]` index. One constant, one place to fix.

## `src/common/http.py`

**What it does.** `fetch_json(url, cache_path, params, attempts=2, timeout=60)` (`http.py:18`) returns `(payload, status)` where status is `"live"` or `"cache"`.

**Key lines.**

- `allow_redirects=False` (`http.py:24`). The Census API answers keyless calls with a redirect to `missing_key.html`. Without this flag, `requests` would follow it, get an HTML page, and fail later in `r.json()`. With it, the response is a 302 and the code records `HTTP 302 <location>` as the error (`http.py:32`).
- `if r.status_code == 200 and r.text.strip():` (`http.py:25`): an empty 200 body counts as a failure.
- `payload.pop("elapsedTime", None)` (`http.py:27-28`): Comtrade returns a timing field that changes on every call. Dropping it before caching means a rerun with identical data does not rewrite a tracked file (D038).
- On success the payload is written to `cache_path` before returning (`http.py:29-31`).
- `except (requests.RequestException, ValueError)` (`http.py:33`): network errors and non-JSON bodies are both "failed attempts". `time.sleep(1 + i)` (`http.py:35`) is a short backoff.
- `if cache_path.exists(): return ..., "cache"` (`http.py:36-37`), else `raise RuntimeError` (`http.py:38`).

**Why it is built this way.** Project rule: if a site fails twice, use a fallback and move on. Encoding the rule once means every caller gets the same behavior, and the status string makes the fallback visible in `data/raw/fetch_log.json`. The caches are committed, so a reviewer's `make all` never depends on a government API being up.

**Questions to expect.**

- "Is a stale cache a risk?" Yes. The status is logged per call; the latest run shows five Comtrade pulls served from cache (`CA_2025`, `VN_2025`, `JP_2025`, `KR_2025`, `BR_2024`). Pull time is recorded once in `fetch_log.json` (`run_at`), not per row (D038). In production you would alert when status stays `cache` too long.
- "The sleep runs after the last attempt too." True, one wasted second; harmless here.

## `src/refdata/hts.py`

**What it does.** Downloads 28 four-digit headings (`HEADINGS`, `hts.py:19-26`) chosen to cover the three fictional importers' products, and flattens them into one row per 10-digit statistical line.

**Key lines.**

- Endpoint: `https://hts.usitc.gov/reststop/exportList` with `from=h&to=h+1&format=JSON&styles=false` (`hts.py:57`). `_next_heading` (`hts.py:52-53`) zero-pads, so `"4011"` goes to `"4012"`. Because the range includes the next heading's first row, `flatten` stops when it reaches a numbered row outside the requested heading (`hts.py:74-77`).
- `parse_rate` (`hts.py:31-43`) strips HTML tags, maps text starting with "Free" to `(0.0, "free")`, a pure percentage such as `2.5%` to `(2.5, "ad_valorem")`, and anything else (for example `37.5¢/kg + 2%`) to `(None, "specific_or_compound")`. Of 1,756 rows, 1,231 are ad valorem, 361 free and 164 specific or compound. The generator keeps only the first two (`src/synth/generate.py:64`), so every synthetic duty is a simple percent of value.
- **Where the rate lives** (`flatten`, `hts.py:61-109`). The API returns one row per node. Usually the general rate sits on the 8-digit tariff line and the 10-digit statistical suffixes below it have an empty `general`:

  ```
  8708.10.30     indent 2  Bumpers      general "2.5%"  special "Free (A,AU,B,...,S,SG)"
                 indent 3  Stampings:   (no htsno: a text header)
  8708.10.30.20  indent 4  Of steel     general ""
  ```

  An 8-digit row stores `rate8, kind8, special8, desc8` (`hts.py:90-91`). For a 10-digit row, `own = kind != "blank"` (`hts.py:93`): if the row has its own rate it keeps its own rate, special column and description; otherwise it inherits the stored 8-digit values (`hts.py:101-105`). The flag is saved as `rate_on_10digit_row` (351 rows). Some tariff lines have no statistical breakout, so the API lists a single row such as `4202.21.60.00` or `8708.21.00.00` that is both the 8-digit and the 10-digit line.
- Description path (`hts.py:81-87`): `desc_stack` is keyed by indent. Every row in the heading, including text headers with a blank `htsno`, overwrites its own indent level and deletes deeper levels; text headers then `continue` without emitting a row. A 10-digit row's description is the stack joined with `" | "`, so `8708103020` reads "Parts and accessories ... | Bumpers and parts thereof: | Bumpers | Stampings: | Of steel".
- `usmca_free` (`hts.py:46-49`): matches `Free (` at the start of the special column, splits the program list on commas, strips the `*` and `+` markers, and returns True if `S` is in the list. A special column that grants Free only to other programs, or a reduced rate rather than Free, is False.
- `build_reference` (`hts.py:112-125`) catches `RuntimeError` per heading so one failed heading with no cache does not stop the others, de-duplicates on `hts10`, and stamps `source_url`.

**What changed and why.** The first version read rate, special column and 8-digit description only from rows with exactly 8 digits, and skipped blank-`htsno` rows before updating the description path. Two consequences, found while writing these notes by comparing the parsed table with the raw JSON:

1. A combined 8 and 10-digit row inherited the previous 8-digit line's values. 253 of 1,756 rates were wrong: `4202216000` (handbags, 10%) was stored as 17.6%, `8516790000` (2.7%) as 3.7%, and the USMCA flag changed on 113 rows.
2. Text headers were never pushed onto the description stack, so a stale ancestor survived: `8708210000` (Safety seat belts) showed "Bumpers and parts thereof:" in its path.

The fix keeps a row's own values when it has them, lets text headers update the path, and stops at the next heading. `tests/test_schedule.py::test_hts_flatten_uses_rate_on_10_digit_rows` pins both cases with a small hand-built heading. Because synthetic duties are computed from these rates, the whole pipeline was regenerated and every downstream number moved. Lesson: validate reference data against its raw source, not only the transaction data against the reference.

**Why it is built this way.** DECISIONS.md D011: synthetic parts are mapped by hand to a 6-digit subheading, then the generator draws a real 10-digit leaf from this table. No 10-digit code is typed by hand, which honors the "never invent an HTS number" rule.

**Questions to expect.** "Why is the rate usually on the 8-digit line?" Duty rates are legislated at 8 digits; digits 9 and 10 are statistical suffixes for trade data. "What about compound rates?" Excluded from the generator on purpose; real lines with specific rates are not represented.

## `src/refdata/trade_flows.py`

**What it does.** Builds `us_imports_by_chapter_country.csv`: annual US imports by HS chapter for 10 partners (CA, MX, CN, VN, DE, JP, IN, KR, TW, BR), 2024 and 2025, as market context for the synthetic origins.

**Key lines.**

- `PARTNERS` (`trade_flows.py:21-24`) maps ISO2 to both the Census `CTY_CODE` and the Comtrade M49 code, so either source produces the same `partner_iso2` column.
- `build_reference` (`trade_flows.py:65-78`): if `CENSUS_API_KEY` is set, try `_census`; if that raises, fall back to `_comtrade`. With no key, go straight to Comtrade and record `"skipped: no CENSUS_API_KEY ..."`.
- Comtrade call (`trade_flows.py:48`): `reporterCode=842` (USA as reporter), `partnerCode=<M49>`, `cmdCode=AG2` (all 2-digit chapters), `flowCode=M` (imports). Comtrade has no duty column, so `calculated_duty_usd` is `pd.NA` (`trade_flows.py:60`).
- `df[df.hs_chapter.str.fullmatch(r"\d{2}")]` (`trade_flows.py:76`) drops the "TOTAL" aggregate row.

**Why (the Census to Comtrade fallback).** DECISIONS.md D010: the Census international trade API redirected keyless calls twice on 2026-11-22. Registering for a key needs an email, which an unattended run cannot do; USITC DataWeb needs a login. UN Comtrade's public preview API has US-reported imports by chapter with no key. The Census path is kept so anyone with a key gets the primary source.

**Questions to expect.** "Are Census and Comtrade numbers the same?" Close but not identical: definitions (general vs consumption imports, valuation basis, revisions) can differ. The `source` column says which one each row came from.

## `src/refdata/fetch_all.py`

**What it does.** The `make fetch` entry point: HTS pull, trade flows, then `verify_ch99`, and writes `data/raw/fetch_log.json` (`fetch_all.py:33-44`).

**Key lines.**

- `verify_ch99` (`fetch_all.py:19-30`) pulls the live HTS range 9903.01 to 9903.03 and marks every heading used in `ieepa_ch99.csv` or `config/ieepa_synth_schedule.csv` as `in_live_hts`. `tests/test_reference.py::test_all_headings_verified_live` fails if any is false. Current result: 166 headings, 166 live.
- `used = set(ref.heading) | set(sched.heading) | set(sched.heading_if_base_at_or_above) - {""}` (`fetch_all.py:25`). Operator precedence: `-` binds tighter than `|`, so the blank is removed only from the last set. It works because the other two columns never contain blanks, but parentheses around the unions would make the intent explicit.

**Why.** The honesty rule: never invent an HTS number. Checking every Chapter 99 heading against the live HTS turns that rule into a test.

## Try it yourself

1. In a shell (`PYTHONPATH=src .venv/bin/python`), print `usmca_free("Free (A*,AU,B,S+,SG)")` and `usmca_free("2.5% (S)")`. Predict True and False before running, and explain the role of `rstrip("*+")`.
2. Load `data/raw/hts/4202.json`, call `flatten(rows, "4202")`, and filter `rate_on_10digit_row`. Then temporarily change `own = kind != "blank"` to `own = False` (the old behavior) and compare `general_rate_pct` for `4202216000`. Revert.
3. Temporarily set the HTS `API` constant to a bad host and run `make fetch`. Every heading should come back with status `cache` in `data/raw/fetch_log.json` and `hts_reference.csv` should be unchanged. Revert.
