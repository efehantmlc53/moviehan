import json
import os
from datetime import date

DOSYA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yakinda.json")
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
         "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]

def oku():
    if not os.path.exists(DOSYA):
        return []
    with open(DOSYA, encoding="utf-8") as f:
        return json.load(f)

def yaz(liste):
    with open(DOSYA, "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=2)

def gelecekler():
    """Tarihi geçmemiş vitrin filmleri, en yakın tarih önce."""
    bugun = date.today().isoformat()
    filmler = [f for f in oku() if f["tarih"] >= bugun]
    for f in filmler:
        gun = date.fromisoformat(f["tarih"])
        f["gun"] = f"{gun.day} {AYLAR[gun.month - 1]}"
    return sorted(filmler, key=lambda f: f["tarih"])

def ekle(film):
    yaz([f for f in oku() if f["id"] != film["id"]] + [film])

def sil(film_id):
    yaz([f for f in oku() if f["id"] != film_id])
