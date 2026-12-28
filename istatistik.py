"""Yayındaki videoların rakamlarını okur ve hesap.json'a yazar. Bu dosya depoya yalnızca şifrelenmiş olarak girer.
Rakamları günlüğe yazdırmaz, çünkü depo herkese açıktır."""
import json, os, pathlib, sys, time, urllib.error, urllib.parse, urllib.request
API = "https://graph.facebook.com/v27.0"
OLCU = {"views": "views", "reach": "viewers", "likes": "likes", "comments": "comments", "shares": "sends", "saved": "saves",
        "reposts": "reposts", "ig_reels_avg_watch_time": "avg_watch_ms", "reels_skip_rate": "skip_rate"}


def oku(yol, **alan):
    r = urllib.request.Request(f"{API}/{yol}?{urllib.parse.urlencode(alan)}")
    r.add_header("Authorization", "Bearer " + os.environ["IG_TOKEN"].strip())
    try:
        with urllib.request.urlopen(r, timeout=60) as c:
            return json.load(c), None
    except urllib.error.HTTPError as e:
        h = json.loads(e.read() or b"{}").get("error", {})
        return None, f"{h.get('code')}: {h.get('message', '')[:200]}"


v, h = oku("me/assigned_instagram_accounts", fields="id,username,followers_count")
if not v:
    sys.exit(f"Hesap okunamadı ({h})")
hesap = next(x for x in v["data"] if x["username"] == "whatiflooping")
sonuc = {"zaman": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "takipci": hesap.get("followers_count"), "videolar": {}, "ulke": None}
for k in sorted(pathlib.Path("yayinlandi").glob("*.json")):
    kimlik, d = json.loads(k.read_text())["id"], {}
    v, h = oku(f"{kimlik}/insights", metric=",".join(OLCU))
    if v:
        for m in v["data"]:
            d[OLCU[m["name"]]] = m["values"][0]["value"] if m.get("values") else m.get("total_value", {}).get("value")
    else:
        print(k.stem, "okunamadı:", h)
    sonuc["videolar"][k.stem] = d
v, h = oku(f"{hesap['id']}/insights", metric="engaged_audience_demographics", period="lifetime", timeframe="this_month",
           breakdown="country", metric_type="total_value")
try:
    sonuc["ulke"] = {r["dimension_values"][0]: r["value"] for r in v["data"][0]["total_value"]["breakdowns"][0]["results"]}
except (TypeError, KeyError, IndexError):
    pass  # Instagram ülke bilgisini yeterli etkileşim olmadan vermez
pathlib.Path("hesap.json").write_text(json.dumps(sonuc))
print("Okunan video:", sum(bool(d) for d in sonuc["videolar"].values()), "/", len(sonuc["videolar"]), "| ülke", "var" if sonuc["ulke"] else "yok")
