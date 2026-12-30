"""Deneme: Instagram videoyu GitHub Releases adresinden alabiliyor mu? Yalnızca taslak hazırlatır, yayınlama çağrısı içermez."""
import hashlib, os, pathlib, sys, time, urllib.request
from yayinla import istek, HESAP
NO = "016"
T = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/bekleyen"
for u in ("mp4", "jpg"):
    with urllib.request.urlopen(f"{T}/{NO}.{u}", timeout=120) as c:
        v, tur, son = c.read(), c.headers.get("Content-Type"), c.geturl().split("/")[2]
    print(u, "aynı dosya:", hashlib.sha256(v).digest() == hashlib.sha256(pathlib.Path(f"videos/{NO}.{u}").read_bytes()).digest(), tur, son)
ben = next(h for h in istek("GET", "me/assigned_instagram_accounts", fields="id,username")["data"] if h["username"] == HESAP)["id"]
kutu = istek("POST", f"{ben}/media", media_type="REELS", video_url=f"{T}/{NO}.mp4", cover_url=f"{T}/{NO}.jpg", caption="draft", is_ai_generated="true")["id"]
for i in range(20):
    time.sleep(20)
    d = istek("GET", kutu, fields="status_code,status")
    print(20 * (i + 1), "sn:", d.get("status_code"), d.get("status"))
    if d["status_code"] != "IN_PROGRESS":
        break
sys.exit(0 if d["status_code"] == "FINISHED" else "Instagram bu adresten hazırlayamadı.")
