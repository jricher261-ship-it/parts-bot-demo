# -*- coding: utf-8 -*-
"""Поиск объявлений через официальный eBay Finding API.

Документация: https://developer.ebay.com/api-docs/user-guides/static/finding/finding-landing.html
Нужен только EBAY_APP_ID (бесплатная регистрация на developer.ebay.com).
"""
import os
from dataclasses import dataclass, field
from urllib.parse import quote

import httpx

FINDING_URL = "https://svcs.ebay.com/services/search/FindingService/v1"

OPERATION = "findItemsAdvanced"
SERVICE_VERSION = "1.0.0"
RESPONSE_FORMAT = "JSON"


@dataclass
class Listing:
    item_id: str
    title: str
    price: float
    currency: str
    url: str
    condition: str = ""
    image: str = ""
    location: str = ""
    # служебное: сырые данные для AI
    raw: dict = field(default_factory=dict)


def search(keywords: str, limit: int = 25, offset: int = 0) -> list[Listing]:
    """Искать лоты по ключевым словам. Без APP_ID — демо-заглушка."""
    app_id = os.getenv("EBAY_APP_ID", "").strip()
    if not app_id:
        return _demo_listings(keywords, limit, offset)

    params = {
        "OPERATION-NAME": OPERATION,
        "SERVICE-VERSION": SERVICE_VERSION,
        "SECURITY-APPNAME": app_id,
        "RESPONSE-DATA-FORMAT": RESPONSE_FORMAT,
        "keywords": keywords,
        "paginationInput.entriesPerPage": min(limit, 100),
        "paginationInput.pageNumber": offset // max(limit, 1) + 1,
        # Только Buy It Now, актуальные лоты
        "itemFilter(0).name": "ListingType",
        "itemFilter(0).value": "FixedPrice",
        "sortOrder": "BestMatch",
    }
    with httpx.Client(timeout=20) as client:
        resp = client.get(FINDING_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    items = (
        data.get("findItemsAdvancedResponse", [{}])[0]
        .get("searchResult", [{}])[0]
        .get("item", [])
    )
    out = []
    for it in items:
        try:
            price = float(it["sellingStatus"][0]["convertedCurrentPrice"][0]["__value__"])
            currency = it["sellingStatus"][0]["convertedCurrentPrice"][0]["@currencyId"]
            out.append(Listing(
                item_id=it["itemId"][0],
                title=it["title"][0],
                price=price,
                currency=currency,
                url=it["viewItemURL"][0],
                condition=(it.get("condition", [{}])[0].get("conditionDisplayName", [""]) or [""])[0],
                image=(it.get("galleryURL", [""]) or [""])[0],
                location=(it.get("location", [""]) or [""])[0],
                raw={"shipping": (it.get("shippingInfo", [{}])[0].get("shippingServiceCost", [{}])[0].get("__value__", "?"))},
            ))
        except (KeyError, IndexError, ValueError):
            continue
    return out


def _demo_listings(keywords: str, limit: int, offset: int) -> list[Listing]:
    """Демо-режим без APP_ID — чтобы показать заказчику интерфейс до получения ключа."""
    base = [
        ("BMW F30 3-Series Nose Cut 2016 Front Clip", 1450, "US"),
        ("Mercedes W205 C-Class передний ноускат рестайл", 1900, "DE"),
        ("BMW B58 Engine 3.0L Turbo Complete 45k miles", 4200, "US"),
        ("Audi A6 C7 салон кожа сиденья комплект", 980, "PL"),
        ("VW Golf 7 GTI комплект колёс 19 BBS", 760, "DE"),
        ("Porsche Macan разбор 2018 передок фары бампер", 3200, "US"),
        ("Toyota Land Cruiser 200 салон кожаный беж", 1500, "AE"),
        ("BMW M4 S55 Двигатель комплектный", 8900, "US"),
        ("Audi Q5 8R АКПП Tiptronic 3.0 TDI", 2100, "DE"),
        ("Mercedes W222 S-Class салон сиденья массаж", 2600, "AE"),
        ("Lexus LX570 комплект колёс R21 оригинал", 1300, "US"),
        ("Nissan GTR R35 VR38 передний ноускат", 5400, "US"),
        # --- расширенный пул, чтобы «Искать ещё» работало в демо ---
        ("BMW X5 F15 салон кожа panorama полный комплект", 1750, "DE"),
        ("Mercedes GLE W166 передний ноускат AMG", 2800, "US"),
        ("Audi A4 B9 двигатель CWP 2.0 TFSI комплектный", 3400, "DE"),
        ("Porsche Cayenne 958 разбор 2015 кожа Bose", 4100, "US"),
        ("BMW 5 Series G30 колёса 19 M спицы комплект", 890, "DE"),
        ("Toyota Camry XV70 салон кожа сиденья", 1120, "AE"),
        ("VW Touareg NF 3.0 TDI двигатель CRC", 3900, "DE"),
        ("Audi Q7 4M АКПП 8HP complete", 2400, "US"),
        ("Lexus RX 350 колёса R20 оригинал комплект", 980, "US"),
        ("Mercedes E W213 ноускат рестайл Multibeam LED", 3100, "DE"),
        ("BMW X6 F16 салон кожа панорама", 1950, "US"),
        ("Ford Mustang 2018 передний клип разбор", 2900, "US"),
        ("Audi A8 D4 салон массаж вентиляция полный", 2250, "DE"),
        ("BMW 7 G11 двигатель B58 3.0 комплектный", 5600, "US"),
        ("Mercedes GLS X166 колёса R21 AMG", 1450, "AE"),
        ("Porsche Panamera 971 ноускат фары matrix LED", 4700, "US"),
        ("Toyota Land Cruiser 300 салон кожа", 2600, "AE"),
        ("VW Passat B8 двигатель DFG 2.0 TSI", 2600, "DE"),
        ("Audi RS6 C7 разбор полный V8 4.0T", 9800, "DE"),
        ("BMW X3 G01 АКПП 8HP", 1900, "US"),
        ("Lexus GS F салон кожа марк левинсон", 1350, "US"),
        ("Mercedes S W222 ноускат рестайл", 3300, "DE"),
        ("Nissan Patrol Y62 салон кожа беж", 1600, "AE"),
        ("Hyundai Genesis G80 двигатель 3.8 комплектный", 3100, "US"),
    ]
    out = []
    for i, (title, price, loc) in enumerate(base[offset:offset + limit]):
        n = offset + i + 1
        out.append(Listing(
            item_id=f"DEMO-{n:05d}",
            title=title,
            price=float(price),
            currency="USD",
            # ссылка открывает реальную выдачу eBay по запросу лота
            url=f"https://www.ebay.com/sch/i.html?_nkw={quote(title)}",
            condition="Used",
            location=loc,
            raw={"demo": True},
        ))
    return out
