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
s["youtube"] = {"abone": int(k.get("subscriberCount", 0)), "izlenme": int(k.get("viewCount", 0)), "videolar": v}
P("hesap.json").write_text(json.dumps(s))
print("YouTube okunan video:", len(v), "/", len(kimlik))
