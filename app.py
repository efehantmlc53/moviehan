import hashlib
import hmac
import os
import re
import secrets
import time
from datetime import date, timedelta
from functools import wraps

import requests
import takip
import veritabani as vt
import yakinda
from bildirim import gonder
from platform_linkleri import platform_adresi
from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, session)
from werkzeug.security import check_password_hash, generate_password_hash
from tmdb import (YOL, ara, bilgi, detay, kategoriler, kesfet, liste_getir,
                  getir, onerilenler, platformda_yeni, platformlar,
                  yakinda_sinemada)

def gizli_anahtar():
    """Oturumları imzalayan anahtar. İlk çalıştırmada kendiliğinden oluşur."""
    dosya = os.path.join(vt.KLASOR, "gizli_anahtar.txt")
    if not os.path.exists(dosya):
        with open(dosya, "w") as f:
            f.write(secrets.token_hex(32))
        os.chmod(dosya, 0o600)
    with open(dosya) as f:
        return f.read().strip()

app = Flask(__name__)
app.jinja_env.globals["platform_adresi"] = platform_adresi
app.jinja_env.filters["gun"] = yakinda.gun_yaz
app.secret_key = gizli_anahtar()
app.config.update(SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(days=30),
                  SESSION_COOKIE_SECURE=os.getenv("MOVIEHAN_YAYIN") == "1")

STATIK = os.path.join(vt.KLASOR, "static")

def surum(dosya):
    """Dosya değişince adresi de değişir, tarayıcı eski görünümü göstermez."""
    return f"/static/{dosya}?v={int(os.path.getmtime(os.path.join(STATIK, dosya)))}"

SIRALAMA = {"populer": "Popüler", "yeni": "En yeni", "puan": "En yüksek puan"}

# --- Üyelik ---

DENEMELER = {}
BOS_SIFRE = generate_password_hash(secrets.token_hex(16), method="pbkdf2:sha256")

@app.before_request
def uyeyi_yukle():
    g.uye = vt.kullanici_getir(session["uye"]) if "uye" in session else None
    if g.uye and session.get("iz") != g.uye["sifre"][-12:]:  # Şifre değişince eski oturumlar kapanır.
        g.uye = None
    g.liste = vt.liste_oku(g.uye["id"]) if g.uye else {}

@app.context_processor
def ortak_bilgiler():
    try:
        menu = [("Film", "/filmler", kategoriler("film")), ("Dizi", "/diziler", kategoriler("dizi"))]
    except requests.RequestException:
        menu = []  # TMDB'ye ulaşılamazsa menü boş kalır, giriş gibi sayfalar yine açılır.
    return {"surum": surum, "uye": g.get("uye"), "liste": g.get("liste", {}), "menu": menu,
            "okunmamis": vt.okunmamis_sayisi(g.uye["id"]) if g.get("uye") else 0}

def giris_gerekli(sayfa):
    @wraps(sayfa)
    def kontrollu(*args, **kwargs):
        if not g.uye:
            return redirect("/giris")
        return sayfa(*args, **kwargs)
    return kontrollu

def yonetici_gerekli(sayfa):
    @wraps(sayfa)
    def kontrollu(*args, **kwargs):
        if not g.uye or not g.uye["yonetici"]:
            abort(404)
        return sayfa(*args, **kwargs)
    return kontrollu

def takibe_al(uye_id, tur, yapim_id):
    yapim = bilgi(tur, yapim_id)
    yapim["platformlar"] = platformlar(tur, yapim_id)
    vt.takip_ekle(uye_id, f"{tur}-{yapim_id}", yapim)

def kilitli(anahtar):
    """Son 5 dakikada 5 yanlış deneme olduysa True döner."""
    simdi = time.time()
    if len(DENEMELER) > 1000:
        DENEMELER.clear()
    DENEMELER[anahtar] = [z for z in DENEMELER.get(anahtar, []) if simdi - z < 300]
    return len(DENEMELER[anahtar]) >= 5

def yanlis_deneme(anahtar):
    DENEMELER.setdefault(anahtar, []).append(time.time())

KILIT_MESAJI = "Çok fazla yanlış deneme oldu. 5 dakika sonra tekrar dene."

def kod_ozeti(kod):
    sade = re.sub(r"[^A-Z0-9]", "", kod.upper())
    return hashlib.sha256(sade.encode()).hexdigest()

def kurtarma_kodu_ver(uye_id):
    """Yeni kod üretir. Veritabanında yalnızca özeti durur, kod bir kez gösterilir."""
    harfler = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    kod = "-".join("".join(secrets.choice(harfler) for _ in range(4)) for _ in range(4))
    vt.kurtarma_kaydet(uye_id, kod_ozeti(kod))
    session["yeni_kod"] = kod
    return redirect("/kurtarma-kodu")

def oturum_ac(uye):
    bekleyen = session.get("bekleyen")
    session.clear()
    session.permanent = True
    session["uye"] = uye["id"]
    session["iz"] = uye["sifre"][-12:]
    if bekleyen:
        tur, yapim_id = bekleyen.split("-")
        takibe_al(uye["id"], tur, int(yapim_id))
        return redirect(f"/yapim/{bekleyen}")
    return redirect("/")

@app.route("/kayit", methods=["GET", "POST"])
def kayit():
    if g.uye:
        return redirect("/")
    hata = None
    ad = request.form.get("ad", "").strip()
    if request.method == "POST":
        sifre = request.form.get("sifre", "")
        if not re.fullmatch(r"[\w.-]{3,20}", ad):
            hata = "Kullanıcı adı 3-20 karakter olmalı, boşluk içermemeli."
        elif not 8 <= len(sifre) <= 128:
            hata = "Şifre en az 8 karakter olmalı."
        else:
            uye = vt.kullanici_ekle(ad, generate_password_hash(sifre, method="pbkdf2:sha256"))
            if uye:
                sonraki = oturum_ac(uye).location
                session["sonra"] = sonraki
                return kurtarma_kodu_ver(uye["id"])
            hata = "Bu kullanıcı adı alınmış, başka bir tane dene."
    return render_template("giris.html", kayit=True, hata=hata, ad=ad)

@app.route("/giris", methods=["GET", "POST"])
def giris():
    if g.uye:
        return redirect("/")
    hata = None
    ad = request.form.get("ad", "").strip()
    if request.method == "POST":
        anahtar = f"giris:{ad.lower()}"
        uye = vt.kullanici_bul(ad)
        if kilitli(anahtar):
            hata = KILIT_MESAJI
        elif check_password_hash(uye["sifre"] if uye else BOS_SIFRE, request.form.get("sifre", "")) and uye:
            DENEMELER.pop(anahtar, None)
            return oturum_ac(uye)
        else:
            yanlis_deneme(anahtar)
            hata = "Kullanıcı adı ya da şifre yanlış."
    return render_template("giris.html", kayit=False, hata=hata, ad=ad)

@app.route("/sifremi-unuttum", methods=["GET", "POST"])
def sifremi_unuttum():
    if g.uye:
        return redirect("/hesap")
    hata = None
    ad = request.form.get("ad", "").strip()
    if request.method == "POST":
        anahtar = f"kurtarma:{ad.lower()}"
        yeni = request.form.get("sifre", "")
        uye = vt.kullanici_bul(ad)
        beklenen = uye["kurtarma"] if uye and uye["kurtarma"] else "yok"
        if kilitli(anahtar):
            hata = KILIT_MESAJI
        elif not 8 <= len(yeni) <= 128:
            hata = "Yeni şifre en az 8 karakter olmalı."
        elif not hmac.compare_digest(beklenen, kod_ozeti(request.form.get("kod", ""))):
            yanlis_deneme(anahtar)
            hata = "Kullanıcı adı ya da kurtarma kodu yanlış."
        else:
            vt.sifre_kaydet(uye["id"], generate_password_hash(yeni, method="pbkdf2:sha256"))
            DENEMELER.pop(anahtar, None)
            oturum_ac(vt.kullanici_getir(uye["id"]))
            return kurtarma_kodu_ver(uye["id"])
    return render_template("unuttum.html", hata=hata, ad=ad)

@app.route("/kurtarma-kodu")
@giris_gerekli
def kurtarma_kodu():
    kod = session.pop("yeni_kod", None)
    if not kod:
        return redirect("/hesap")
    return render_template("kurtarma.html", kod=kod, sonra=session.pop("sonra", "/"))

@app.post("/hesap/kurtarma")
@giris_gerekli
def kurtarma_yenile():
    if not check_password_hash(g.uye["sifre"], request.form.get("sifre", "")):
        flash("Şifre yanlış, kod oluşturulmadı.")
        return redirect("/hesap")
    session["sonra"] = "/hesap"
    return kurtarma_kodu_ver(g.uye["id"])

@app.after_request
def onbellege_alma(cevap):
    if g.get("uye") and request.endpoint != "static":
        cevap.headers["Cache-Control"] = "no-store"
    return cevap

@app.post("/cikis")
def cikis():
    session.clear()
    return redirect("/")

@app.route("/bildirimler")
@giris_gerekli
def bildirim_sayfasi():
    kayitlar = vt.bildirimler(g.uye["id"])
    vt.okundu_yap(g.uye["id"])
    return render_template("bildirimler.html", kayitlar=kayitlar)

@app.route("/hesap")
@giris_gerekli
def hesap():
    return render_template("hesap.html")

@app.post("/hesap/telefon")
@giris_gerekli
def telefon_ayari():
    konu = request.form.get("konu", "").strip()
    if konu and not re.fullmatch(r"[A-Za-z0-9_-]{12,64}", konu):
        flash("Konu adı en az 12 karakter olmalı. Harf, rakam, tire ve alt çizgi kullanabilirsin.")
        return redirect("/hesap")
    vt.konu_kaydet(g.uye["id"], konu)
    if not konu:
        flash("Telefon bildirimi kapatıldı.")
    elif gonder(konu, "Telefon bildirimlerin açıldı!"):
        flash("Kaydedildi. Telefonuna deneme bildirimi gönderdik.")
    else:
        flash("Kaydedildi, ama deneme bildirimi gönderilemedi.")
    return redirect("/hesap")

@app.post("/hesap/sifre")
@giris_gerekli
def sifre_degistir():
    yeni = request.form.get("yeni", "")
    if not check_password_hash(g.uye["sifre"], request.form.get("eski", "")):
        flash("Şu anki şifren yanlış, değişiklik yapılmadı.")
    elif not 8 <= len(yeni) <= 128:
        flash("Yeni şifre en az 8 karakter olmalı.")
    else:
        sifre = generate_password_hash(yeni, method="pbkdf2:sha256")
        vt.sifre_kaydet(g.uye["id"], sifre)
        session["iz"] = sifre[-12:]
        flash("Şifren değişti.")
    return redirect("/hesap")

@app.post("/hesap/sil")
@giris_gerekli
def hesap_sil():
    if not check_password_hash(g.uye["sifre"], request.form.get("sifre", "")):
        flash("Şifre yanlış, hesap silinmedi.")
        return redirect("/hesap")
    vt.kullanici_sil(g.uye["id"])
    session.clear()
    return redirect("/")

# --- Yönetim paneli ---

def kontrol_anahtari():
    anahtar = vt.ayar_oku("kontrol_anahtari")
    if not anahtar:
        anahtar = secrets.token_urlsafe(24)
        vt.ayar_yaz("kontrol_anahtari", anahtar)
    return anahtar

def yakinda_yenile():
    """Gelecek yapımları yeniler. Kaç yapım bulunduğunu, hata olduysa None döndürür."""
    try:
        return yakinda.yenile()
    except (requests.RequestException, OSError, KeyError, ValueError) as hata:
        app.logger.error("Yakında listesi yenilenemedi: %s", type(hata).__name__)
        return None

@app.after_request
def kendini_guncelle(cevap):
    """Liste eskidiyse sayfa ziyaretçiye gönderildikten sonra yenilenir, kimse beklemez."""
    if request.endpoint == "anasayfa" and yakinda.zamani_geldi():
        cevap.call_on_close(yakinda_yenile)
    return cevap

@app.route("/kontrol/<anahtar>")
def otomatik_kontrol(anahtar):
    """Zamanlayıcı bu gizli adresi açar. 10 dakikada birden sık çalışmaz."""
    if not hmac.compare_digest(anahtar.encode(), kontrol_anahtari().encode()):
        abort(404)
    if time.time() - float(vt.ayar_oku("otomatik_zaman") or 0) < 600:
        return "Az önce kontrol edildi."
    vt.ayar_yaz("otomatik_zaman", str(time.time()))
    yakinda_yenile()
    yeni, hata = takip.kontrol()
    return f"Tamam. {yeni} yeni bildirim, {hata} hata."

@app.route("/yonetim")
@yonetici_gerekli
def yonetim():
    aranan = request.args.get("film", "").strip()
    sonuclar = [y for y in ara(aranan) if y["tur"] == "film"][:8] if aranan else []
    return render_template(
        "yonetim.html",
        film=aranan,
        sonuclar=sonuclar,
        vitrin=yakinda.oku(),
        bugun=date.today().isoformat(),
        uyeler=vt.uyeler(),
        populer=vt.en_cok_takip(),
        son_kontrol=vt.ayar_oku("son_kontrol"),
        otomatik_sayi=len(yakinda.oku(yakinda.OTOMATIK)),
        otomatik_son=vt.ayar_oku("yakinda_son"),
        kontrol_adresi=request.url_root + "kontrol/" + kontrol_anahtari(),
    )

@app.post("/yonetim/vitrin")
@yonetici_gerekli
def vitrin_ekle():
    film_id = request.form.get("film_id", type=int)
    platform = request.form.get("platform", "").strip()
    kaynak = request.form.get("kaynak", "").strip()
    try:
        tarih = date.fromisoformat(request.form.get("tarih", ""))
    except ValueError:
        tarih = None
    if not film_id or not platform or not tarih:
        flash("Film, platform ve tarih seçmelisin.")
    elif tarih < date.today():
        flash("Geçmiş bir tarih eklenemez.")
    elif not kaynak.startswith("https://"):
        flash("Resmî duyuru linki https:// ile başlamalı.")
    else:
        film = getir(f"/movie/{film_id}", language="tr-TR")
        yakinda.ekle({"id": film_id, "ad": film["title"], "gorsel": film.get("backdrop_path"),
                      "platform": platform, "tarih": tarih.isoformat(), "kaynak": kaynak})
        flash(f"Vitrine eklendi: {film['title']}")
    return redirect("/yonetim")

@app.post("/yonetim/vitrin/<int:film_id>/sil")
@yonetici_gerekli
def vitrin_sil(film_id):
    yakinda.sil(film_id)
    flash("Vitrinden kaldırıldı.")
    return redirect("/yonetim")

@app.post("/yonetim/yakinda")
@yonetici_gerekli
def simdi_yenile():
    sayi = yakinda_yenile()
    flash("TMDB'ye ulaşılamadı, eski liste duruyor." if sayi is None else f"Liste yenilendi. {sayi} yapım bulundu.")
    return redirect("/yonetim")

@app.post("/yonetim/kontrol")
@yonetici_gerekli
def simdi_kontrol():
    yeni, hata = takip.kontrol()
    flash(f"Kontrol bitti. {yeni} yeni bildirim oluştu." + (f" {hata} yapım sorulamadı." if hata else ""))
    return redirect("/yonetim")

@app.post("/yonetim/uye/<int:uye_id>/<islem>")
@yonetici_gerekli
def uye_islemi(uye_id, islem):
    uye = vt.kullanici_getir(uye_id)
    if not uye or uye["yonetici"] or islem not in ("sifre", "sil"):
        abort(404)
    if islem == "sil":
        vt.kullanici_sil(uye_id)
        flash(f"{uye['ad']} silindi.")
    else:
        gecici = secrets.token_urlsafe(9)
        vt.sifre_kaydet(uye_id, generate_password_hash(gecici, method="pbkdf2:sha256"))
        flash(f"{uye['ad']} için geçici şifre: {gecici} (bir kez gösterilir)")
    return redirect("/yonetim")

# --- Sayfalar ---

@app.route("/")
def anasayfa():
    aranan = request.args.get("q", "").strip()
    if aranan:
        return render_template("arama.html", aranan=aranan, sonuclar=ara(aranan))
    gelecekler = yakinda.gelecekler()
    bolumler = [
        ("Yakında platformlarda", None, gelecekler),
        ("Platformlardaki yeni filmler", "/filmler?sirala=yeni", platformda_yeni("film")),
        ("Platformlardaki yeni diziler", "/diziler?sirala=yeni", platformda_yeni("dizi")),
        ("Bu hafta öne çıkan filmler", "/filmler", liste_getir("/trending/movie/week", "film")),
        ("Bu hafta öne çıkan diziler", "/diziler", liste_getir("/trending/tv/week", "dizi")),
        ("Vizyondakiler", None, liste_getir("/movie/now_playing", "film")),
        ("Listene göre önerilenler", None, onerilenler(g.liste)),
        ("Yakında sinemalarda", None, yakinda_sinemada()),
    ]
    return render_template(
        "index.html",
        bolumler=bolumler,
        yakinda=gelecekler[:8],
    )

def katalog(tur, baslik, adres):
    secenekler = kategoriler(tur)
    kategori = request.args.get("kategori", type=int)
    secili = next((k for k in secenekler if k["id"] == kategori), None)
    sirala = request.args.get("sirala", "populer")
    if sirala not in SIRALAMA:
        sirala = "populer"
    sayfa = min(max(request.args.get("sayfa", 1, type=int), 1), 500)
    yapimlar, son_sayfa = kesfet(tur, secili["id"] if secili else None, sirala, sayfa)
    return render_template(
        "katalog.html",
        baslik=baslik,
        adres=adres,
        kategoriler=secenekler,
        secili=secili,
        siralama=SIRALAMA,
        sirala=sirala,
        sayfa=sayfa,
        son_sayfa=son_sayfa,
        yapimlar=yapimlar,
    )

@app.route("/filmler")
def filmler():
    return katalog("film", "Filmler", "/filmler")

@app.route("/diziler")
def diziler():
    return katalog("dizi", "Diziler", "/diziler")

@app.route("/listem")
@giris_gerekli
def listem():
    return render_template("listem.html")

@app.route("/oneri")
def oneri():
    aranan = request.args.get("q", "").strip()
    return jsonify(ara(aranan)[:6] if len(aranan) >= 2 else [])

@app.route("/yapim/<tur>-<int:yapim_id>")
def yapim_sayfasi(tur, yapim_id):
    if tur not in YOL:
        abort(404)
    return render_template("detay.html", y=detay(tur, yapim_id))

def takip_cevabi(takipte):
    """Düğmeye sayfa yenilenmeden basıldıysa kısa cevap, yoksa eski sayfa döner."""
    if request.headers.get("X-Istek") == "hizli":
        return jsonify(takipte=takipte, sayi=len(vt.liste_oku(g.uye["id"])))
    return redirect(request.referrer or "/")

@app.post("/takip/<tur>/<int:yapim_id>")
def takip_et(tur, yapim_id):
    if tur not in YOL:
        abort(404)
    if not g.uye:
        session["bekleyen"] = f"{tur}-{yapim_id}"
        if request.headers.get("X-Istek") == "hizli":
            return jsonify(giris="/giris"), 401
        return redirect("/giris")
    takibe_al(g.uye["id"], tur, yapim_id)
    return takip_cevabi(True)

@app.post("/birak/<anahtar>")
@giris_gerekli
def birak(anahtar):
    vt.takip_sil(g.uye["id"], anahtar)
    return takip_cevabi(False)

# --- Hatalar ---

@app.errorhandler(404)
def bulunamadi(hata):
    return render_template("hata.html", baslik="Sayfa bulunamadı",
                           mesaj="Aradığın sayfa yok ya da kaldırılmış."), 404

@app.errorhandler(requests.RequestException)
def tmdb_hatasi(hata):
    cevap = getattr(hata, "response", None)
    if cevap is not None and cevap.status_code == 404:
        return bulunamadi(hata)
    app.logger.error("TMDB hatası: %s", type(hata).__name__)
    return render_template("hata.html", baslik="Film bilgilerine ulaşamadık",
                           mesaj="Birkaç dakika sonra tekrar dene."), 503

if __name__ == "__main__":
    app.run(debug=True, port=5001)
