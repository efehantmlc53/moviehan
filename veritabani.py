import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone

KLASOR = os.path.dirname(os.path.abspath(__file__))
DOSYA = os.path.join(KLASOR, "moviehan.db")

TABLOLAR = """
CREATE TABLE IF NOT EXISTS kullanici (
    id INTEGER PRIMARY KEY,
    ad TEXT NOT NULL,
    ad_kucuk TEXT NOT NULL UNIQUE,
    sifre TEXT NOT NULL,
    ntfy_konu TEXT NOT NULL DEFAULT '',
    yonetici INTEGER NOT NULL DEFAULT 0,
    kurtarma TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS ayar (ad TEXT PRIMARY KEY, deger TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS takip (
    id INTEGER PRIMARY KEY,
    kullanici_id INTEGER NOT NULL REFERENCES kullanici(id) ON DELETE CASCADE,
    anahtar TEXT NOT NULL,
    bilgi TEXT NOT NULL,
    UNIQUE (kullanici_id, anahtar)
);
CREATE TABLE IF NOT EXISTS bildirim (
    id INTEGER PRIMARY KEY,
    kullanici_id INTEGER NOT NULL REFERENCES kullanici(id) ON DELETE CASCADE,
    anahtar TEXT NOT NULL,
    mesaj TEXT NOT NULL,
    tarih TEXT NOT NULL DEFAULT (date('now', '+3 hours')),
    okundu INTEGER NOT NULL DEFAULT 0,
    telefon_bekliyor INTEGER NOT NULL DEFAULT 0
);
"""

def calistir(sorgu, degerler=()):
    """Sorguyu çalıştırır, değişikliği kaydeder ve satırları döndürür."""
    db = sqlite3.connect(DOSYA, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            return db.execute(sorgu, degerler).fetchall()
    finally:
        db.close()

def kur():
    db = sqlite3.connect(DOSYA, timeout=10)
    db.executescript(TABLOLAR)
    sutunlar = [s[1] for s in db.execute("PRAGMA table_info(kullanici)")]
    for ad, tur in [("yonetici", "INTEGER NOT NULL DEFAULT 0"), ("kurtarma", "TEXT NOT NULL DEFAULT ''")]:
        if ad not in sutunlar:  # Eski veritabanına yeni sütunları ekler.
            db.execute(f"ALTER TABLE kullanici ADD COLUMN {ad} {tur}")
    db.commit()
    db.close()

def turkiye_saati():
    return datetime.now(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M")

def tek(sorgu, degerler=()):
    satirlar = calistir(sorgu, degerler)
    return satirlar[0] if satirlar else None

# --- Üyeler ---

def kullanici_ekle(ad, sifre):
    """Üyeyi ekler. Ad alınmışsa None döner."""
    try:
        calistir("INSERT INTO kullanici (ad, ad_kucuk, sifre) VALUES (?, ?, ?)", (ad, ad.lower(), sifre))
    except sqlite3.IntegrityError:
        return None
    uye = kullanici_bul(ad)
    if tek("SELECT COUNT(*) AS n FROM kullanici")["n"] == 1:
        eski_listeyi_aktar(uye["id"])
    return uye

def kullanici_bul(ad):
    return tek("SELECT * FROM kullanici WHERE ad_kucuk = ?", (ad.lower(),))

def kullanici_getir(uye_id):
    return tek("SELECT * FROM kullanici WHERE id = ?", (uye_id,))

def kullanici_sil(uye_id):
    calistir("DELETE FROM kullanici WHERE id = ?", (uye_id,))

def konu_kaydet(uye_id, konu):
    calistir("UPDATE kullanici SET ntfy_konu = ? WHERE id = ?", (konu, uye_id))

def sifre_kaydet(uye_id, sifre):
    calistir("UPDATE kullanici SET sifre = ? WHERE id = ?", (sifre, uye_id))

def kurtarma_kaydet(uye_id, kod_ozeti):
    calistir("UPDATE kullanici SET kurtarma = ? WHERE id = ?", (kod_ozeti, uye_id))

def eski_listeyi_aktar(uye_id):
    """İlk üye, üyelikten önceki liste.json ve ntfy konusunu devralır."""
    konu_kaydet(uye_id, os.getenv("NTFY_KONU", ""))
    eski = os.path.join(KLASOR, "liste.json")
    if os.path.exists(eski):
        with open(eski, encoding="utf-8") as f:
            for anahtar, yapim in json.load(f).items():
                if "-" not in anahtar:
                    anahtar = f"film-{anahtar}"
                yapim.setdefault("tur", anahtar.split("-")[0])
                takip_ekle(uye_id, anahtar, yapim)

# --- Takip listesi ---

def liste_oku(uye_id):
    satirlar = calistir("SELECT anahtar, bilgi FROM takip WHERE kullanici_id = ? ORDER BY id", (uye_id,))
    return {s["anahtar"]: json.loads(s["bilgi"]) for s in satirlar}

def takip_ekle(uye_id, anahtar, yapim):
    calistir("INSERT OR IGNORE INTO takip (kullanici_id, anahtar, bilgi) VALUES (?, ?, ?)",
             (uye_id, anahtar, json.dumps(yapim, ensure_ascii=False)))

def takip_sil(uye_id, anahtar):
    calistir("DELETE FROM takip WHERE kullanici_id = ? AND anahtar = ?", (uye_id, anahtar))

# --- Bildirimler ---

def bildirimler(uye_id):
    return calistir("SELECT * FROM bildirim WHERE kullanici_id = ? ORDER BY id DESC LIMIT 50", (uye_id,))

def okunmamis_sayisi(uye_id):
    return tek("SELECT COUNT(*) AS n FROM bildirim WHERE kullanici_id = ? AND okundu = 0", (uye_id,))["n"]

def okundu_yap(uye_id):
    calistir("UPDATE bildirim SET okundu = 1 WHERE kullanici_id = ?", (uye_id,))

# --- Yönetim ---

def uyeler():
    return calistir("""SELECT k.id, k.ad, k.yonetici, COUNT(t.id) AS takip
                       FROM kullanici k LEFT JOIN takip t ON t.kullanici_id = k.id
                       GROUP BY k.id ORDER BY k.id""")

def en_cok_takip():
    satirlar = calistir("""SELECT anahtar, MAX(bilgi) AS bilgi, COUNT(*) AS sayi FROM takip
                           GROUP BY anahtar ORDER BY sayi DESC, anahtar LIMIT 10""")
    return [(s["anahtar"], json.loads(s["bilgi"])["ad"], s["sayi"]) for s in satirlar]

def ayar_yaz(ad, deger):
    calistir("INSERT OR REPLACE INTO ayar (ad, deger) VALUES (?, ?)", (ad, deger))

def ayar_oku(ad):
    satir = tek("SELECT deger FROM ayar WHERE ad = ?", (ad,))
    return satir["deger"] if satir else None

kur()
