import os
import requests
from dotenv import load_dotenv

load_dotenv()
ADRES = "https://api.themoviedb.org/3"
BASLIK = {"Authorization": f"Bearer {os.getenv('TMDB_TOKEN')}"}

def getir(yol, **ayarlar):
    cevap = requests.get(ADRES + yol, headers=BASLIK, params=ayarlar, timeout=10)
    cevap.raise_for_status()
    return cevap.json()

ad = input("Film adı: ")
filmler = getir("/search/movie", query=ad, language="tr-TR")["results"]

if not filmler:
    print("Film bulunamadı.")

for film in filmler[:5]:
    veri = getir(f"/movie/{film['id']}/watch/providers")
    turkiye = veri["results"].get("TR", {})
    platformlar = [p["provider_name"] for p in turkiye.get("flatrate", [])]
    yil = film.get("release_date", "")[:4]
    print(f"{film['title']} ({yil}):", ", ".join(platformlar) or "abonelikle görünmüyor")

print("Kaynak: TMDB ve JustWatch")