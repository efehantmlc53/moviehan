"""Yakında platformlara gelecek yapımlar.

yakinda.json: yönetim panelinden elle eklenenler.
yakinda_otomatik.json: sitenin TMDB'den kendi bulup yenilediği liste.
"""
import json
import os
import time
from datetime import date, timedelta

import veritabani as vt
from tmdb import getir

DOSYA = os.path.join(vt.KLASOR, "yakinda.json")
OTOMATIK = os.path.join(vt.KLASOR, "yakinda_otomatik.json")
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
         "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
YENILEME_SURESI = 6 * 3600  # Otomatik liste 6 saatte bir yenilenir.
TEKRAR_SURESI = 30 * 60     # Hata olursa yarım saat sonra yeniden denenir.
KAC_GUN = 120               # Kaç gün sonrasına kadar bakılacağı.

# TMDB'deki kanal numaraları. Diziler bunlarla bulunur.
KANALLAR = {"Netflix": 213, "Prime Video": 1024, "Disney+": 2739, "HBO Max": 3186, "Apple TV+": 2552}
# Film duyurusunun notunda aranan adlar. Bunlar filmlerini dünyada aynı gün yayınlar,
# bu yüzden Türkiye tarihi girilmemişse ABD tarihine de bakılır.
FILM_NOTLARI = {"netflix": "Netflix", "prime": "Prime Video", "disney": "Disney+", "apple tv": "Apple TV+"}

def oku(dosya=DOSYA):
    if not os.path.exists(dosya):
        return []
    with open(dosya, encoding="utf-8") as f:
        return json.load(f)

def yaz(liste, dosya=DOSYA):
    gecici = dosya + ".yeni"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=2)
    os.replace(gecici, dosya)  # Yazma yarıda kalırsa eski liste bozulmaz.

def gun_yaz(tarih):
    gun = date.fromisoformat(tarih)
    return f"{gun.day} {AYLAR[gun.month - 1]}"

def gelecekler():
    """Tarihi geçmemiş yapımlar, en yakın tarih önce. Elle eklenen otomatiğin yerine geçer."""
    bugun = date.today().isoformat()
    hepsi = {}
    for f in oku(OTOMATIK) + oku():
        f.setdefault("tur", "film")
        hepsi[(f["tur"], f["id"])] = f
    yapimlar = [f for f in hepsi.values() if f["tarih"] >= bugun]
    for f in yapimlar:
        f["gun"] = gun_yaz(f["tarih"])
        f["genis"] = f["gorsel"]
    return sorted(yapimlar, key=lambda f: f["tarih"])

def ekle(film):
    yaz([f for f in oku() if f["id"] != film["id"]] + [film])

def sil(film_id):
    yaz([f for f in oku() if f["id"] != film_id])

# --- Otomatik yenileme ---

def dizileri_bul(bas, son):
    sonuc = []
    for platform, kanal in KANALLAR.items():
        veri = getir("/discover/tv", language="tr-TR", with_networks=kanal, sort_by="popularity.desc",
                     **{"first_air_date.gte": bas, "first_air_date.lte": son})
        for y in veri["results"][:6]:
            sonuc.append({"id": y["id"], "tur": "dizi", "ad": y["name"], "afis": y.get("poster_path"),
                          "gorsel": y.get("backdrop_path"), "platform": platform,
                          "tarih": y.get("first_air_date", "")})
    return sonuc

def platform_ve_tarih(film_id, bugun):
    """Filmin dijital çıkış kayıtlarında platform adı yazıyorsa (platform, tarih) döndürür."""
    ulkeler = {u["iso_3166_1"]: u["release_dates"]
               for u in getir(f"/movie/{film_id}/release_dates")["results"]}
    for ulke in ("TR", "US"):
        for kayit in ulkeler.get(ulke, []):
            notu = (kayit.get("note") or "").lower()
            tarih = kayit["release_date"][:10]
            if kayit["type"] != 4 or tarih < bugun:  # 4: dijital çıkış
                continue
            for aranan, platform in FILM_NOTLARI.items():
                if aranan in notu:
                    return platform, tarih
    return None

def filmleri_bul(bas, son):
    adaylar = {}
    for ulke in ("TR", "US"):
        veri = getir("/discover/movie", language="tr-TR", region=ulke, with_release_type=4,
                     sort_by="popularity.desc", **{"release_date.gte": bas, "release_date.lte": son})
        adaylar.update({y["id"]: y for y in veri["results"]})
    sonuc = []
    for y in adaylar.values():
        bulunan = platform_ve_tarih(y["id"], bas)
        if bulunan:
            sonuc.append({"id": y["id"], "tur": "film", "ad": y["title"], "afis": y.get("poster_path"),
                          "gorsel": y.get("backdrop_path"), "platform": bulunan[0], "tarih": bulunan[1]})
    return sonuc

def yenile():
    """Listeyi TMDB'den yeniden kurar. Hata çıkarsa eski liste olduğu gibi kalır."""
    vt.ayar_yaz("yakinda_sonraki", str(time.time() + TEKRAR_SURESI))
    bas = date.today().isoformat()
    son = (date.today() + timedelta(days=KAC_GUN)).isoformat()
    liste = [y for y in filmleri_bul(bas, son) + dizileri_bul(bas, son)
             if y["gorsel"] and bas <= y["tarih"] <= son]
    yaz(liste, OTOMATIK)
    vt.ayar_yaz("yakinda_sonraki", str(time.time() + YENILEME_SURESI))
    vt.ayar_yaz("yakinda_son", vt.turkiye_saati())
    return len(liste)

def zamani_geldi():
    return time.time() >= float(vt.ayar_oku("yakinda_sonraki") or 0)
