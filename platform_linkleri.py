"""Platform etiketlerinin açacağı adresler."""
from urllib.parse import quote

# Aramayı adresten açabilen platformlarda yapımın adı aranır, diğerlerinde ana sayfa açılır.
# Sıra önemli: "HBO Max Amazon Channel" gibi adlar Prime Video içindedir.
ADRESLER = [
    ("amazon", "https://www.primevideo.com/search?phrase={ad}"),
    ("prime video", "https://www.primevideo.com/search?phrase={ad}"),
    ("netflix", "https://www.netflix.com/search?q={ad}"),
    ("apple tv", "https://tv.apple.com/tr/search?term={ad}"),
    ("google play", "https://play.google.com/store/search?c=movies&q={ad}"),
    ("youtube", "https://www.youtube.com/results?search_query={ad}"),
    ("disney", "https://www.disneyplus.com"),
    ("hbo", "https://www.hbomax.com"),
    ("mubi", "https://mubi.com"),
    ("tv+", "https://tvplus.com.tr"),
]

def platform_adresi(platform, yapim):
    for aranan, adres in ADRESLER:
        if aranan in platform.lower():
            return adres.format(ad=quote(yapim["ad"] or "", safe=""))
    # Tanımadığımız platformda TMDB'nin "nerede izlenir" sayfası açılır.
    yol = "tv" if yapim["tur"] == "dizi" else "movie"
    return f"https://www.themoviedb.org/{yol}/{yapim['id']}/watch?locale=TR"
