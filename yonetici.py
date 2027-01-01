"""Bir üyeyi yönetici yapar. Kullanımı: python yonetici.py KullaniciAdi"""
import sys
import veritabani as vt

if len(sys.argv) != 2:
    print("Kullanımı: python yonetici.py KullaniciAdi")
elif not vt.kullanici_bul(sys.argv[1]):
    print("Bu adda bir üye yok. Önce sitede üye ol.")
else:
    vt.calistir("UPDATE kullanici SET yonetici = 1 WHERE ad_kucuk = ?", (sys.argv[1].lower(),))
    print(sys.argv[1], "artık yönetici. Panel: /yonetim")
