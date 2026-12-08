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
    # поисковый запрос для ссылки (EN) — по нему eBay реально находит лоты
    query: str = ""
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
        # (название, цена, локация, EN-поисковый запрос для ссылки на выдачу)
        ("BMW F30 3-Series Nose Cut 2016 Front Clip", 1450, "US", "BMW F30 nose cut front clip"),
        ("Mercedes W205 C-Class передний ноускат рестайл", 1900, "DE", "Mercedes W205 front clip nose cut"),
        ("BMW B58 Engine 3.0L Turbo Complete 45k miles", 4200, "US", "BMW B58 engine complete"),
        ("Audi A6 C7 салон кожа сиденья комплект", 980, "PL", "Audi A6 C7 leather interior seats"),
        ("VW Golf 7 GTI комплект колёс 19 BBS", 760, "DE", "VW Golf GTI wheels 19 set"),
        ("Porsche Macan разбор 2018 передок фары бампер", 3200, "US", "Porsche Macan front bumper headlights"),
        ("Toyota Land Cruiser 200 салон кожаный беж", 1500, "AE", "Toyota Land Cruiser 200 leather interior seats"),
        ("BMW M4 S55 Двигатель комплектный", 8900, "US", "BMW S55 M4 engine complete"),
        ("Audi Q5 8R АКПП Tiptronic 3.0 TDI", 2100, "DE", "Audi Q5 8R transmission gearbox"),
        ("Mercedes W222 S-Class салон сиденья массаж", 2600, "AE", "Mercedes W222 S Class leather seats"),
        ("Lexus LX570 комплект колёс R21 оригинал", 1300, "US", "Lexus LX570 wheels 21 set"),
        ("Nissan GTR R35 VR38 передний ноускат", 5400, "US", "Nissan GTR R35 front clip"),
        # --- расширенный пул, чтобы «Искать ещё» работало в демо ---
        ("BMW X5 F15 салон кожа panorama полный комплект", 1750, "DE", "BMW X5 F15 leather interior seats"),
        ("Mercedes GLE W166 передний ноускат AMG", 2800, "US", "Mercedes GLE W166 front clip AMG"),
        ("Audi A4 B9 двигатель CWP 2.0 TFSI комплектный", 3400, "DE", "Audi A4 B9 engine 2.0 TFSI"),
        ("Porsche Cayenne 958 разбор 2015 кожа Bose", 4100, "US", "Porsche Cayenne 958 leather interior"),
        ("BMW 5 Series G30 колёса 19 M спицы комплект", 890, "DE", "BMW G30 wheels 19 set M"),
        ("Toyota Camry XV70 салон кожа сиденья", 1120, "AE", "Toyota Camry leather seats interior"),
        ("VW Touareg NF 3.0 TDI двигатель CRC", 3900, "DE", "VW Touareg 3.0 TDI engine CRC"),
        ("Audi Q7 4M АКПП 8HP complete", 2400, "US", "Audi Q7 4M gearbox 8HP"),
        ("Lexus RX 350 колёса R20 оригинал комплект", 980, "US", "Lexus RX350 wheels 20 set"),
        ("Mercedes E W213 ноускат рестайл Multibeam LED", 3100, "DE", "Mercedes W213 front clip LED"),
        ("BMW X6 F16 салон кожа панорама", 1950, "US", "BMW X6 F16 leather interior"),
        ("Ford Mustang 2018 передний клип разбор", 2900, "US", "Ford Mustang 2018 front clip"),
        ("Audi A8 D4 салон массаж вентиляция полный", 2250, "DE", "Audi A8 D4 leather interior seats"),
        ("BMW 7 G11 двигатель B58 3.0 комплектный", 5600, "US", "BMW G11 B58 engine"),
        ("Mercedes GLS X166 колёса R21 AMG", 1450, "AE", "Mercedes GLS X166 wheels 21 AMG"),
        ("Porsche Panamera 971 ноускат фары matrix LED", 4700, "US", "Porsche Panamera 971 front bumper LED"),
        ("Toyota Land Cruiser 300 салон кожа", 2600, "AE", "Toyota Land Cruiser 300 leather interior"),
        ("VW Passat B8 двигатель DFG 2.0 TSI", 2600, "DE", "VW Passat B8 engine 2.0 TSI"),
        ("Audi RS6 C7 разбор полный V8 4.0T", 9800, "DE", "Audi RS6 C7 parts"),
        ("BMW X3 G01 АКПП 8HP", 1900, "US", "BMW X3 G01 gearbox 8HP"),
        ("Lexus GS F салон кожа марк левинсон", 1350, "US", "Lexus GS F leather interior"),
        ("Mercedes S W222 ноускат рестайл", 3300, "DE", "Mercedes W222 front clip"),
        ("Nissan Patrol Y62 салон кожа беж", 1600, "AE", "Nissan Patrol Y62 leather interior"),
        ("Hyundai Genesis G80 двигатель 3.8 комплектный", 3100, "US", "Hyundai Genesis G80 3.8 engine"),
    ]
    out = []
    for i, (title, price, loc, query) in enumerate(base[offset:offset + limit]):
        n = offset + i + 1
        out.append(Listing(
            item_id=f"DEMO-{n:05d}",
            title=title,
            price=float(price),
            currency="USD",
            # ссылка открывает реальную выдачу eBay по EN-запросу лота
            url=f"https://www.ebay.com/sch/i.html?_nkw={quote(query or title)}",
            condition="Used",
            location=loc,
            query=query,
            raw={"demo": True},
        ))
    return out
