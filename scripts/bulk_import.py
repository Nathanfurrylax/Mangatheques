#!/usr/bin/env python3
"""Import ISBNs from isbns.txt (one ISBN per line) into Supabase."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any

import requests
from supabase import Client, create_client

REQUEST_TIMEOUT = 10
VOLUME_PATTERN = re.compile(
    r"\b(?:tome|vol(?:ume)?\.?|n[°ºo.]?)\s*#?\s*0*(\d{1,4})\b",
    re.IGNORECASE,
)


def normalize_isbn(value: str) -> str:
    return re.sub(r"[\s-]", "", value).upper()


def canonicalize_isbn(value: str) -> str:
    isbn = normalize_isbn(value)
    if re.fullmatch(r"\d{13}", isbn):
        checksum = sum(int(digit) * (1 if index % 2 == 0 else 3) for index, digit in enumerate(isbn[:12]))
        if (10 - checksum % 10) % 10 != int(isbn[-1]):
            raise ValueError("chiffre de contrôle ISBN-13 invalide")
        return isbn

    if re.fullmatch(r"\d{9}[\dX]", isbn):
        checksum = sum((10 - index) * (10 if digit == "X" else int(digit))
                       for index, digit in enumerate(isbn))
        if checksum % 11 != 0:
            raise ValueError("chiffre de contrôle ISBN-10 invalide")
        isbn13_prefix = "978" + isbn[:9]
        checksum13 = sum(
            int(digit) * (1 if index % 2 == 0 else 3)
            for index, digit in enumerate(isbn13_prefix)
        )
        return isbn13_prefix + str((10 - checksum13 % 10) % 10)

    raise ValueError("format ISBN-10/ISBN-13 invalide")


def extract_series_title(title: str) -> tuple[str, int | None]:
    match = VOLUME_PATTERN.search(title)
    if not match:
        return title.strip(), None
    series_title = (title[: match.start()] + title[match.end() :]).strip(" , -:|()[]")
    series_title = re.sub(r"\s+", " ", series_title)
    return series_title or title.strip(), int(match.group(1))


def google_books_metadata(isbn: str, http: requests.Session) -> dict[str, Any] | None:
    response = http.get(
        "https://www.googleapis.com/books/v1/volumes",
        params={"q": f"isbn:{isbn}", "maxResults": 1},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    items = response.json().get("items", [])
    if not items:
        return None

    volume_info = items[0].get("volumeInfo", {})
    title = volume_info.get("title")
    if not title:
        return None
    series_title, volume_number = extract_series_title(title)
    industry_ids = volume_info.get("industryIdentifiers", [])
    returned_isbn = next(
        (identifier.get("identifier") for identifier in industry_ids
         if identifier.get("type") == "ISBN_13"),
        isbn,
    )
    image_links = volume_info.get("imageLinks", {})
    price = items[0].get("saleInfo", {}).get("listPrice", {}).get("amount")
    return {
        "isbn": normalize_isbn(returned_isbn),
        "series_title": series_title,
        "volume_number": volume_number,
        "publisher": volume_info.get("publisher"),
        "cover_url": image_links.get("thumbnail"),
        "retail_price": price,
    }


def open_library_metadata(isbn: str, http: requests.Session) -> dict[str, Any] | None:
    response = http.get(
        "https://openlibrary.org/api/books",
        params={"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    data = response.json().get(f"ISBN:{isbn}")
    if not data or not data.get("title"):
        return None

    series_title, volume_number = extract_series_title(data["title"])
    publishers = data.get("publishers", [])
    cover = data.get("cover", {})
    return {
        "isbn": isbn,
        "series_title": series_title,
        "volume_number": volume_number,
        "publisher": publishers[0].get("name") if publishers else None,
        "cover_url": cover.get("large") or cover.get("medium"),
        "retail_price": None,
    }


def lookup_metadata(isbn: str, http: requests.Session) -> dict[str, Any] | None:
    try:
        metadata = google_books_metadata(isbn, http)
    except requests.RequestException as error:
        print(f"Google Books indisponible pour {isbn}: {error}", file=sys.stderr)
        metadata = None
    if metadata:
        return metadata

    try:
        metadata = open_library_metadata(isbn, http)
        if metadata:
            print(f"{isbn}: métadonnées obtenues via Open Library.", file=sys.stderr)
        return metadata
    except requests.RequestException as error:
        print(f"Open Library indisponible pour {isbn}: {error}", file=sys.stderr)
        return None


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"La variable d'environnement {name} est obligatoire.")
    return value


def import_one(client: Client, http: requests.Session, isbn: str) -> str:
    existing = (
        client.table("volumes")
        .select("id")
        .eq("isbn", isbn)
        .limit(1)
        .execute()
    )
    if existing.data:
        return "déjà présent"

    metadata = lookup_metadata(isbn, http)
    if not metadata:
        raise ValueError("ISBN absent de Google Books et Open Library.")
    if not metadata.get("volume_number"):
        raise ValueError(
            f"Le numéro de tome n'a pas pu être déterminé pour "
            f"« {metadata['series_title']} »; aucune insertion effectuée."
        )

    series_result = (
        client.table("series")
        .select("id")
        .eq("title", metadata["series_title"])
        .limit(1)
        .execute()
    )
    if series_result.data:
        series_id = series_result.data[0]["id"]
    else:
        series = {
            "title": metadata["series_title"],
            "publisher": metadata.get("publisher"),
            "cover_url": metadata.get("cover_url"),
        }
        created_series = client.table("series").insert(series).execute()
        if not created_series.data:
            raise RuntimeError(f"Supabase n'a pas retourné la série créée: {series['title']}")
        series_id = created_series.data[0]["id"]

    volume = {
        "series_id": series_id,
        "volume_number": metadata["volume_number"],
        "isbn": isbn,
        "status": "owned",
        "retail_price": metadata.get("retail_price"),
    }
    inserted = (
        client.table("volumes")
        .upsert(
            volume,
            on_conflict="series_id,volume_number",
            ignore_duplicates=True,
        )
        .execute()
    )
    return "importé" if inserted.data else "tome déjà enregistré"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--file",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "isbns.txt",
        help="Fichier contenant un ISBN par ligne (défaut: isbns.txt à la racine).",
    )
    args = parser.parse_args()
    if not args.file.is_file():
        parser.error(f"Fichier ISBN introuvable: {args.file}")

    isbns: list[str] = []
    for line_number, raw_line in enumerate(
        args.file.read_text(encoding="utf-8").splitlines(), start=1
    ):
        value = raw_line.split("#", 1)[0].strip()
        if not value:
            continue
        try:
            isbn = canonicalize_isbn(value)
        except ValueError as error:
            print(f"Ligne {line_number}: ISBN invalide « {value} » ({error}), ignoré.", file=sys.stderr)
            continue
        if isbn not in isbns:
            isbns.append(isbn)

    if not isbns:
        print("Aucun ISBN valide à importer.")
        return 0

    client = create_client(require_env("SUPABASE_URL"), require_env("SUPABASE_SERVICE_KEY"))
    failures = 0
    with requests.Session() as http:
        http.headers.update({"User-Agent": "MangathequeBulkImport/1.0"})
        for isbn in isbns:
            try:
                result = import_one(client, http, isbn)
                print(f"{isbn}: {result}")
            except Exception as error:
                failures += 1
                print(f"{isbn}: échec: {error}", file=sys.stderr)

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
