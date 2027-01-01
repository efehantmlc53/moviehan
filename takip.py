import json
from datetime import datetime, timedelta, timezone
import requests
from bildirim import gonder
from tmdb import platformlar
from veritabani import ayar_yaz, calistir

def kontrol():
    """Takip edilen her yapımı bir kez sorar, yeni platform varsa takip edenlere haber verir.

    Kaç yeni bildirim oluştuğunu ve kaç yapımın sorulamadığını döndürür.
    """
    yeni_bildirim = hata = 0
    for satir in calistir("SELECT DISTINCT anahtar FROM takip"):
        anahtar = satir["anahtar"]
        tur, yapim_id = anahtar.split("-")
        try:
            simdi = platformlar(tur, yapim_id)
        except requests.RequestException:
            print(anahtar, "- kontrol edilemedi, sonra tekrar denenecek")
            hata += 1
            continue
        for t in calistir("SELECT * FROM takip WHERE anahtar = ?", (anahtar,)):
            yapim = json.loads(t["bilgi"])
            yeni = [p for p in simdi if p not in yapim["platformlar"]]
            if yeni:
                mesaj = f"{yapim['ad']} geldi: {', '.join(yeni)}"
                print(mesaj)
                yeni_bildirim += 1
                calistir("""INSERT INTO bildirim (kullanici_id, anahtar, mesaj, telefon_bekliyor)
                            SELECT id, ?, ?, ntfy_konu != '' FROM kullanici WHERE id = ?""",
                         (anahtar, mesaj, t["kullanici_id"]))
            if simdi != yapim["platformlar"]:
                yapim["platformlar"] = simdi
                calistir("UPDATE takip SET bilgi = ? WHERE id = ?",
                         (json.dumps(yapim, ensure_ascii=False), t["id"]))
    telefona_gonder()
    turkiye = datetime.now(timezone(timedelta(hours=3)))
    ayar_yaz("son_kontrol", turkiye.strftime("%d.%m.%Y %H:%M"))
    return yeni_bildirim, hata

def telefona_gonder():
    bekleyenler = calistir("""SELECT b.id, b.mesaj, k.ntfy_konu FROM bildirim b
                              JOIN kullanici k ON k.id = b.kullanici_id
                              WHERE b.telefon_bekliyor = 1 AND k.ntfy_konu != ''""")
    for b in bekleyenler:
        if gonder(b["ntfy_konu"], b["mesaj"]):
            calistir("UPDATE bildirim SET telefon_bekliyor = 0 WHERE id = ?", (b["id"],))

if __name__ == "__main__":
    kontrol()
    print("Kontrol bitti.")
