"""Seeded, deterministic generator for synthetic ACE-style entry data and client ERP tables.

Outputs (data/synthetic/*.parquet):
  importer, part_master, entry_header, entry_line, entry_tariff, invoices, exports, defect_log

ALL DATA IS SYNTHETIC. Importers, suppliers and parts are fictional. HTS codes and general duty rates come from
the USITC HTS pull (data/reference/hts_reference.csv); IEEPA Chapter 99 lines come from
config/ieepa_synth_schedule.csv, a simplified view of data/reference/ieepa_ch99.csv.

Design: defects are injected while lines are generated, so every duty amount is consistent with what the
(fictional) filer declared. The ground truth for each injected defect is written to defect_log.
"""
from __future__ import annotations

import random
import re
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
import pandas as pd
import yaml

from common.paths import CONFIG, REFERENCE, SYNTH
from common.tariff_stack import CAPPED_DUTY, DUTY, EXEMPTION, ZERO_AT_CAP, Layer, Stack
from synth.names import address, entry_number, mid, supplier_name
from synth.schedule import Schedule, to_line

ATTRS = {
    "IMP-A": ["FRONT", "REAR", "LEFT", "RIGHT", "HEAVY DUTY", "OE SPEC", "PREMIUM", "ECONOMY", "CERAMIC",
              "PERFORMANCE"],
    "IMP-B": ["BLACK", "WHITE", "STAINLESS", "COMPACT", "DELUXE", "4 PIECE", "LARGE", "SMART", "MINI", "CLASSIC"],
    "IMP-C": ["NAVY", "OLIVE", "HEATHER GREY", "SLIM FIT", "RELAXED", "WOMENS", "MENS", "YOUTH", "BLACK",
              "STONE"],
}
ABBREV = {"ASSEMBLY": "ASSY", "FRONT": "FRT", "REAR": "RR", "STAINLESS": "SS", "PREMIUM": "PREM",
          "COTTON": "CTN", "LEATHER": "LTHR", "WIRELESS": "WRLS", "HEAVY DUTY": "HD", "PULLOVER": "P/O"}

TRUCK_PORTS = {"MX": ["2304"], "CA": ["3801", "0901"]}
OCEAN_PORTS = ["2704", "2709", "1001", "1703", "5301"]


class DefectLog:
    def __init__(self):
        self.rows: list[dict] = []

    def add(self, defect_type, table, importer_id, entry=None, line=None, part=None, field=None,
            injected=None, expected=None, note=""):
        self.rows.append({
            "defect_id": f"D{len(self.rows) + 1:06d}", "defect_type": defect_type, "table_name": table,
            "importer_id": importer_id, "entry_number": entry, "line_number": line, "part_number": part,
            "field": field, "injected_value": None if injected is None else str(injected),
            "expected_value": None if expected is None else str(expected), "note": note,
        })


def load_config():
    cfg = yaml.safe_load((CONFIG / "synth.yaml").read_text())
    rules = yaml.safe_load((CONFIG / "refund_rules.yaml").read_text())
    return cfg, rules


def load_hts() -> pd.DataFrame:
    hts = pd.read_csv(REFERENCE / "hts_reference.csv", dtype=str, keep_default_na=False)
    hts = hts[hts.rate_kind.isin(["ad_valorem", "free"])].copy()
    hts["general_rate_pct"] = hts.general_rate_pct.astype(float)
    hts["usmca_free"] = hts.usmca_free.eq("True")
    return hts


def weighted(rng: random.Random, d: dict):
    keys = list(d)
    return rng.choices(keys, weights=[d[k] for k in keys])[0]


def variant_description(rng: random.Random, desc: str) -> str:
    """A near-duplicate rendering of a description: case, punctuation and abbreviation changes."""
    out = desc
    for full, short in ABBREV.items():
        if full in out and rng.random() < 0.7:
            out = out.replace(full, short)
    words = out.split()
    if len(words) > 3 and rng.random() < 0.5:
        words.insert(len(words) - 1, ",")
    out = " ".join(words).replace(" ,", ",")
    if rng.random() < 0.25:  # model code re-keyed with a hyphen (A123 -> A-123): harder to match
        out = re.sub(r"\b([A-Z])(\d{2,3})\b", r"\1-\2", out)
    return out.title() if rng.random() < 0.5 else out.lower()


# --------------------------------------------------------------------------------------------- parts
def build_parts(cfg, hts, rng, log: DefectLog):
    parts, by_hts6 = [], {h6: g for h6, g in hts.groupby("hts6")}
    by_heading = {h: g for h, g in hts.groupby("heading")}
    suppliers: dict[tuple, dict] = {}
    for imp in cfg["importers"]:
        iid = imp["importer_id"]
        n_variants = {"IMP-A": 8, "IMP-B": 10, "IMP-C": 14}[iid]
        seq = 0
        for tpl in imp["products"]:
            pool = by_hts6.get(tpl["hts6"])
            if pool is None or pool.empty:
                pool = by_heading[tpl["hts6"][:4]]
            leaves = pool.sample(n=min(2, len(pool)), random_state=rng.randint(0, 10**6)).hts10.tolist()
            used_desc = set()
            for _ in range(n_variants):
                origin = weighted(rng, imp["origins"])
                key = (iid, origin, rng.randint(0, 3))
                if key not in suppliers:
                    name = supplier_name(rng, origin)
                    street, city = address(rng, origin)
                    suppliers[key] = {"name": name, "mid": mid(origin, name, street, city)}
                sup = suppliers[key]
                for _ in range(20):
                    desc = f"{tpl['stem']} {rng.choice(ATTRS[iid])} {rng.choice('ABCDEFGHKMRTX')}{rng.randint(10, 999)}"
                    if desc not in used_desc:
                        break
                used_desc.add(desc)
                lo, hi = tpl["price"]
                seq += 1
                parts.append({
                    "importer_id": iid, "part_number": f"{iid[-1]}{seq:05d}-{rng.randint(10, 99)}",
                    "description": desc, "product_family": tpl["stem"], "expected_hts10": rng.choice(leaves),
                    "origin_country": origin,
                    "usmca_eligible": origin in ("CA", "MX") and rng.random() < imp["usmca_eligible_share"],
                    "supplier_name": sup["name"], "supplier_mid": sup["mid"],
                    "unit_price": round(rng.uniform(lo, hi), 2), "unit": tpl["unit"],
                    "popularity": float(np.exp(rng.gauss(0, 0.9))),
                })
    pm = pd.DataFrame(parts)
    pm["expected_hts6"] = pm.expected_hts10.str[:6]

    # near-duplicate parts: same item re-keyed with a reformatted description and a different HTS
    twins = []
    for imp in cfg["importers"]:
        iid = imp["importer_id"]
        cand = pm[pm.importer_id == iid].sample(n=cfg["defect_rates"]["NEAR_DUP_PART"]["pairs_per_importer"],
                                                random_state=rng.randint(0, 10**6))
        for _, p in cand.iterrows():
            alt = alt_code(hts, p.expected_hts10, rng)
            twin = p.to_dict()
            twin.update(part_number=f"{p.part_number[:-3]}-{rng.randint(10, 99)}X",
                        description=variant_description(rng, p.description), expected_hts10=alt,
                        expected_hts6=alt[:6], twin_of=p.part_number)
            twins.append(twin)
            log.add("NEAR_DUP_PART", "part_master", iid, part=twin["part_number"], field="description",
                    injected=twin["description"], expected=p.part_number,
                    note=f"near-duplicate of {p.part_number} classified {p.expected_hts10} vs {alt}")
    pm["twin_of"] = None
    pm = pd.concat([pm, pd.DataFrame(twins)], ignore_index=True)
    return pm


def alt_code(hts: pd.DataFrame, code: str, rng: random.Random) -> str:
    """A plausible misclassification: another leaf in the same heading, preferring a different subheading."""
    same_heading = hts[(hts.heading == code[:4]) & (hts.hts10 != code)]
    other_sub = same_heading[same_heading.hts6 != code[:6]]
    pool = other_sub if not other_sub.empty else same_heading
    return pool.hts10.iloc[rng.randrange(len(pool))]


# --------------------------------------------------------------------------------------------- dates
def month_weights(start: date, end: date) -> list[tuple[date, float]]:
    out, d = [], date(start.year, start.month, 1)
    while d <= end:
        w = 1.0
        if date(2025, 1, 1) <= d <= date(2025, 3, 1):
            w = 1.25  # front-loading ahead of announced tariffs
        elif date(2025, 4, 1) <= d <= date(2025, 5, 1):
            w = 0.8
        out.append((d, w))
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def business_days(month_start: date, last_day: date | None = None) -> list[date]:
    nxt = date(month_start.year + (month_start.month == 12), month_start.month % 12 + 1, 1)
    days = [month_start + timedelta(i) for i in range((nxt - month_start).days)]
    return [d for d in days if d.weekday() < 5 and (last_day is None or d <= last_day)]


def random_business_day(rng: random.Random, month_start: date, last_day: date | None = None) -> date:
    return rng.choice(business_days(month_start, last_day))


def snap_to_weekday(d: date, weekday: int) -> date:
    return d + timedelta((weekday - d.weekday()) % 7)


# --------------------------------------------------------------------------------------------- main
def stack_defects(new: list[Layer], *, stack: Stack, rng: random.Random, rates: dict, log: DefectLog, ids: tuple,
                  hts10: str, origin: str, entry_date: date, general: float, usmca_free_entry: bool) -> list[Layer]:
    """Plant wrong filings against the 2026 duty stack on a line's correct layers (`new`).

    Each mistake is only possible on some lines (its candidates); a draw is made only for a candidate, always
    from the stack-defect stream, so nothing here can shift the main stream. Every planted mistake goes to the
    defect log with what was filed and what was expected."""
    iid, en, ln, part_no = ids
    fl = next((x for x in new if x.program == "SECTION_301_FL"), None)
    s232_duty = any(x.program.startswith("SECTION_232") and x.is_duty for x in new)
    if fl is not None and fl.is_duty and rng.random() < rates["S301FL_MISSING"]:
        new = [x for x in new if x is not fl]
        log.add("S301FL_MISSING", "entry_tariff", iid, en, ln, part_no, "hts_number", None, fl.heading,
                note=f"forced-labor Section 301 duty of {fl.rate_pct}% not reported")
    elif fl is not None and fl.kind in (CAPPED_DUTY, ZERO_AT_CAP) and general > 0 \
            and rng.random() < rates["S301FL_CAP_IGNORED"]:
        cap = stack.cap_for("SECTION_301_FL", origin)
        wrong = Layer("SECTION_301_FL", cap["heading_below"], float(cap["cap_pct"]), DUTY, fl.drawback_eligible)
        new = [wrong if x is fl else x for x in new]
        log.add("S301FL_CAP_IGNORED", "entry_tariff", iid, en, ln, part_no, "rate_pct", wrong.rate_pct, fl.rate_pct,
                note=f"cap {cap['cap_pct']}% includes the column 1 rate of {general}%; expected {fl.heading}")
    elif fl is not None and fl.kind == EXEMPTION and fl.detail == "s232_goods" and s232_duty \
            and rng.random() < rates["S232_S301FL_STACKED"]:
        wrong = stack.program_layer("SECTION_301_FL", hts10, origin, entry_date, general, usmca_free_entry)
        if wrong is not None and wrong.is_duty:
            new = [wrong if x is fl else x for x in new]
            log.add("S232_S301FL_STACKED", "entry_tariff", iid, en, ln, part_no, "hts_number", wrong.heading,
                    fl.heading, note="Section 232 goods are exempt from the forced-labor duty")
    w = stack.programs["SECTION_122"]["window"]
    w0, w1 = date.fromisoformat(w["start"]), date.fromisoformat(w["end"])
    if (w0 - timedelta(45) <= entry_date < w0) or (w1 < entry_date <= w1 + timedelta(45)):
        would = stack.program_layer("SECTION_122", hts10, origin, entry_date, general, usmca_free_entry,
                                    s232_goods=s232_duty, ignore_window=True)
        if would is not None and would.is_duty and rng.random() < rates["S122_OUT_OF_WINDOW"]:
            new = [*new, would]
            log.add("S122_OUT_OF_WINDOW", "entry_tariff", iid, en, ln, part_no, "hts_number", would.heading, None,
                    note=f"applied on {entry_date} outside {w['start']} to {w['end']}")
    return new


def generate(seed: int | None = None, target_lines: int | None = None) -> dict[str, pd.DataFrame]:
    cfg, rules = load_config()
    seed = cfg["seed"] if seed is None else seed
    target_lines = cfg["target_lines"] if target_lines is None else target_lines
    rng = random.Random(seed)  # the main stream: everything round 1 drew, in the same order
    rng_stack = random.Random(seed + cfg["stack_defect_seed_offset"])
    hts = load_hts()
    hts_idx = hts.set_index("hts10")
    sched = Schedule()
    stack = Stack(ieepa=sched)
    ieepa_pos = stack.order["IEEPA"]
    as_of = date.fromisoformat(rules["as_of_date"])
    start, end = date.fromisoformat(cfg["start_date"]), date.fromisoformat(cfg["end_date"])
    dr = cfg["defect_rates"]
    log = DefectLog()

    pm = build_parts(cfg, hts, rng, log)
    importers = pd.DataFrame([{k: v for k, v in imp.items() if k not in ("products", "origins",
                                                                          "export_destinations")}
                              for imp in cfg["importers"]])

    multi_hts: dict[str, str] = {}
    for _iid, g in pm[pm.twin_of.isna()].groupby("importer_id"):
        for _, p in g.sample(n=dr["MULTI_HTS_PART"]["parts_per_importer"],
                             random_state=rng.randint(0, 10**6)).iterrows():
            multi_hts[p.part_number] = alt_code(hts, p.expected_hts10, rng)
    twins_of = pm[pm.twin_of.notna()].set_index("twin_of")
    parts_by = {k: g for k, g in pm[pm.twin_of.isna()].groupby(["importer_id", "origin_country"])}
    pm_idx = pm.set_index("part_number")

    headers, lines, tariffs, invoices = [], [], [], []
    seq_by_filer: dict[str, int] = defaultdict(lambda: 100000)
    inv_seq_by: dict[str, int] = defaultdict(int)
    mpf = cfg["mpf"]

    def run_segment(rng: random.Random, months: list[tuple[date, float]], seg_lines: float,
                    last_day: date | None = None) -> None:
        """Generate one date range. Every random draw for the entries comes from `rng`."""
        for imp in cfg["importers"]:
            iid, n_target = imp["importer_id"], int(seg_lines * imp["line_share"])
            n_lines_made = 0
            while n_lines_made < n_target:
                origin = weighted(rng, imp["origins"])
                pool = parts_by.get((iid, origin))
                if pool is None:
                    continue
                entry_date = random_business_day(rng, rng.choices([m for m, _ in months],
                                                                  weights=[w for _, w in months])[0], last_day)
                informal = rng.random() < cfg["informal_entry_share"]
                n = rng.randint(1, 2) if informal else min(cfg["lines_per_entry"]["max"],
                                                            1 + int(np.random.default_rng(rng.randint(0, 10**9))
                                                                    .poisson(cfg["lines_per_entry"]["mean"] - 1)))
                seq_by_filer[imp["filer_code"]] += rng.randint(1, 9)
                en = entry_number(imp["filer_code"], seq_by_filer[imp["filer_code"]])
                port = rng.choice(TRUCK_PORTS.get(origin, OCEAN_PORTS))
                inv_seq_by[iid] += 1
                inv_no = f"INV{iid[-1]}{entry_date:%y}{inv_seq_by[iid]:06d}"
                entry_lines, entry_tariffs = [], []
                chosen = pool.sample(n=n, replace=True, weights="popularity", random_state=rng.randint(0, 10**6))
                for ln, (_, p) in enumerate(chosen.iterrows(), start=1):
                    if p.part_number in twins_of.index and rng.random() < 0.4:
                        twin_pn = twins_of.loc[p.part_number, "part_number"]
                        p = pm_idx.loc[twin_pn].copy()
                        p["part_number"] = twin_pn
                    part_no = p["part_number"]
                    unit_price = float(p["unit_price"])
                    line_value = (rng.uniform(200, 2300) / n) if informal else float(
                        np.clip(np.exp(rng.gauss(np.log(14000), 0.9)), 500, 400000))
                    qty = max(1, int(round(line_value / unit_price)))
                    invoice_value = round(qty * unit_price, 2)
                    entered_value = int(round(invoice_value))

                    declared_origin = p["origin_country"]
                    if rng.random() < dr["ORIGIN_MISMATCH"]:
                        others = [c for c in imp["origins"] if c != declared_origin]
                        declared_origin = rng.choice(others)
                        log.add("ORIGIN_MISMATCH", "entry_line", iid, en, ln, part_no, "country_of_origin",
                                declared_origin, p["origin_country"])
                    hts10 = p["expected_hts10"]
                    if part_no in multi_hts and rng.random() < dr["MULTI_HTS_PART"]["line_share_within_part"]:
                        hts10 = multi_hts[part_no]
                        log.add("MULTI_HTS_PART", "entry_line", iid, en, ln, part_no, "hts10", hts10,
                                p["expected_hts10"])
                    line_mid = p["supplier_mid"]
                    if rng.random() < dr["MISSING_MID"]:
                        line_mid = None
                        log.add("MISSING_MID", "entry_line", iid, en, ln, part_no, "mid", None, p["supplier_mid"])
                    if rng.random() < dr["VALUE_MISMATCH"]:
                        u = rng.random()
                        # 15% are subtle (1 to 2 percent under), below the check's tolerance: a deliberate miss
                        factor = (rng.uniform(0.98, 0.99) if u < 0.15 else rng.uniform(0.6, 0.88) if u < 0.75
                                  else rng.uniform(1.12, 1.3))
                        entered_value = int(round(invoice_value * factor))
                        log.add("VALUE_MISMATCH", "entry_line", iid, en, ln, part_no, "entered_value",
                                entered_value, invoice_value, note="subtle" if u < 0.15 else "")
                    spi = None
                    eligible_usmca = bool(p["usmca_eligible"]) and declared_origin == p["origin_country"] \
                        and declared_origin in ("CA", "MX")
                    if eligible_usmca:
                        if rng.random() < dr["USMCA_NO_SPI"]:
                            log.add("USMCA_NO_SPI", "entry_line", iid, en, ln, part_no, "spi_code", None, "S")
                        else:
                            spi = "S"

                    h = hts_idx.loc[hts10]
                    general = float(h.general_rate_pct)
                    usmca_free_entry = spi == "S" and bool(h.usmca_free)
                    base_rate = 0.0 if usmca_free_entry else general
                    # correct layers for this product, origin and date; IEEPA is taken from the schedule below
                    # because its two planted defects work on the schedule's own rows
                    new = [x for x in stack.layers_for(hts10, declared_origin, entry_date, general,
                                                       usmca_claimed=spi == "S", usmca_duty_free=usmca_free_entry)
                           if x.program != "IEEPA"]
                    ieepa = sched.lines_for(declared_origin, entry_date, usmca_claimed=spi == "S",
                                            base_rate_pct=general)
                    if ieepa and rng.random() < dr["CH99_MISSING"]:
                        log.add("CH99_MISSING", "entry_tariff", iid, en, ln, part_no, "hts_number", None,
                                ";".join(c.heading for c in ieepa), note="IEEPA Chapter 99 line(s) not reported")
                        ieepa = []
                    elif not ieepa and spi != "S":
                        near = [r for eff, fin, r in sched.windows_for(declared_origin)
                                if (eff - timedelta(45) <= entry_date < eff) or (fin < entry_date <= fin + timedelta(45))]
                        if near and rng.random() < dr["CH99_OUT_OF_WINDOW"]:
                            r = rng.choice(near)
                            ieepa = [to_line(r, general)]
                            log.add("CH99_OUT_OF_WINDOW", "entry_tariff", iid, en, ln, part_no, "hts_number",
                                    r["heading"], None,
                                    note=f"applied on {entry_date} outside {r['effective_date']} to {r['end_date']}")
                    new = stack_defects(new, stack=stack, rng=rng_stack, rates=cfg["stack_defect_rates"], log=log,
                                        ids=(iid, en, ln, part_no), hts10=hts10, origin=declared_origin,
                                        entry_date=entry_date, general=general, usmca_free_entry=usmca_free_entry)
                    # reporting order: Section 301 rows, IEEPA, Section 122, Section 232, then the product row
                    line_tariffs = [(x.program, x.heading, x.rate_pct, x.program) for x in new
                                    if stack.order[x.program] < ieepa_pos]
                    line_tariffs += [("IEEPA", c.heading, c.rate_pct, c.program) for c in ieepa]
                    line_tariffs += [(x.program, x.heading, x.rate_pct, x.program) for x in new
                                     if stack.order[x.program] > ieepa_pos]
                    line_tariffs.append(("BASE", hts10, base_rate, "MFN" if spi != "S" else "USMCA"))
                    for tseq, (ttype, num, rate, prog) in enumerate(line_tariffs, start=1):
                        entry_tariffs.append({
                            "entry_number": en, "line_number": ln, "tariff_seq": tseq, "tariff_type": ttype,
                            "hts_number": num.replace(".", ""), "program": prog, "rate_pct": rate,
                            "duty_amount": round(entered_value * rate / 100, 2),
                        })
                    entry_lines.append({
                        "entry_number": en, "line_number": ln, "part_number": part_no, "hts10": hts10,
                        "country_of_origin": declared_origin, "mid": line_mid, "entered_value": entered_value,
                        "spi_code": spi, "quantity": qty, "unit": p["unit"], "invoice_number": inv_no,
                        "invoice_line": ln,
                    })
                    invoices.append({
                        "invoice_number": inv_no, "invoice_line": ln, "importer_id": iid,
                        "supplier_name": p["supplier_name"],
                        "invoice_date": entry_date - timedelta(rng.randint(12, 40)),
                        "part_number": part_no, "quantity": qty, "unit_price": unit_price,
                        "invoice_value": invoice_value, "currency": "USD", "incoterm": "FOB",
                    })

                total_value = sum(x["entered_value"] for x in entry_lines)
                total_duty = round(sum(t["duty_amount"] for t in entry_tariffs), 2)
                # duplicates are appended after header totals are struck, as a re-keyed line would be
                for x in list(entry_lines):
                    if rng.random() < dr["DUPLICATE_LINE"]:
                        new_ln = len(entry_lines) + 1
                        entry_lines.append({**x, "line_number": new_ln})
                        entry_tariffs.extend({**t, "line_number": new_ln} for t in entry_tariffs
                                             if t["line_number"] == x["line_number"])
                        log.add("DUPLICATE_LINE", "entry_line", iid, en, new_ln, x["part_number"], "line_number",
                                new_ln, x["line_number"])
                lines.extend(entry_lines)
                tariffs.extend(entry_tariffs)
                n_lines_made += len(entry_lines)

                lq = cfg["liquidation"]
                extended = rng.random() < lq["extension_share"]
                sched_liq = snap_to_weekday(entry_date + timedelta(lq["lag_days_mean"] + rng.randint(
                    -lq["lag_days_jitter"], lq["lag_days_jitter"]) + (lq["extension_days"] if extended else 0)),
                    lq["snap_to_weekday"])
                liquidated = sched_liq <= as_of
                headers.append({
                    "entry_number": en, "entry_type": "11" if informal else "01", "importer_id": iid,
                    "importer_number": imp["importer_number"], "filer_code": imp["filer_code"],
                    "entry_date": entry_date,
                    "entry_summary_date": entry_date + timedelta(rng.randint(cfg["entry_summary_lag_days"]["min"],
                                                                             cfg["entry_summary_lag_days"]["max"])),
                    "port_code": port, "mode_of_transport": "truck" if port in ("2304", "3801", "0901") else "ocean",
                    "broker_id": cfg["brokers"][iid]["truck" if port in ("2304", "3801", "0901") else "ocean"]["broker_id"],
                    "country_of_export": origin,
                    "liquidation_status": "LIQUIDATED" if liquidated else ("EXTENDED" if extended else "UNLIQUIDATED"),
                    "liquidation_date": sched_liq if liquidated else None, "extension_flag": extended,
                    # the date ACE has scheduled the entry to liquidate (ACE report ES-010 shows it); the PSC
                    # window is counted back from it. Equal to liquidation_date once the entry has liquidated.
                    "scheduled_liquidation_date": sched_liq,
                    "protest_filed": False, "protest_date": None,
                    "header_total_entered_value": total_value, "header_total_duty": total_duty,
                    "mpf_amount": 0.0 if informal else round(min(max(total_value * mpf["rate_pct"] / 100,
                                                                         mpf["min_usd"]), mpf["max_usd"]), 2),
                })

    # segment 1: the round 1 date range, on the main stream
    months = month_weights(start, end)
    run_segment(rng, months, target_lines)
    n_lines_seg1 = len(lines)
    # later segments: own stream each, same lines per unit of month weight as segment 1
    seg_rngs = []
    for seg in cfg.get("segments") or []:
        s0, s1 = date.fromisoformat(seg["start_date"]), date.fromisoformat(seg["end_date"])
        seg_months = month_weights(s0, s1)
        last_m, last_w = seg_months[-1]
        seg_months[-1] = (last_m, last_w * len(business_days(last_m, s1)) / len(business_days(last_m)))  # partial month
        seg_rng = random.Random(seed + seg["seed_offset"])
        seg_rngs.append(seg_rng)
        run_segment(seg_rng, seg_months, target_lines * sum(w for _, w in seg_months) / sum(w for _, w in months), s1)

    eh = pd.DataFrame(headers)
    el = pd.DataFrame(lines)
    et = pd.DataFrame(tariffs)
    et_labels = et[["entry_number", "line_number", "tariff_seq", "tariff_type", "program"]]
    et = et.drop(columns=["tariff_type", "program"])

    # protests on liquidated entries that carried IEEPA duty
    ieepa_entries = set(et_labels.loc[et_labels.tariff_type.eq("IEEPA"), "entry_number"])
    pshare = cfg["protest"]["share_of_liquidated_ieepa_entries"]
    for i, r in eh.iterrows():
        if r.liquidation_status == "LIQUIDATED" and r.entry_number in ieepa_entries \
                and rng.random() < pshare.get(r.importer_id, 0):
            pdate = r.liquidation_date + timedelta(rng.randint(cfg["protest"]["filed_days_after_liquidation"]["min"],
                                                               cfg["protest"]["filed_days_after_liquidation"]["max"]))
            if pdate <= as_of:
                eh.at[i, "protest_filed"] = True
                eh.at[i, "protest_date"] = pdate

    # exports: round 1 lines on the main stream, then each later segment's lines on its own stream
    exports = build_exports(cfg, rng, eh, el.iloc[:n_lines_seg1], pm, as_of)
    for seg_rng in seg_rngs:  # one later segment today; lines of all later segments share the tail of `el`
        more = build_exports(cfg, seg_rng, eh, el.iloc[n_lines_seg1:], pm, as_of, id_offset=len(exports))
        exports = pd.concat([exports, more], ignore_index=True)
        break
    # Lot reference: a share of shipments lost it (the ERP did not keep the receipt lot). Drawn from a fourth
    # stream, after everything else, so no earlier value moves (D090). Blank means direct identification of the
    # import cannot be shown from the extract.
    rng_lot = random.Random(seed + cfg["export_lot"]["seed_offset"])
    lost = [rng_lot.random() < cfg["export_lot"]["missing_rate"] for _ in range(len(exports))]
    exports["lot_line_number"] = exports.lot_line_number.astype("Int64")
    exports.loc[lost, "lot_entry_number"] = None
    exports.loc[lost, "lot_line_number"] = pd.NA
    inv = pd.DataFrame(invoices)
    # twin_of is generator ground truth (kept in defect_log), not something an ERP would hold
    pm_out = pm.drop(columns=["popularity", "twin_of"])
    importers = importers[["importer_id", "name", "importer_number", "filer_code", "industry",
                           "cit_action_filed", "cit_action_date"]]
    dl = pd.DataFrame(log.rows)
    brokers = pd.DataFrame([{"broker_id": b["broker_id"], "broker_name": b["name"], "importer_id": iid, "mode_of_transport": mode}
                            for iid, modes in cfg["brokers"].items() for mode, b in modes.items()])
    return {"importer": importers, "broker": brokers, "part_master": pm_out, "entry_header": eh, "entry_line": el,
            "entry_tariff": et, "invoices": inv, "exports": exports, "defect_log": dl}


def build_exports(cfg, rng, eh, el, pm, as_of, id_offset: int = 0) -> pd.DataFrame:
    rows = []
    hdr = eh.set_index("entry_number")
    pmi = pm.set_index("part_number")
    for imp in cfg["importers"]:
        share = imp["exports_share_of_import_qty"]
        if not share:
            continue
        iid = imp["importer_id"]
        lines = el[el.entry_number.map(hdr.importer_id).eq(iid) & el.entry_number.map(hdr.entry_type).eq("01")]
        p_pick = share / 0.04 * 0.15
        for _, x in lines.iterrows():
            if rng.random() >= p_pick:
                continue
            d = hdr.at[x.entry_number, "entry_date"] + timedelta(rng.randint(15, 900))
            if d > as_of - timedelta(30):
                continue
            p = pmi.loc[x.part_number]
            qty = max(1, int(x.quantity * rng.uniform(0.1, 0.4)))
            unit_value = round(float(p.unit_price) * rng.uniform(1.2, 1.5), 2)
            rows.append({
                "export_id": f"X{iid[-1]}{id_offset + len(rows) + 1:06d}", "importer_id": iid, "export_date": d,
                "part_number": x.part_number, "schedule_b": p.expected_hts10, "destination_country":
                    weighted(rng, imp["export_destinations"]), "quantity": qty, "unit_value": unit_value,
                "export_value": round(qty * unit_value, 2),
                "itn": f"X{d:%Y%m%d}{rng.randint(0, 999999):06d}",
                # the receipt lot the shipment was picked from: the import line itself (no draw needed)
                "lot_entry_number": x.entry_number, "lot_line_number": int(x.line_number),
            })
    cols = ["export_id", "importer_id", "export_date", "part_number", "schedule_b", "destination_country",
            "quantity", "unit_value", "export_value", "itn", "lot_entry_number", "lot_line_number"]
    return pd.DataFrame(rows, columns=cols).sort_values(["importer_id", "export_date"]).reset_index(drop=True)


def write(tables: dict[str, pd.DataFrame]) -> None:
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_parquet(SYNTH / f"{name}.parquet", index=False)


def main():
    tables = generate()
    write(tables)
    for k, v in tables.items():
        print(f"{k:14s} {len(v):>7,d} rows")
    print(tables["defect_log"].defect_type.value_counts().to_string())


if __name__ == "__main__":
    main()
