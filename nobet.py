"""Nöbetçi: Claude görevleri çalışmasa da yayını sürdürür ve sahibine GitHub üzerinden e-posta gitmesini sağlar.
Her saat "bekle" ortamının 60 dakikalık zamanlayıcısıyla uyanır (beklerken makine kullanmaz), işini yapar, kendini yeniden sıraya koyar.
Yayın saatinden 8 dakika sonra video çıkmamışsa "Saatli yayın"ı başlatır; o da saat başına en fazla bir, kontrolden geçmiş video paylaşır.
Depo herkese açıktır: buraya ve sorun kayıtlarına rakam, anahtar ya da özel bilgi yazılmaz."""
import datetime as dt, json, os, pathlib, subprocess, sys, time, urllib.parse, urllib.request
import kontrol
P = pathlib.Path
D = dt.timedelta
DEPO = os.environ.get("GITHUB_REPOSITORY", "BurakKartal/whatif-reels")
SAHIP = DEPO.split("/")[0]
SAATLER = [(12, 30), (17, 30)]  # UTC
PAY, PENCERE = D(minutes=8), D(minutes=165)


def simdi():
    return dt.datetime.now(dt.timezone.utc)


def zaman(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def api(yontem, yol, **govde):
    r = urllib.request.Request(f"https://api.github.com/repos/{DEPO}/{yol}", method=yontem, data=json.dumps(govde).encode() if govde else None)
    for k, v in {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Accept": "application/vnd.github+json"}.items():
        r.add_header(k, v)
    with urllib.request.urlopen(r, timeout=60) as c:
        return json.loads(c.read() or b"null")


def guncelle():
    subprocess.run(["git", "pull", "-q", "--rebase"], check=True)


def bekleyen():
    s = P("sira.txt").read_text().split() if P("sira.txt").exists() else []
    s = [n for n in dict.fromkeys(s) if not P(f"yayinlandi/{n}.json").exists()]
    return [n for n in s if P(f"kontrol/{n}.json").exists()]


def cikti(bas):
    return any(zaman(json.loads(k.read_text())["zaman"]) >= bas for k in P("yayinlandi").glob("*.json"))


def isaret(dosya="saat.txt"):
    """Bir Claude görevinin son işareti (dosyanın son değişikliği)."""
    k = api("GET", f"commits?path={dosya}&per_page=1")
    return zaman(k[0]["commit"]["committer"]["date"]) if k else None


def kayit(baslik, sorun, metin, duzeldi):
    """Sorun varsa kayıt açar (günde en fazla bir kez yineler), düzelince kapatır. Her biri sahibine e-posta olarak gider."""
    acik = [i for i in api("GET", "issues?state=open&creator=github-actions%5Bbot%5D&per_page=50") if i["title"] == baslik]
    if sorun and not acik:
        api("POST", "issues", title=baslik, body=f"@{SAHIP} {metin}", assignees=[SAHIP])
        print("Haber verildi:", baslik)
    elif sorun:
        if simdi() - zaman(acik[0]["updated_at"]) > D(hours=20):
            api("POST", f"issues/{acik[0]['number']}/comments", body=f"@{SAHIP} Sorun sürüyor. {metin}")
    elif acik:
        api("POST", f"issues/{acik[0]['number']}/comments", body=f"@{SAHIP} {duzeldi}")
        api("PATCH", f"issues/{acik[0]['number']}", state="closed")
        print("Düzeldi:", baslik)


def saat_isi(bas):
    guncelle()
    b, dur = bekleyen(), P("DUR").exists()
    if not cikti(bas) and not dur:
        print("Yayın çıkmamış, Saatli yayın başlatılıyor.")
        api("POST", "actions/workflows/saatli.yml/dispatches", ref="main")
        for _ in range(30):
            time.sleep(30)
            guncelle()
            if cikti(bas):
                break
    sustu = isaret() < bas - D(hours=1)
    kac = len(bekleyen())
    kayit("Claude görevlerinden işaret gelmiyor", sustu,
          "Claude'un zamanlanmış görevleri bu yayın saatinde işaret vermedi. En olası neden kullanım sınırının dolması: "
          "https://claude.ai/settings/usage sayfasında ne zaman yenileneceği yazar. Yayınlar GitHub üzerinden sürüyor, "
          f"sırada kontrolden geçmiş {kac} video var. Bu sırada yeni video üretilmez, günlük rapor gelmez. "
          "Sınır yenilenince görevler kendiliğinden başlar. Abonelik duraklatıldıysa görevleri claude.ai'da yeniden açmanız gerekir.",
          "Claude görevleri yeniden çalışıyor. Sizin bir şey yapmanız gerekmiyor.")
    kayit("Yayın saatinde video çıkmadı", not dur and bool(b) and not cikti(bas),
          "Sırada kontrolden geçmiş video olduğu halde bu yayın saatinde Instagram'a video çıkmadı. "
          f"Ayrıntı: https://github.com/{DEPO}/actions . Üç saatlik yayın aralığı kapanana kadar yeniden denenir. "
          "Claude sohbetine \"yayın çıkmadı\" yazmanız yeterli.",
          "Yayın yeniden çalışıyor.")


def rapor_isi():
    """Günlük rapor 21.52'de (18.52 UTC) gider ve gidince rapor.txt'yi değiştirir. 22.50'ye kadar değişmediyse haber ver."""
    an = simdi()
    son = an.replace(hour=19, minute=50, second=0, microsecond=0)
    if an < son:
        son -= D(days=1)
    r = isaret("rapor.txt")
    if r is None:
        return
    gitmedi = r < son - D(hours=2)
    if gitmedi and isaret() < an - D(hours=20):
        return  # Claude'un hiçbir görevi çalışmıyor; onun haberi ayrıca gidiyor
    kayit("Günlük rapor e-postası gitmedi", gitmedi,
          "Bu akşamki günlük rapor gönderilemedi. En olası neden Gmail bağlantısının düşmesi: claude.ai'de Ayarlar > Bağlayıcılar > Gmail "
          "bölümünden yeniden bağlayın, sonra Claude sohbetine \"bağladım\" yazın. Yayınlar bundan etkilenmez.",
          "Günlük rapor yeniden gönderiliyor.")


def main():
    gecen = simdi() - zaman(api("GET", f"actions/runs/{os.environ['GITHUB_RUN_ID']}")["created_at"])
    if gecen < D(minutes=50):  # zamanlayıcı yoksa sonsuz döngüye girmesin
        return print("'bekle' ortamının 60 dakikalık zamanlayıcısı kurulmamış. Nöbet başlamadı.")
    try:
        try:
            rapor_isi()
        except Exception as e:  # rapor denetimi yayını asla engellemesin
            print("Rapor denetlenemedi:", e)
        an = simdi()
        for g in (0, 1):
            for s, d in SAATLER:
                bas = (an + D(days=g)).replace(hour=s, minute=d, second=0, microsecond=0)
                if an < bas + PAY <= an + D(minutes=62):
                    time.sleep((bas + PAY - simdi()).total_seconds())
                    return saat_isi(bas)
                if bas + PAY <= an <= bas + PENCERE:
                    return saat_isi(bas)
        print("Yayın saati uzak, nöbet sürüyor.")
    finally:
        api("POST", "actions/workflows/nobet.yml/dispatches", ref="main")


if __name__ == "__main__":
    main()
