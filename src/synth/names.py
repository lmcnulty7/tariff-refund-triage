"""Fictional supplier names, addresses, MIDs and entry numbers.

Supplier names are built from invented syllables so they do not collide with real companies.
"""
from __future__ import annotations

import random

SYLLABLES = ["tal", "vor", "en", "ka", "mir", "dex", "lo", "ran", "sil", "ve", "nor", "qua", "bel", "tor",
             "ix", "sa", "ren", "mo", "zan", "pe", "lu", "cor", "fen", "da"]
NOUNS = ["Industrial", "Precision", "Manufacturing", "Components", "Works", "Products", "Trading", "Textile",
         "Electric", "Home", "Apparel", "Metal"]
SUFFIX = {"CN": "Co., Ltd.", "VN": "Co., Ltd.", "TW": "Co., Ltd.", "KR": "Co., Ltd.", "JP": "K.K.",
          "MX": "S.A. de C.V.", "CA": "Inc.", "DE": "GmbH", "IN": "Pvt. Ltd.", "BR": "Ltda."}
CITIES = {"CN": ["Ningbo", "Shenzhen", "Dongguan", "Suzhou"], "VN": ["Hanoi", "Binh Duong", "Haiphong"],
          "TW": ["Taichung", "Taoyuan"], "KR": ["Incheon", "Busan"], "JP": ["Nagoya", "Osaka"],
          "MX": ["Monterrey", "Saltillo", "Queretaro", "Tijuana"], "CA": ["Windsor", "Mississauga", "Guelph"],
          "DE": ["Stuttgart", "Bremen"], "IN": ["Pune", "Chennai", "Tiruppur"], "BR": ["Curitiba", "Campinas"]}


CA_PROVINCE = {"Windsor": "XO", "Mississauga": "XO", "Guelph": "XO"}


def supplier_name(rng: random.Random, country: str) -> str:
    word = "".join(rng.choice(SYLLABLES) for _ in range(rng.choice([2, 3]))).capitalize()
    return f"{word} {rng.choice(NOUNS)} {SUFFIX[country]}"


def address(rng: random.Random, country: str) -> tuple[str, str]:
    return f"{rng.randint(100, 9899)} {rng.choice(['Industrial', 'Harbor', 'Export', 'Zone'])} Road", rng.choice(
        CITIES[country])


def mid(country: str, name: str, street: str, city: str) -> str:
    """Manufacturer ID per the CBP construction: ISO country, first 3 letters of the first two name words,
    up to 4 digits of the street number, first 3 letters of the city (see docs/data_dictionary.md)."""
    words = [w for w in name.replace(",", " ").replace(".", " ").split() if w.isalpha()]
    part1 = (words[0][:3] if words else "").upper()
    part2 = (words[1][:3] if len(words) > 1 else "").upper()
    digits = "".join(c for c in street.split()[0] if c.isdigit())[:4]
    # Canadian MIDs start with a province code, never "CA"; the synthetic Canadian cities are in Ontario (XO)
    prefix = CA_PROVINCE.get(city, "XO") if country == "CA" else country
    return f"{prefix}{part1}{part2}{digits}{city.replace(' ', '')[:3].upper()}"


def luhn_digit(num: str) -> int:
    total = 0
    for i, ch in enumerate(reversed(num)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            d = d - 9 if d > 9 else d
        total += d
    return (10 - total % 10) % 10


def entry_number(filer_code: str, seq: int) -> str:
    """Filer code + 7-digit sequence + check digit. Luhn is a stand-in for CBP's check digit (DECISIONS.md)."""
    body = f"{seq:07d}"
    numeric = "".join(str(ord(c) % 10) if not c.isdigit() else c for c in filer_code) + body
    return f"{filer_code}-{body}-{luhn_digit(numeric)}"
