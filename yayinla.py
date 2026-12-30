"""Onaylanan videoları Instagram'da Reels olarak yayınlar.
Onay: onay/001.txt dosyası varsa videos/001.mp4 yayınlanır, sonuç yayinlandi/001.json olur.
Saatli yayın: MOD=saat iken sira.txt'deki sıradaki video 15.30 ve 20.30'da (Türkiye) çıkar. MOD=kontrol hiçbir şey yayınlamaz.
Durdurma: depoda DUR adlı bir dosya varken saatli yayın yapılmaz.
Anahtar yalnızca IG_TOKEN ortam değişkeninden (GitHub Secret) okunur, hiçbir yere yazılmaz."""
import kontrol as kontrol_kilidi
import datetime as dt, json, os, re, subprocess, sys, time, pathlib, urllib.error, urllib.parse, urllib.request

API = os.environ.get("IG_API", "https://graph.facebook.com/v27.0")
HESAP = os.environ.get("IG_HESAP", "whatiflooping")
SAATLER = [(12, 30), (17, 30)]  # UTC; Türkiye saatiyle 15.30 ve 20.30
PENCERE = dt.timedelta(hours=3)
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


def surum():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def adres(no, uzanti="mp4"):
    if os.environ.get("VIDEO_TABAN"):
        return f"{os.environ['VIDEO_TABAN']}/{no}.{uzanti}"
    sahip, depo = os.environ["GITHUB_REPOSITORY"].split("/")
    if subprocess.run(["git", "ls-files", "--error-unmatch", f"videos/{no}.{uzanti}"], capture_output=True).returncode == 0:
        u = f"https://raw.githubusercontent.com/{sahip}/{depo}/{surum()}/videos/{no}.{uzanti}"
    else:  # yeni videolar depoda değil, "bekleyen" sürümünde
        u = f"https://github.com/{sahip}/{depo}/releases/download/bekleyen/{no}.{uzanti}"
    for deneme in range(4):
        try:
            # Releases adresi yalnızca GET kabul eder; bir bayt okumak yeter
            with urllib.request.urlopen(u, timeout=30) as c:
                c.read(1)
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


def simdi():
    return dt.datetime.now(dt.timezone.utc)


def acik_saat(an):
    """Şu an içinde bulunulan yayın aralığının başlangıcı, yoksa None."""
    for s, d in reversed(SAATLER):
        bas = an.replace(hour=s, minute=d, second=0, microsecond=0)
        if bas <= an < bas + PENCERE:
            return bas


def siradakiler():
    satirlar = pathlib.Path("sira.txt").read_text(encoding="utf-8").split() if pathlib.Path("sira.txt").exists() else []
    return [n for n in dict.fromkeys(satirlar) if re.fullmatch(r"\d{3}", n) and not pathlib.Path(f"yayinlandi/{n}.json").exists()]


def son_gonderiler(ben):
    return istek("GET", f"{ben}/media", fields="id,caption,timestamp", limit="30").get("data", [])


def ayni_metin(no, gonderiler):
    metin = pathlib.Path(f"videos/{no}.txt").read_text(encoding="utf-8").split()
    return next((g for g in gonderiler if (g.get("caption") or "").split() == metin), None)


def saatli(ben, kontrol):
    sira, gonderiler = siradakiler(), son_gonderiler(ben)
    print("Sırada:", sira or "boş", "| Instagram'da görülen gönderi:", len(gonderiler))
    for n in sira:
        eksik = [u for u in ("mp4", "txt", "jpg") if not pathlib.Path(f"videos/{n}.{u}").exists()]
        if eksik and kontrol:
            sys.exit(f"{n} için dosya eksik: {eksik}")
        if eksik:  # biri eksikse diğerleri yine yayınlansın
            print(f"{n} atlanıyor, dosya eksik: {eksik}")
            sira = [x for x in sira if x != n]
    gecen = kontrol_kilidi.suz(sira)
    if kontrol:
        for n in sira:
            adres(n), adres(n, "jpg")
            print(n, "hazır", "(aynı metin zaten paylaşılmış)" if ayni_metin(n, gonderiler) else "")
        print("Kontrol bitti, hiçbir şey yayınlanmadı.")
        return
    if pathlib.Path("DUR").exists():
        return print("DUR dosyası var, yayın yapılmadı.")
    bas = acik_saat(simdi())
    if not bas:
        return print("Yayın saati değil.")
    zamanlar = [g["timestamp"] for g in gonderiler] + [json.loads(k.read_text())["zaman"] for k in pathlib.Path("yayinlandi").glob("*.json")]
    if any(dt.datetime.strptime(z, "%Y-%m-%dT%H:%M:%S%z") >= bas for z in zamanlar):
        return print("Bu saatin videosu zaten çıkmış.")
    for n in gecen:
        eski = ayni_metin(n, gonderiler)
        if eski:  # yayınlanmış ama kaydı yazılamamış
            pathlib.Path(f"yayinlandi/{n}.json").write_text(json.dumps({"id": eski["id"], "zaman": eski["timestamp"]}))
            continue
        return yayinla(n, ben)
    print("Sırada video yok.")


def main():
    if not os.environ.get("IG_TOKEN", "").strip():
        sys.exit("IG_TOKEN gizli değeri eklenmemiş.")
    hesaplar = istek("GET", "me/assigned_instagram_accounts", fields="id,username").get("data", [])
    ben = next((h for h in hesaplar if h.get("username") == HESAP), None)
    if not ben:
        sys.exit(f"Anahtar {HESAP} hesabını kapsamıyor. Kapsadıkları: {[h.get('username') for h in hesaplar]}")
    print("Bağlantı çalışıyor:", ben["username"])
    mod = os.environ.get("MOD", "")
    if mod:
        return saatli(ben["id"], kontrol=mod != "saat")
    sira = [p.stem for p in sorted(pathlib.Path("onay").glob("*.txt"))
            if re.fullmatch(r"\d{3}", p.stem) and not pathlib.Path(f"yayinlandi/{p.stem}.json").exists()]
    if not sira:
        print("Yayınlanacak onaylı video yok.")
        return
    yayinla(sira[0], ben["id"])  # her çalışmada en fazla bir video


if __name__ == "__main__":
    main()
