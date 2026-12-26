"""Onaylanan videoları Instagram'da Reels olarak yayınlar.
Onay: onay/001.txt dosyası varsa videos/001.mp4 yayınlanır, sonuç yayinlandi/001.json olur.
Anahtar yalnızca IG_TOKEN ortam değişkeninden (GitHub Secret) okunur, hiçbir yere yazılmaz."""
import json, os, re, sys, time, pathlib, urllib.error, urllib.parse, urllib.request

API = os.environ.get("IG_API", "https://graph.facebook.com/v27.0")
HESAP = os.environ.get("IG_HESAP", "whatiflooping")
BEKLE = float(os.environ.get("IG_BEKLE", "60"))


def istek(yontem, yol, **alan):
    veri = urllib.parse.urlencode(alan)
    url = f"{API}/{yol}" + (f"?{veri}" if yontem == "GET" and veri else "")
    r = urllib.request.Request(url, method=yontem, data=veri.encode() if yontem == "POST" else None)
    r.add_header("Authorization", "Bearer " + os.environ["IG_TOKEN"].strip())
    try:
        with urllib.request.urlopen(r, timeout=60) as c:
            return json.load(c)
    except urllib.error.HTTPError as e:
        sys.exit(f"Instagram isteği reddetti ({e.code}): {e.read().decode(errors='replace')[:600]}")


def adres(no, uzanti="mp4"):
    if os.environ.get("VIDEO_TABAN"):
        return f"{os.environ['VIDEO_TABAN']}/{no}.{uzanti}"
    sahip, depo = os.environ["GITHUB_REPOSITORY"].split("/")
    u = f"https://raw.githubusercontent.com/{sahip}/{depo}/{os.environ['GITHUB_SHA']}/videos/{no}.{uzanti}"
    for deneme in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=30):
                return u
        except OSError as e:  # zaman aşımı ve bağlantı hataları
            print("Adres yanıt vermedi, yeniden deneniyor:", e)
            time.sleep(5 * (deneme + 1))
    sys.exit("Video herkese açık bir adresten okunamadı. Depo herkese açık mı?")


def yayinla(no, ben):
    metin = pathlib.Path(f"videos/{no}.txt").read_text(encoding="utf-8").strip()
    ek = {"cover_url": adres(no, "jpg")} if pathlib.Path(f"videos/{no}.jpg").exists() else {}
    kutu = istek("POST", f"{ben}/media", media_type="REELS", video_url=adres(no), caption=metin, is_ai_generated="true", **ek)["id"]
    for _ in range(10):
        time.sleep(BEKLE)
        durum = istek("GET", kutu, fields="status_code,status")
        if durum["status_code"] == "FINISHED":
            break
        if durum["status_code"] in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram videoyu işleyemedi: {durum}")
    else:
        sys.exit("Instagram videoyu zamanında işlemedi. Yayınlanmadı.")
    kimlik = istek("POST", f"{ben}/media_publish", creation_id=kutu)["id"]
    pathlib.Path("yayinlandi").mkdir(exist_ok=True)
    pathlib.Path(f"yayinlandi/{no}.json").write_text(json.dumps({"id": kimlik, "zaman": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
    print(f"Yayınlandı: {no}")


def main():
    if not os.environ.get("IG_TOKEN", "").strip():
        sys.exit("IG_TOKEN gizli değeri eklenmemiş.")
    hesaplar = istek("GET", "me/assigned_instagram_accounts", fields="id,username").get("data", [])
    ben = next((h for h in hesaplar if h.get("username") == HESAP), None)
    if not ben:
        sys.exit(f"Anahtar {HESAP} hesabını kapsamıyor. Kapsadıkları: {[h.get('username') for h in hesaplar]}")
    print("Bağlantı çalışıyor:", ben["username"])
    sira = [p.stem for p in sorted(pathlib.Path("onay").glob("*.txt"))
            if re.fullmatch(r"\d{3}", p.stem) and not pathlib.Path(f"yayinlandi/{p.stem}.json").exists()]
    if not sira:
        print("Yayınlanacak onaylı video yok.")
        return
    yayinla(sira[0], ben["id"])  # her çalışmada en fazla bir video


if __name__ == "__main__":
    main()
