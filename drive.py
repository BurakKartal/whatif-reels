"""Yayınlanmış videoları sahibinin Google Drive'ındaki "What If Looping arşiv" klasörüne kopyalar.
Kopyanın boyutu ve md5'i aslıyla aynı çıkarsa arsiv/ID.json yazılır; tutmazsa kayıt yazılmaz. Hiçbir şey silmez.
İzin yalnızca drive.file: bu aracın kendi yüklediği dosyalar dışında hiçbir Drive dosyasını göremez."""
import datetime as dt, hashlib, json, os, pathlib, re, sys, urllib.parse, urllib.request
from youtube import cagir
KLASOR = "What If Looping arşiv"
TUR = "application/vnd.google-apps.folder"
API = "https://www.googleapis.com/drive/v3/files"
P = pathlib.Path


def giris():
    v = {"client_id": os.environ["YT_CLIENT_ID"].strip(), "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
         "refresh_token": os.environ["DRIVE_REFRESH_TOKEN"].strip(), "grant_type": "refresh_token"}
    t = cagir(urllib.request.Request("https://oauth2.googleapis.com/token", urllib.parse.urlencode(v).encode()))[0]
    izin = {x.rsplit("/", 1)[-1] for x in t.get("scope", "").split()}
    if "drive.file" not in izin:
        sys.exit(f"Anahtarda drive.file izni yok: {sorted(izin)}")
    if "drive" in izin or "drive.readonly" in izin:
        sys.exit("Anahtar gereğinden geniş izin taşıyor, yalnızca drive.file olmalı.")
    print("Süre:", "sınırlı" if "refresh_token_expires_in" in t else "süresiz")
    return t["access_token"]


def istek(anahtar, adres, govde=None, **ek):
    r = urllib.request.Request(adres, None if govde is None else json.dumps(govde).encode(), method="GET" if govde is None else "POST")
    for k, v in {"Authorization": "Bearer " + anahtar, "Content-Type": "application/json; charset=UTF-8", **ek}.items():
        r.add_header(k, v)
    return cagir(r)


def ara(anahtar, q):
    return istek(anahtar, API + "?" + urllib.parse.urlencode({"q": q + " and trashed=false", "fields": "files(id,name,size,md5Checksum)", "pageSize": 100}))[0].get("files", [])


def klasor(anahtar):
    var = ara(anahtar, f"name='{KLASOR}' and mimeType='{TUR}'")
    return var[0]["id"] if var else istek(anahtar, API + "?fields=id", {"name": KLASOR, "mimeType": TUR})[0]["id"]


def yukle(anahtar, ust, ad, veri):
    adres = istek(anahtar, "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&fields=id,size,md5Checksum",
                  {"name": ad, "parents": [ust]}, **{"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(veri))})[1]["Location"]
    r = urllib.request.Request(adres, veri, method="PUT")
    r.add_header("Content-Type", "video/mp4")
    return cagir(r, 900)[0]


def ayni(d, veri):
    return str(d.get("size")) == str(len(veri)) and d.get("md5Checksum") == hashlib.md5(veri).hexdigest()


def bekleyen():
    kisa = {k.stem: P(f"videos/{k.stem}.mp4") for k in P("yayinlandi").glob("*.json") if re.fullmatch(r"\d{3}", k.stem)}
    uzun = {k.stem: P(f"uzun/{k.stem}.mp4") for k in P("yt_yayinlandi").glob("L*.json") if re.fullmatch(r"L\d{2}", k.stem)}
    return {n: d for n, d in sorted({**kisa, **uzun}.items()) if d.exists() and not P(f"arsiv/{n}.json").exists()}


def main():
    is_ = bekleyen()
    print("Arşiv bekleyen:", list(is_) or "yok")
    if not os.environ.get("DRIVE_REFRESH_TOKEN", "").strip():
        return print("Drive izni henüz eklenmemiş.")
    anahtar = giris()
    if not is_:
        return
    ust = klasor(anahtar)
    var = ara(anahtar, f"'{ust}' in parents")
    P("arsiv").mkdir(exist_ok=True)
    hata = []
    for n, d in is_.items():
        veri, ad = d.read_bytes(), f"{n}.mp4"
        x = next((v for v in var if v["name"] == ad and ayni(v, veri)), None) or yukle(anahtar, ust, ad, veri)
        if not ayni(x, veri):
            hata.append(n)
            continue
        P(f"arsiv/{n}.json").write_text(json.dumps({"boyut": len(veri), "sha256": hashlib.sha256(veri).hexdigest(),
                                                    "zaman": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}))
        print("Arşivlendi ve doğrulandı:", n)
    if hata:
        sys.exit(f"Kopyası aslıyla aynı çıkmadı: {hata}")


if __name__ == "__main__":
    main()
