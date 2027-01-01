import requests

def gonder(konu, mesaj):
    """Telefona ntfy bildirimi yollar. Başarılıysa True döner."""
    veri = {"topic": konu, "title": "MovieHan", "message": mesaj}
    try:
        return requests.post("https://ntfy.sh", json=veri, timeout=10).ok
    except requests.RequestException:
        return False
