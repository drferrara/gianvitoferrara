#!/usr/bin/env python3
"""Aggiorna punteggio e numero di recensioni Google dello studio.

Legge i dati da Google Places API (New) - Text Search e aggiorna:
  - rating.json (letto dal sito via fetch first-party)
  - il valore statico dentro index.html (fallback + JSON-LD)

Richiede la variabile d'ambiente GOOGLE_PLACES_API_KEY.
Nessuna dipendenza esterna: solo libreria standard.
"""

import json
import os
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_URL = "https://places.googleapis.com/v1/places:searchText"
QUERY = "STUDIO DENTISTICO FERRARA Dr. Gianvito Ferrara Viale San Vito 6 Circello"
FIELDS = "places.id,places.displayName,places.formattedAddress,places.nationalPhoneNumber,places.rating,places.userRatingCount"


def fetch_place(api_key: str) -> dict:
    body = json.dumps({"textQuery": QUERY, "languageCode": "it", "regionCode": "IT"}).encode()
    req = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": FIELDS,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)

    places = data.get("places") or []
    # Tiene solo corrispondenze plausibili: nome con "FERRARA" e indirizzo a Circello
    candidates = [
        p for p in places
        if "ferrara" in (p.get("displayName", {}).get("text", "") or "").lower()
        and "circello" in (p.get("formattedAddress", "") or "").lower()
    ]
    if not candidates:
        raise SystemExit("Nessuna corrispondenza trovata per lo studio.")
    place = candidates[0]
    if not place.get("userRatingCount") or not place.get("rating"):
        raise SystemExit("La risposta non contiene rating/userRatingCount.")
    return place


def main() -> int:
    api_key = os.environ.get("GOOGLE_PLACES_API_KEY", "").strip()
    if not api_key:
        print("ERRORE: secret GOOGLE_PLACES_API_KEY mancante.", file=sys.stderr)
        return 1

    place = fetch_place(api_key)
    rating = float(place["rating"])
    count = int(place["userRatingCount"])
    print(
        f"Trovato: {place.get('displayName', {}).get('text', '')} | "
        f"{place.get('formattedAddress', '')} | {place.get('nationalPhoneNumber', '')}"
    )
    print(f"Google riporta: {rating}/5, {count} recensioni")
    today = date.today().isoformat()

    rating_path = ROOT / "rating.json"
    rating_path.write_text(
        json.dumps(
            {
                "source": "Google Maps",
                "place": place.get("displayName", {}).get("text", ""),
                "ratingValue": round(rating, 1),
                "reviewCount": count,
                "updatedAt": today,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # Aggiorna i valori statici in index.html (fallback senza JS + JSON-LD)
    index_path = ROOT / "index.html"
    html = index_path.read_text(encoding="utf-8")
    rating_it = f"{rating:.1f}".replace(".", ",")
    html_new = re.sub(
        r'(<span class="rating-value" id="rating-value">)[^<]*(</span>)',
        lambda m: m.group(1) + rating_it + m.group(2),
        html,
    )
    html_new = re.sub(
        r'(<span class="rating-count" id="rating-count">)su \d+ recensioni Google(</span>)',
        lambda m: m.group(1) + f"su {count} recensioni Google" + m.group(2),
        html_new,
    )
    html_new = re.sub(
        r'("ratingValue": ")[^"]*(")',
        lambda m: m.group(1) + f"{rating:g}" + m.group(2),
        html_new,
    )
    html_new = re.sub(
        r'("reviewCount": ")[^"]*(")',
        lambda m: m.group(1) + str(count) + m.group(2),
        html_new,
    )
    if html_new != html:
        index_path.write_text(html_new, encoding="utf-8")

    print(f"Recensioni aggiornate: {rating_it}/5 su {count} recensioni ({today})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
