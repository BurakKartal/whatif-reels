"""Hangi istatistiklerin okunabildiğini dener. Değerleri yazdırmaz, yalnızca okunup okunmadığını söyler."""
import json, os, urllib.error, urllib.parse, urllib.request
API = "https://graph.facebook.com/v27.0"


def oku(yol, **alan):
    r = urllib.request.Request(f"{API}/{yol}?{urllib.parse.urlencode(alan)}")
    r.add_header("Authorization", "Bearer " + os.environ["IG_TOKEN"].strip())
    try:
        with urllib.request.urlopen(r, timeout=60) as c:
            return json.load(c), None
    except urllib.error.HTTPError as e:
        h = json.loads(e.read() or b"{}").get("error", {})
        return None, f"{h.get('code')}: {h.get('message', '')[:230]}"


hesap = oku("me/assigned_instagram_accounts", fields="id,username")[0]["data"]
ben = next(h["id"] for h in hesap if h["username"] == "whatiflooping")
kilit = json.load(open("yayinlandi/007.json"))["id"]
v, h = oku("me/permissions")
print("ALAN izinler", sorted(p["permission"] for p in v["data"] if p.get("status") == "granted") if v and "data" in v else h)
v, h = oku(kilit, fields="like_count,comments_count")
print("ALAN", sorted(v) if v else h)
for m in ["views", "reach", "likes", "comments", "shares", "saved", "reposts", "total_interactions", "ig_reels_avg_watch_time",
          "ig_reels_video_view_total_time", "reels_skip_rate", "follows", "profile_visits"]:
    v, h = oku(f"{kilit}/insights", metric=m)
    print("VIDEO", m, "OKUNDU" if v and v.get("data") else h or "boş")
v, h = oku(f"{ben}", fields="followers_count,media_count")
print("HESAP takipçi", "OKUNDU" if v and "followers_count" in v else h)
for m, k in [("engaged_audience_demographics", "country"), ("follower_demographics", "country")]:
    v, h = oku(f"{ben}/insights", metric=m, period="lifetime", timeframe="this_month", breakdown=k, metric_type="total_value")
    dolu = v and v.get("data") and v["data"][0].get("total_value", {}).get("breakdowns", [{}])[0].get("results")
    print("HESAP", m, k, "OKUNDU" if dolu else h or "boş")
v, h = oku(f"{ben}/insights", metric="follows_and_unfollows", period="day", metric_type="total_value")
print("HESAP follows_and_unfollows", "OKUNDU" if v and v.get("data") else h or "boş")
