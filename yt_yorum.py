"""YouTube yorumları. "oku": yanıtlanmamış yeni yorumları hesap.json'a ekler (dosya depoya yalnızca şifreli girer).
"cevapla": yt_cevap/<yorum id>.txt dosyalarındaki yanıtları kanal adına gönderir, kaydı yt_cevaplandi/ altına yazar.
Yorum izni ayrı bir anahtardadır (YT_YORUM_TOKEN); yükleme anahtarına dokunmaz. Yorum metni ve ad günlüğe yazılmaz."""
import json, os, pathlib, re, sys, urllib.parse, urllib.request
import youtube as y
P = pathlib.Path
EN_COK = 10
BASLANGIC = "2026-12-28T00:00:00Z"  # kanalın ilk videosu


def giris():
    v = {"client_id": os.environ["YT_CLIENT_ID"].strip(), "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
         "refresh_token": os.environ["YT_YORUM_TOKEN"].strip(), "grant_type": "refresh_token"}
    t = y.cagir(urllib.request.Request("https://oauth2.googleapis.com/token", urllib.parse.urlencode(v).encode()))[0]
    izin = {x.rsplit("/", 1)[-1] for x in t.get("scope", "").split()}
    print("Yorum anahtarı izinleri:", sorted(izin), "| süre:", "sınırlı" if "refresh_token_expires_in" in t else "süresiz")
    if "youtube.force-ssl" not in izin:
        sys.exit("Yorum anahtarında yorum izni yok.")
    a = t["access_token"]
    if y.KANAL not in [x["id"] for x in y.oku(a, "channels", part="id", mine="true").get("items", [])]:
        sys.exit("Yorum anahtarı What If Looping kanalına bağlı değil.")
    return a


def videolar():
    return {json.loads(f.read_text())["id"]: f.stem for f in P("yt_yayinlandi").glob("*.json")}


def bekleyen(a, vid):
    """(yanıt bekleyen yorumlar, görülen toplam)"""
    try:
        r = y.oku(a, "commentThreads", part="snippet,replies", videoId=vid, maxResults=50, order="time", textFormat="plainText")
    except SystemExit as e:  # yorumları kapalı ya da kaldırılmış tek video ötekileri durdurmasın
        print("Bir videonun yorumları okunamadı:", e)
        return [], 0
    o = []
    for k in r.get("items", []):
        s, ust = k["snippet"], k["snippet"]["topLevelComment"]
        u = ust["snippet"]
        yanit = [(c["snippet"].get("authorChannelId") or {}).get("value") for c in k.get("replies", {}).get("comments", [])]
        if ((u.get("authorChannelId") or {}).get("value") != y.KANAL and y.KANAL not in yanit and s.get("canReply", True)
                and u["publishedAt"] >= BASLANGIC and not P(f"yt_cevaplandi/{ust['id']}.json").exists()):
            o.append({"id": ust["id"], "ad": u.get("authorDisplayName"), "metin": u.get("textDisplay", "")[:600], "zaman": u["publishedAt"]})
    return o, len(r.get("items", []))


def oku():
    if not os.environ.get("YT_YORUM_TOKEN", "").strip():
        return print("YouTube yorum izni henüz eklenmemiş.")
    a, hepsi, toplam = giris(), [], 0
    for vid, no in videolar().items():
        o, n = bekleyen(a, vid)
        hepsi += [{"platform": "youtube", "video": no, **x} for x in o]
        toplam += n
    s = json.loads(P("hesap.json").read_text()) if P("hesap.json").exists() else {}
    s["yt_yorumlar"] = hepsi
    P("hesap.json").write_text(json.dumps(s))
    print("YouTube'da yanıt bekleyen yorum:", len(hepsi), "| görülen toplam:", toplam)


def cevapla():
    is_var = [f for f in sorted(P("yt_cevap").glob("*.txt")) if not P(f"yt_cevaplandi/{f.stem}.json").exists()] if P("yt_cevap").exists() else []
    if not is_var:
        return print("YouTube'da gönderilecek yanıt yok.")
    if P("DUR").exists() or P("DUR_YT").exists() or P("DUR_YORUM").exists():
        return print("Durdurma dosyası var, yanıt gönderilmedi.")
    a = giris()
    acik = {x["id"] for vid in videolar() for x in bekleyen(a, vid)[0]}
    P("yt_cevaplandi").mkdir(exist_ok=True)
    kalan = EN_COK  # atlananlar sayılmaz, yoksa eski atlananlar yenileri engeller
    for f in is_var:
        if not kalan:
            break
        metin = f.read_text(encoding="utf-8").strip()
        if f.stem not in acik:
            print("Atlandı: yorum bizim videolarımızda değil ya da zaten yanıtlanmış.")
            continue
        if not 0 < len(metin) <= 300 or re.search(r"https?:|www\.|\w\.(com|net|org|io|me)\b|@|#", metin):
            print("Atlandı: yanıt uzun ya da bağlantı, etiket içeriyor.")
            continue
        r = urllib.request.Request("https://www.googleapis.com/youtube/v3/comments?part=snippet",
                                   json.dumps({"snippet": {"parentId": f.stem, "textOriginal": metin}}).encode(), method="POST")
        r.add_header("Authorization", "Bearer " + a)
        r.add_header("Content-Type", "application/json; charset=UTF-8")
        P(f"yt_cevaplandi/{f.stem}.json").write_text(json.dumps({"yanit": y.cagir(r)[0].get("id")}))
        print("YouTube yanıtı gönderildi.")
        kalan -= 1


if __name__ == "__main__":
    {"oku": oku, "cevapla": cevapla}[sys.argv[1]]()
