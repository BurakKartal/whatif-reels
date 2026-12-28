"""yt_sira.txt'deki sıradaki videoyu YouTube'a Shorts olarak yükler. Her yayın saatinde (15.30 ve 20.30) en fazla bir video.
Başlık ve açıklama yt/NNN.json'dan gelir, kayıt yt_yayinlandi/NNN.json olur. MOD=saat değilse yalnızca kontrol eder.
DUR ya da DUR_YT adlı dosya varken yükleme yapmaz. Anahtarlar yalnızca GitHub Secret'lardan okunur, yazdırılmaz."""
import kontrol
import datetime as dt, json, os, pathlib, re, sys, urllib.error, urllib.parse, urllib.request
KANAL = "UCbSxkdslwrsqQANiCreoaIQ"
SAATLER = [(12, 30), (17, 30)]  # UTC
PENCERE = dt.timedelta(hours=3)
P = pathlib.Path


def cagir(r, sure=60):
    try:
        with urllib.request.urlopen(r, timeout=sure) as c:
            return json.loads(c.read() or b"{}"), c.headers
    except urllib.error.HTTPError as e:
        h = json.loads(e.read() or b"{}")
        x = h.get("error")
        sys.exit(f"Google isteği reddetti ({e.code}): {x.get('message') if isinstance(x, dict) else [x, h.get('error_description')]}")


def giris():
    v = {"client_id": os.environ["YT_CLIENT_ID"].strip(), "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
         "refresh_token": os.environ["YT_REFRESH_TOKEN"].strip(), "grant_type": "refresh_token"}
    t = cagir(urllib.request.Request("https://oauth2.googleapis.com/token", urllib.parse.urlencode(v).encode()))[0]
    izin = {x.rsplit("/", 1)[-1] for x in t.get("scope", "").split()}
    if "youtube.upload" not in izin:
        sys.exit(f"Anahtarda yükleme izni yok: {sorted(izin)}")
    print("İzinler:", sorted(izin), "| süre:", "sınırlı" if "refresh_token_expires_in" in t else "süresiz")
    return t["access_token"]


def oku(anahtar, yol, **a):
    r = urllib.request.Request(f"https://www.googleapis.com/youtube/v3/{yol}?{urllib.parse.urlencode(a)}")
    r.add_header("Authorization", "Bearer " + anahtar)
    return cagir(r)[0]


def son_yuklenenler(anahtar):
    k = [x for x in oku(anahtar, "channels", part="contentDetails", mine="true").get("items", []) if x["id"] == KANAL]
    if not k:
        sys.exit("Anahtar What If Looping kanalına bağlı değil.")
    try:
        liste = oku(anahtar, "playlistItems", part="snippet", maxResults=50, playlistId=k[0]["contentDetails"]["relatedPlaylists"]["uploads"])
    except SystemExit as e:
        if "(404)" in str(e):  # kanalda henüz video yok
            return []
        raise
    return [{"id": x["snippet"]["resourceId"]["videoId"], "baslik": x["snippet"]["title"], "zaman": x["snippet"]["publishedAt"]} for x in liste.get("items", [])]


def yukle(anahtar, no, b, klasor="videos"):
    dosya = P(f"{klasor}/{no}.mp4").read_bytes()
    govde = {"snippet": {"title": b["title"], "description": b["description"], "tags": b.get("tags", []), "categoryId": "28",
                         "defaultLanguage": "en", "defaultAudioLanguage": "en"},
             "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    r = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", json.dumps(govde).encode(), method="POST")
    for k, v in {"Authorization": "Bearer " + anahtar, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4",
                 "X-Upload-Content-Length": str(len(dosya))}.items():
        r.add_header(k, v)
    adres = cagir(r)[1]["Location"]
    r = urllib.request.Request(adres, dosya, method="PUT")
    r.add_header("Content-Type", "video/mp4")
    return cagir(r, 600)[0]


def kaydet(no, kimlik, zaman):
    P("yt_yayinlandi").mkdir(exist_ok=True)
    P(f"yt_yayinlandi/{no}.json").write_text(json.dumps({"id": kimlik, "zaman": zaman}))


def simdi():
    return dt.datetime.now(dt.timezone.utc)


def main():
    satir = P("yt_sira.txt").read_text().split() if P("yt_sira.txt").exists() else []
    sira = [n for n in dict.fromkeys(satir) if re.fullmatch(r"\d{3}", n) and not P(f"yt_yayinlandi/{n}.json").exists()]
    sira = kontrol.suz(sira)
    bilgi = {}
    for n in sira:
        bilgi[n] = b = json.loads(P(f"yt/{n}.json").read_text(encoding="utf-8"))
        if not P(f"videos/{n}.mp4").exists() or not 0 < len(b["title"]) <= 100 or len(b["description"].encode()) > 5000 or re.search("[<>]", b["title"] + b["description"]):
            sys.exit(f"{n}: video, başlık ya da açıklama uygun değil")
    anahtar = giris()
    var = son_yuklenenler(anahtar)
    print("Sırada:", sira or "boş", "| kanaldaki video:", len(var))
    if os.environ.get("MOD") != "saat":
        return print("Kontrol bitti, hiçbir şey yüklenmedi.")
    if P("DUR").exists() or P("DUR_YT").exists():
        return print("Durdurma dosyası var, yükleme yapılmadı.")
    an = simdi()
    bas = next((b for s, d in reversed(SAATLER) if (b := an.replace(hour=s, minute=d, second=0, microsecond=0)) <= an < b + PENCERE), None)
    if not bas:
        return print("Yayın saati değil.")
    zamanlar = [v["zaman"] for v in var] + [json.loads(k.read_text())["zaman"] for k in P("yt_yayinlandi").glob("*.json")]
    if any(dt.datetime.fromisoformat(z.replace("Z", "+00:00")) >= bas for z in zamanlar):
        return print("Bu saatin videosu zaten yüklenmiş.")
    for n in sira:
        eski = next((v for v in var if v["baslik"] == bilgi[n]["title"]), None)
        if eski:
            kaydet(n, eski["id"], eski["zaman"])
            continue
        y = yukle(anahtar, n, bilgi[n])
        kaydet(n, y["id"], an.strftime("%Y-%m-%dT%H:%M:%SZ"))
        return print("Yüklendi:", n, "| görünürlük:", y.get("status", {}).get("privacyStatus"))
    print("Sırada video yok.")


def kapak(anahtar, kimlik, dosya):
    r = urllib.request.Request(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={kimlik}", P(dosya).read_bytes(), method="POST")
    r.add_header("Authorization", "Bearer " + anahtar)
    r.add_header("Content-Type", "image/jpeg")
    try:
        cagir(r, 120)
        print("Kapak eklendi.")
    except SystemExit as e:
        print("Kapak eklenemedi, video yayında:", e)


def uzun():
    """Haftada bir uzun video: Pazar 15.30'da, yt_uzun.txt sırasından. Dosyalar uzun/L01.mp4, .jpg ve .json."""
    satir = P("yt_uzun.txt").read_text().split() if P("yt_uzun.txt").exists() else []
    sira = [n for n in dict.fromkeys(satir) if re.fullmatch(r"L\d{2}", n) and not P(f"yt_yayinlandi/{n}.json").exists()]
    if not sira:
        return print("Uzun video sırası boş.")
    sira = kontrol.suz(sira)
    if not sira:
        return
    n = sira[0]
    b = json.loads(P(f"uzun/{n}.json").read_text(encoding="utf-8"))
    if not P(f"uzun/{n}.mp4").exists() or not 0 < len(b["title"]) <= 100 or len(b["description"].encode()) > 5000 or re.search("[<>]", b["title"] + b["description"]):
        sys.exit(f"{n}: uzun video, başlık ya da açıklama uygun değil")
    if P(f"uzun/{n}.jpg").stat().st_size > 2_000_000:
        sys.exit(f"{n}: kapak 2 MB'tan büyük")
    print("Uzun video hazır:", n)
    an = simdi()
    bas = an.replace(hour=12, minute=30, second=0, microsecond=0)
    if os.environ.get("MOD") != "saat" or P("DUR").exists() or P("DUR_YT").exists() or an.weekday() != 6 or not bas <= an < bas + PENCERE:
        return print("Uzun video için yayın zamanı değil.")
    anahtar = giris()
    eski = next((v for v in son_yuklenenler(anahtar) if v["baslik"] == b["title"]), None)
    if eski:
        return kaydet(n, eski["id"], eski["zaman"])
    if any(an - dt.datetime.fromisoformat(json.loads(k.read_text())["zaman"].replace("Z", "+00:00")) < dt.timedelta(days=5) for k in P("yt_yayinlandi").glob("L*.json")):
        return print("Bu haftanın uzun videosu zaten yayında.")
    y = yukle(anahtar, n, b, "uzun")
    kaydet(n, y["id"], an.strftime("%Y-%m-%dT%H:%M:%SZ"))
    print("Uzun video yüklendi:", n)
    kapak(anahtar, y["id"], f"uzun/{n}.jpg")


if __name__ == "__main__":
    uzun() if sys.argv[1:] == ["uzun"] else main()
