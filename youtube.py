"""YouTube bağlantısını dener: anahtarı yeniler, hangi kanala bağlı olduğuna bakar. Hiçbir şey yüklemez, anahtar yazdırmaz."""
import json, os, sys, urllib.error, urllib.parse, urllib.request
KANAL = "UCbSxkdslwrsqQANiCreoaIQ"


def istek(url, veri=None, anahtar=None):
    r = urllib.request.Request(url, data=urllib.parse.urlencode(veri).encode() if veri else None)
    if anahtar:
        r.add_header("Authorization", "Bearer " + anahtar)
    try:
        with urllib.request.urlopen(r, timeout=60) as c:
            return json.load(c)
    except urllib.error.HTTPError as e:
        h = json.loads(e.read() or b"{}")
        x = h.get("error")
        sys.exit("Google isteği reddetti (%s): %s" % (e.code, (x.get("message") if isinstance(x, dict) else f"{x}: {h.get('error_description')}")))


eksik = [k for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN") if not os.environ.get(k, "").strip()]
if eksik:
    sys.exit(f"Eksik gizli değer: {eksik}")
t = istek("https://oauth2.googleapis.com/token", {"client_id": os.environ["YT_CLIENT_ID"].strip(), "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
          "refresh_token": os.environ["YT_REFRESH_TOKEN"].strip(), "grant_type": "refresh_token"})
print("SONUC izinler:", sorted(s.rsplit("/", 1)[-1] for s in t.get("scope", "").split()))
print("SONUC anahtar süresi:", "sınırlı, gün: %.1f" % (t["refresh_token_expires_in"] / 86400) if "refresh_token_expires_in" in t else "süresiz")
k = istek("https://www.googleapis.com/youtube/v3/channels?part=snippet,status&mine=true", anahtar=t["access_token"]).get("items", [])
print("SONUC doğru kanal:", any(x["id"] == KANAL for x in k), "| kanal sayısı:", len(k), "| uzun video izni:", [x["status"].get("longUploadsStatus") for x in k if x["id"] == KANAL])
