# MovieHan

Film ve dizilerin hangi dijital platformda olduğunu gösteren, takip edilen bir yapım platforma gelince haber veren web sitesi.

Canlı site: https://moviehan.pythonanywhere.com

## Özellikler

- Film ve dizi arama, yazarken öneri
- Film ve dizi kategorileri, sıralama
- Detay sayfası: konu, oyuncular, puan, fragman, izlenebileceği platformlar
- Yakında platformlara gelecek filmler için dönen vitrin
- Üyelik, takip listesi, site içi ve telefon bildirimi
- Yönetim paneli

## Kullanılan teknolojiler

HTML, CSS, JavaScript, Python (Flask), SQLite, TMDB API

## Bilgisayarda çalıştırma

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

`.env` dosyasına kendi TMDB anahtarını yaz, sonra tarayıcıda http://127.0.0.1:5001 adresini aç.

## Sürümler

- **1.0**: Sitenin ilk yayınlanan hâli
- **1.1**: Akıcı ana sayfa, filmin üstünde takip düğmesi, düzeltilen afiş, tıklanabilir platformlar, otomatik yenilenen film ve dizi listeleri

Platform verisi: JustWatch. Film ve dizi bilgisi: TMDB. Bu site TMDB API'sini kullanır, TMDB tarafından onaylanmamıştır.
