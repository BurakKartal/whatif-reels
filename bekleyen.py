"""Yayın bekleyen video dosyaları depoda değil, "bekleyen" adlı GitHub sürümünde (Releases) durur.
  python3 bekleyen.py getir            sırada olan ve elde bulunmayan mp4/jpg dosyalarını indirir
  python3 bekleyen.py gonder 022       videos/022.mp4 ve .jpg'yi (L01 için uzun/) geçici dalla gönderir, yerine ulaştığını doğrular
  python3 bekleyen.py tasi             (yalnızca GitHub işleminde) gelen dosyaları sürüme koyar
  python3 bekleyen.py temizle          (yalnızca GitHub işleminde) yayınlanıp arşivlenenleri sürümden siler
Eskiden depoya eklenmiş dosyalar olduğu gibi kullanılmaya devam eder."""
import hashlib, os, pathlib, re, subprocess, sys, time, urllib.error, urllib.request
P = pathlib.Path
DEPO = os.environ.get("GITHUB_REPOSITORY", "BurakKartal/whatif-reels")
TABAN = f"https://github.com/{DEPO}/releases/download/bekleyen"
AD = re.compile(r"(\d{3}|L\d{2})\.(mp4|jpg)")


def yol(no, uz):
    return P("uzun" if no.startswith("L") else "videos") / f"{no}.{uz}"


def oku(ad):
    try:
        with urllib.request.urlopen(f"{TABAN}/{ad}", timeout=180) as c:
            return c.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def satir(dosya):
    s = P(dosya).read_text().split() if P(dosya).exists() else []
    return [n for n in dict.fromkeys(s) if re.fullmatch(r"\d{3}|L\d{2}", n)]


def bitti(n):
    """Kuyrukta olduğu her yerde yayınlandı ve Drive kopyası doğrulandı."""
    if not P(f"arsiv/{n}.json").exists():
        return False
    if n.startswith("L"):
        return P(f"yt_yayinlandi/{n}.json").exists()
    return P(f"yayinlandi/{n}.json").exists() and (n not in satir("yt_sira.txt") or P(f"yt_yayinlandi/{n}.json").exists())


def getir():
    if P(".git/info").is_dir():  # indirilenler yanlışlıkla depoya eklenmesin
        d = P(".git/info/exclude")
        t = d.read_text() if d.exists() else ""
        if "/videos/*.mp4" not in t:
            d.write_text(t + "\n/videos/*.mp4\n/videos/*.jpg\n/uzun/*.mp4\n/uzun/*.jpg\n")
    for n in dict.fromkeys(satir("sira.txt") + satir("yt_sira.txt") + satir("yt_uzun.txt")):
        for uz in ("mp4", "jpg"):
            d = yol(n, uz)
            if bitti(n) or d.exists():
                continue
            v = oku(d.name)
            if v is None:
                print("Bulunamadı:", d.name)
                continue
            d.parent.mkdir(exist_ok=True)
            d.write_bytes(v)
            print("İndirildi:", d.name)


def git(*a, **k):
    return subprocess.run(["git", *a], check=True, text=True, capture_output=True, **k).stdout.strip()


def gonder(no):
    if not re.fullmatch(r"\d{3}|L\d{2}", no):
        sys.exit("Numara 022 ya da L01 biçiminde olmalı.")
    dosya = [yol(no, "mp4"), yol(no, "jpg")]
    git("fetch", "-q", "--depth=1", "origin", "main")
    ust, ortam = git("rev-parse", "FETCH_HEAD"), {**os.environ, "GIT_INDEX_FILE": os.path.abspath(".git/gelen-index")}
    git("read-tree", ust, env=ortam)
    for d in dosya:
        git("update-index", "--add", "--cacheinfo", f"100644,{git('hash-object', '-w', '--no-filters', str(d))},gelen/{d.name}", env=ortam)
    kayit = git("commit-tree", git("write-tree", env=ortam), "-p", ust, "-m", f"Bekleme yerine: {no}")
    P(".git/gelen-index").unlink()
    git("push", "-q", "--force", "origin", f"{kayit}:refs/heads/gelen/{no}")
    for _ in range(40):
        time.sleep(10)
        if all((v := oku(d.name)) and hashlib.sha256(v).digest() == hashlib.sha256(d.read_bytes()).digest() for d in dosya):
            return print(no, "bekleme yerinde ve aslıyla aynı.")
    sys.exit(f"{no} bekleme yerine ulaşmadı. 'Bekleme yeri' işleminin günlüğüne bakın.")


def gh(*a):
    return subprocess.run(["gh", *a], check=True, text=True, capture_output=True).stdout


def tasi():
    d = [f for f in sorted(P("gelen").iterdir()) if AD.fullmatch(f.name)]
    if not d:
        sys.exit("Taşınacak dosya yok.")
    gh("release", "upload", "bekleyen", *map(str, d), "--clobber")
    print("Taşındı:", [f.name for f in d])


def temizle():
    for ad in gh("release", "view", "bekleyen", "--json", "assets", "-q", ".assets[].name").split():
        m = AD.fullmatch(ad)
        if m and bitti(m[1]):
            gh("release", "delete-asset", "bekleyen", ad, "--yes")
            print("Silindi (yayında ve arşivde):", ad)


if __name__ == "__main__":
    k = sys.argv[1:]
    {"getir": getir, "tasi": tasi, "temizle": temizle}[k[0]]() if k[0] != "gonder" else [gonder(n) for n in k[1:]]
