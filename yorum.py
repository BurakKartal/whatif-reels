"""Instagram yorumları. "oku": yanıtlanmamış yeni yorumları hesap.json'a ekler (dosya depoya yalnızca şifreli girer).
"cevapla": cevap/<yorum id>.txt dosyalarındaki yanıtları gönderir, kaydı cevaplandi/ altına yazar. Yorum metni ve ad günlüğe yazılmaz."""
import json, pathlib, re, sys
import yayinla as ig
P = pathlib.Path
BASLANGIC = "2026-12-28T18:39:00+0000"  # bundan önceki yorumlara dokunulmaz
EN_COK = 10
BEN = "whatiflooping"


def gonderiler():
    return {json.loads(k.read_text())["id"]: k.stem for k in P("yayinlandi").glob("*.json")}


def bekleyen(medya):
    for y in ig.istek("GET", f"{medya}/comments", fields="id,text,username,timestamp,hidden,replies{username}", limit="50").get("data", []):
        yanitlar = [r.get("username") for r in y.get("replies", {}).get("data", [])]
        if y.get("username") != BEN and BEN not in yanitlar and not y.get("hidden") and y["timestamp"] >= BASLANGIC and not P(f"cevaplandi/{y['id']}.json").exists():
            yield y


def oku():
    s = json.loads(P("hesap.json").read_text()) if P("hesap.json").exists() else {}
    s["yorumlar"] = [{"id": y["id"], "video": no, "ad": y.get("username"), "metin": y.get("text", "")[:600], "zaman": y["timestamp"]} for m, no in gonderiler().items() for y in bekleyen(m)]
    P("hesap.json").write_text(json.dumps(s))
    print("Yanıt bekleyen yorum:", len(s["yorumlar"]))
    print("Görülebilen toplam yorum:", sum(len(ig.istek("GET", f"{m}/comments", fields="id", limit="50").get("data", [])) for m in gonderiler()))


def cevapla():
    is_var = [f for f in sorted(P("cevap").glob("*.txt")) if not P(f"cevaplandi/{f.stem}.json").exists()] if P("cevap").exists() else []
    if not is_var:
        return print("Gönderilecek yanıt yok.")
    if P("DUR").exists() or P("DUR_YORUM").exists():
        return print("Durdurma dosyası var, yanıt gönderilmedi.")
    acik = {y["id"] for m in gonderiler() for y in bekleyen(m)}
    P("cevaplandi").mkdir(exist_ok=True)
    kalan = EN_COK  # atlananlar sayılmaz, yoksa eski atlananlar yenileri engeller
    for f in is_var:
        if not kalan:
            break
        metin = f.read_text(encoding="utf-8").strip()
        if not f.stem.isdigit() or f.stem not in acik:
            print("Atlandı: yorum bizim gönderilerimizde değil ya da zaten yanıtlanmış.")
            continue
        if not 0 < len(metin) <= 300 or re.search(r"https?:|www\.|\w\.(com|net|org|io|me)\b|@|#", metin):
            print("Atlandı: yanıt uzun ya da bağlantı, etiket içeriyor.")
            continue
        y = ig.istek("POST", f"{f.stem}/replies", message=metin)
        P(f"cevaplandi/{f.stem}.json").write_text(json.dumps({"yanit": y.get("id")}))
        print("Yanıt gönderildi.")
        kalan -= 1


if __name__ == "__main__":
    {"oku": oku, "cevapla": cevapla}[sys.argv[1]]()
