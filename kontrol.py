"""Kalite kilidi: kontrol/NNN.json yoksa ya da video kontrolden sonra değiştiyse o video paylaşılmaz.
Kayıt eklemek: python3 kontrol.py NNN "kısa not" (videoyu gerçekten inceledikten sonra)."""
import hashlib, json, pathlib, sys, time
P = pathlib.Path


def ozet(no):
    k = "uzun" if no.startswith("L") else "videos"
    m = hashlib.sha256()
    for u in ("mp4", "json" if k == "uzun" else "txt"):
        m.update(P(f"{k}/{no}.{u}").read_bytes())
    return m.hexdigest()


def gecti(no):
    d = P(f"kontrol/{no}.json")
    k = "uzun" if no.startswith("L") else "videos"
    if not P(f"{k}/{no}.mp4").exists():
        return False
    return d.exists() and json.loads(d.read_text(encoding="utf-8")).get("ozet") == ozet(no)


def suz(sira):
    tamam = [n for n in sira if gecti(n)]
    if tamam != sira:
        print("Kontrolden geçmemiş, atlanıyor:", [n for n in sira if n not in tamam])
    return tamam


if __name__ == "__main__":
    no, notu = sys.argv[1], sys.argv[2]
    P("kontrol").mkdir(exist_ok=True)
    P(f"kontrol/{no}.json").write_text(json.dumps({"ozet": ozet(no), "zaman": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "not": notu}, ensure_ascii=False), encoding="utf-8")
    print(no, "kontrolden geçti")
