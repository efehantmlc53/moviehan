import os
import time
from datetime import date
import requests
from dotenv import load_dotenv

load_dotenv()
ADRES = "https://api.themoviedb.org/3"
BASLIK = {"Authorization": f"Bearer {os.getenv('TMDB_TOKEN')}"}
YOL = {"film": "movie", "dizi": "tv"}

# Bağlantıyı açık tutar, art arda sorular daha hızlı yanıtlanır.
OTURUM = requests.Session()
OTURUM.mount("https://", requests.adapters.HTTPAdapter(max_retries=1))

def getir(yol, **ayarlar):
    cevap = OTURUM.get(ADRES + yol, headers=BASLIK, params=ayarlar, timeout=10)
    cevap.raise_for_status()
    return cevap.json()

ONBELLEK = {}

def getir_sakla(yol, **ayarlar):
    """Listeleri 1 saat saklar, her ziyarette TMDB'ye yeniden sormayız."""
    anahtar = (yol, tuple(sorted(ayarlar.items())))
    kayit = ONBELLEK.get(anahtar)
    if kayit and time.time() - kayit[0] < 3600:
        return kayit[1]
    try:
        veri = getir(yol, **ayarlar)
    except requests.RequestException:
        if kayit:
            return kayit[1]  # TMDB'ye ulaşılamazsa son bilinen liste gösterilir.
        raise
    if len(ONBELLEK) > 300:
        ONBELLEK.clear()
    ONBELLEK[anahtar] = (time.time(), veri)
    return veri

def duzenle(y, tur):
    tarih = y.get("release_date") or y.get("first_air_date") or ""
    return {
        "id": y["id"],
        "tur": tur,
        "ad": y.get("title") or y.get("name"),
        "yil": tarih[:4],
        "tarih": tarih,
        "afis": y.get("poster_path"),
        "genis": y.get("backdrop_path"),
    }

def film_ara(ad):
    return getir("/search/movie", query=ad, language="tr-TR")["results"]

def ara(ad):
    sonuclar = getir("/search/multi", query=ad, language="tr-TR")["results"]
    turler = {"movie": "film", "tv": "dizi"}
    return [duzenle(s, turler[s["media_type"]]) for s in sonuclar if s["media_type"] in turler]

def liste_getir(yol, tur):
    return [duzenle(y, tur) for y in getir_sakla(yol, language="tr-TR", region="TR")["results"]]

def yakinda_sinemada():
    """Türkiye'de henüz vizyona girmemiş filmler, en yakın tarih önce."""
    bugun = date.today().isoformat()
    filmler = [f for f in liste_getir("/movie/upcoming", "film") if f["tarih"] > bugun]
    for f in filmler:
        f["sinemada"] = True
    return sorted(filmler, key=lambda f: f["tarih"])

# Türkiye'de abonelikle izlenen büyük platformların adları.
BUYUK_PLATFORMLAR = ("netflix", "amazon prime video", "prime video", "disney plus", "disney+",
                     "hbo max", "apple tv", "apple tv+", "apple tv plus", "mubi", "tv+")

def platformda_yeni(tur):
    """Büyük platformlarda şu an izlenebilen en yeni yapımlar."""
    yol = YOL[tur]
    hepsi = getir_sakla(f"/watch/providers/{yol}", watch_region="TR")["results"]
    numaralar = [str(p["provider_id"]) for p in hepsi if p["provider_name"].lower() in BUYUK_PLATFORMLAR]
    if not numaralar:
        return []
    tarih = "primary_release_date" if tur == "film" else "first_air_date"
    veri = getir_sakla(f"/discover/{yol}", language="tr-TR", watch_region="TR",
                       with_watch_providers="|".join(numaralar), with_watch_monetization_types="flatrate",
                       sort_by=f"{tarih}.desc", **{f"{tarih}.lte": date.today().isoformat(), "vote_count.gte": 5})
    return [duzenle(y, tur) for y in veri["results"]]

def kategoriler(tur):
    return getir_sakla(f"/genre/{YOL[tur]}/list", language="tr-TR")["genres"]

def kesfet(tur, kategori, sirala, sayfa):
    tarih = "primary_release_date" if tur == "film" else "first_air_date"
    ayarlar = {"language": "tr-TR", "page": sayfa}
    if kategori:
        ayarlar["with_genres"] = kategori
    if sirala == "yeni":
        ayarlar.update({"sort_by": f"{tarih}.desc", f"{tarih}.lte": date.today().isoformat(),
                        "vote_count.gte": 5})
    elif sirala == "puan":
        ayarlar.update({"sort_by": "vote_average.desc", "vote_count.gte": 500})
    else:
        ayarlar["sort_by"] = "popularity.desc"
    veri = getir_sakla(f"/discover/{YOL[tur]}", **ayarlar)
    return [duzenle(y, tur) for y in veri["results"]], min(veri["total_pages"], 500)

def onerilenler(liste):
    """Listeye son eklenen 3 yapıma benzeyenleri sırayla karıştırır."""
    gruplar = []
    for anahtar in list(liste)[-3:]:
        tur, yapim_id = anahtar.split("-")
        gruplar.append(liste_getir(f"/{YOL[tur]}/{yapim_id}/recommendations", tur))
    sonuc = {}
    for i in range(20):
        for grup in gruplar:
            if i < len(grup):
                y = grup[i]
                anahtar = f"{y['tur']}-{y['id']}"
                if anahtar not in liste:
                    sonuc[anahtar] = y
    return list(sonuc.values())[:20]

def bilgi(tur, yapim_id):
    return duzenle(getir(f"/{YOL[tur]}/{yapim_id}", language="tr-TR"), tur)

def izleme(tur, yapim_id):
    veri = getir(f"/{YOL[tur]}/{yapim_id}/watch/providers")
    return veri["results"].get("TR", {})

def platformlar(tur, yapim_id):
    return [p["provider_name"] for p in izleme(tur, yapim_id).get("flatrate", [])]

def detay(tur, yapim_id):
    yol = f"/{YOL[tur]}/{yapim_id}"
    y = getir(yol, language="tr-TR", append_to_response="videos,credits",
              include_video_language="tr,en")
    turkiye = izleme(tur, yapim_id)
    kiralik = [p["provider_name"] for p in turkiye.get("rent", []) + turkiye.get("buy", [])]
    fragmanlar = [v["key"] for v in y["videos"]["results"]
                  if v["site"] == "YouTube" and v["type"] == "Trailer"]
    if tur == "dizi":
        sure = f"{y.get('number_of_seasons') or 0} sezon"
    else:
        dakika = y.get("runtime") or 0
        sure = f"{dakika // 60} sa {dakika % 60} dk" if dakika else ""
    yapim = duzenle(y, tur)
    yapim.update({
        "konu": y.get("overview") or getir(yol, language="en-US").get("overview"),
        "gorsel": y.get("backdrop_path"),
        "puan": round(y["vote_average"], 1) if y.get("vote_count") else None,
        "sure": sure,
        "turler": y.get("genres", []),
        "oyuncular": [o["name"] for o in y["credits"]["cast"][:8]],
        "fragman": fragmanlar[0] if fragmanlar else None,
        "platformlar": [p["provider_name"] for p in turkiye.get("flatrate", [])],
        "kiralik": list(dict.fromkeys(kiralik)),
    })
    return yapim
