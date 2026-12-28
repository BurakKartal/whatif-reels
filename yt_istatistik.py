"""YouTube rakamlarını hesap.json'a ekler (dosya depoya yalnızca şifreli girer). Rakamları günlüğe yazdırmaz."""
import json, pathlib
import youtube as y
P = pathlib.Path
s = json.loads(P("hesap.json").read_text()) if P("hesap.json").exists() else {}
a = y.giris()
k = next(x for x in y.oku(a, "channels", part="statistics", mine="true")["items"] if x["id"] == y.KANAL)["statistics"]
kimlik = {json.loads(f.read_text())["id"]: f.stem for f in P("yt_yayinlandi").glob("*.json")}
v = {}
for i in range(0, len(kimlik), 50):
    for x in y.oku(a, "videos", part="statistics,status", id=",".join(list(kimlik)[i:i + 50])).get("items", []):
        t = x["statistics"]
        v[kimlik[x["id"]]] = {"id": x["id"], "views": int(t.get("viewCount", 0)), "likes": int(t.get("likeCount", 0)), "comments": int(t.get("commentCount", 0)),
                              "gorunurluk": x["status"]["privacyStatus"]}


def analiz(**f):
    """YouTube Analytics satırları; izin yoksa None."""
    r = y.urllib.request.Request("https://youtubeanalytics.googleapis.com/v2/reports?" + y.urllib.parse.urlencode(
        {"ids": "channel==MINE", "startDate": "2026-12-28", "endDate": y.simdi().strftime("%Y-%m-%d"), **f}))
    r.add_header("Authorization", "Bearer " + a)
    try:
        return y.cagir(r)[0].get("rows", [])
    except SystemExit as e:
        print("İzlenme süresi okunamadı:", e)
        return None


sure = analiz(metrics="estimatedMinutesWatched,subscribersGained")
if sure is not None:
    print("İzlenme süresi izni var.")
    for x in analiz(metrics="estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,shares", dimensions="video", sort="-estimatedMinutesWatched", maxResults=200) or []:
        if x[0] in kimlik and kimlik[x[0]] in v:
            v[kimlik[x[0]]].update(zip(("dakika", "ort_sn", "ort_yuzde", "abone_kazanc", "gonderme"), x[1:]))
s["youtube"] = {"izlenme_dakika": sure[0][0] if sure else (0 if sure == [] else None), "abone": int(k.get("subscriberCount", 0)), "izlenme": int(k.get("viewCount", 0)), "videolar": v}
P("hesap.json").write_text(json.dumps(s))
print("YouTube okunan video:", len(v), "/", len(kimlik))
