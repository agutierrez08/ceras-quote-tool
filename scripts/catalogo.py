#!/usr/bin/env python3
"""Descarga el catálogo de precios de los supermercados que usa CERAS.

Uso:  python3 scripts/catalogo.py [salida.json] [--solo N|S]
Por defecto escribe catalogo.json en la raíz del proyecto.

Tiendas:
  N = Supermercados Nacional (Magento GraphQL, POST /graphql)
  S = La Sirena (VTEX, /api/catalog_system/pub/products/search)

Lee una categoría a la vez, con una pausa entre pedidos para no cargar los
servidores. Si una tienda falla, conserva los productos de esa tienda del
catálogo anterior, para que un mal día no vacíe la lista.
Solo usa la biblioteca estándar de Python.
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

PAUSE = 1.5  # segundos entre pedidos
UA = "CERAS-cotizador/1.0 (uso interno)"
STORES = {
    "N": {"nombre": "Supermercados Nacional", "sitio": "https://supermercadosnacional.com/"},
    "S": {"nombre": "La Sirena", "sitio": "https://www.sirena.do/"},
}

# ---------- Nacional: categoría (url_path) -> categoría corta ----------
NAC_API = "https://supermercadosnacional.com/graphql"
NAC_CATEGORIES = {
    "despensa/reposteria": "Repostería",
    "despensa/azucar-y-edulcorantes": "Azúcares",
    "despensa/aceites": "Aceites",
    "lacteos-y-huevos": "Lácteos y huevos",
    "quesos-y-embutidos/quesos/queso-crema-y-untable": "Lácteos y huevos",
    "frutas-y-vegetales": "Frutas y vegetales",
    "despensa/condimentos-y-especias/especias": "Especias",
    "despensa/condimentos-y-especias/sal": "Especias",
    "despensa/desayuno/cocoa-y-saborizantes": "Repostería",
    "despensa/desayuno/feculas-de-maiz-y-cremas-de-trigo": "Repostería",
    "despensa/desayuno/miel-y-melaza": "Azúcares",
    "despensa/mermeladas-y-untables": "Untables",
    "despensa/picaderas/semillas-frutos-secos-y-deshidratados": "Frutos secos",
    "despensa/chocolates-y-confiteria/chocolates": "Chocolates",
    "limpieza-y-desechables/desechables-y-organizacion": "Desechables y empaques",
}
NAC_QUERY = """query($path:String!,$page:Int!,$size:Int!){
  products(filter:{category_url_path:{eq:$path}}, pageSize:$size, currentPage:$page){
    total_count
    items{ sku name url_key url_suffix stock_status
      price_range{ minimum_price{ regular_price{value} final_price{value} } } }
  }
}"""

# ---------- La Sirena: ruta de ids de categoría (fq=C:/...) -> categoría corta ----------
SIR_API = "https://www.sirena.do/api/catalog_system/pub/products/search"
SIR_CATEGORIES = {
    "1/11/90": "Repostería",          # harinas
    "1/11/91": "Repostería",          # ingredientes para repostería
    "1/11/86": "Repostería",          # chocolate en tabla y cocoas
    "1/11/83": "Azúcares",            # azúcar y mieles
    "1/11/80": "Aceites",
    "1/11/89": "Especias",            # especias y condimentos
    "1/14": "Lácteos y huevos",
    "1/20/133": "Lácteos y huevos",   # quesos
    "1/12": "Frutas y vegetales",
    "1/13/101": "Untables",
    "1/13/98": "Chocolates",
    "1/13/102": "Repostería",         # postres y gelatinas
    "1/19/130": "Frutos secos",
    "1/15/114": "Desechables y empaques",
}
SIR_PAGE = 50  # máximo que permite la API

# ---------- presentación a partir del nombre ----------
# Unidades que entiende la app (mismas claves que UNITS en index.html)
UNIT_WORDS = [
    (r"(?:fl\.?\s*oz|onz(?:as)?\.?\s*fl(?:uidas)?|oz\.?\s*fl)", "onza fl"),
    (r"(?:lbs?|libras?)", "lb"),
    (r"(?:kgs?|kilos?|kilogramos?)", "kg"),
    (r"(?:onz|oz|onzas?)", "oz"),
    (r"(?:gr?s?|gramos?)", "g"),
    (r"(?:gal(?:ón|on)?(?:es)?|gl)", "galón"),
    (r"(?:ml|mililitros?)", "ml"),
    (r"(?:lts?|l|litros?)", "L"),
    (r"(?:unidades|unidad|und|uds?|un|u)", "unidad"),
]
NUM = r"(\d+(?:[.,]\d+)?)"
COUNT = r"(?:ct|und|unidades|uds?|un|piezas|pzas?)"


def parse_size(name, cat=""):
    """Saca la presentación del nombre: 'Harina Líder 2 Kg' -> (2, 'kg')."""
    n = name.lower().replace("½", ".5")
    n = re.sub(r"\(\s*aprox[^)]*\)", " ", n)  # "(Aprox. 1-3 unidades por libra)" es solo una nota
    if re.search(r",\s*(?:lb|libra)\b|\bpor\s+libra\b|\bxlb\b", n):
        return 1.0, "lb"  # se vende por libra
    if cat == "Desechables y empaques":
        # en empaques las onzas son capacidad, no contenido: contar unidades
        m = re.search(rf"(\d+)\s*{COUNT}\b", n) or re.search(r"\b(\d+)\s*/\s*1\b", n)
        return (float(m.group(1)), "unidad") if m else (1.0, "unidad")
    m = re.search(rf"{NUM}\s*(?:qt|cuartos?)\b", n)  # cuarto de galón = 946 ml
    if m:
        return round(float(m.group(1).replace(",", ".")) * 946.353), "ml"
    m = re.search(r"(\d+)\s*ct\b", n) or re.search(r"\b(\d+)\s*/\s*1\b", n)  # "50ct", "12/1"
    if m:
        return float(m.group(1)), "unidad"
    for pat, unit in UNIT_WORDS:
        # paquetes múltiples: "6 x 200 g", "Pack 3 Und x 100 Gr"
        m = re.search(rf"(\d+)\s*(?:und\.?|unidades|u)?\s*x\s*{NUM}\s*{pat}\b", n)
        if m:
            return round(int(m.group(1)) * float(m.group(2).replace(",", ".")), 3), unit
        m = re.search(rf"{NUM}\s*{pat}(?![a-záéíóúñ])\.?", n)
        if m:
            return float(m.group(1).replace(",", ".")), unit
    if re.search(r"\bdocena\b", n):
        return 1.0, "docena"
    if re.search(r"\b(?:por\s+)?libra\b|\blb\.?$|\bxlb\b", n):  # productos que se venden por libra
        return 1.0, "lb"
    return None, None


def http_json(url, body=None):
    req = urllib.request.Request(url, data=body, headers={"User-Agent": UA, "Accept": "application/json",
                                                          **({"Content-Type": "application/json"} if body else {})})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except Exception as e:  # reintenta con espera creciente
            if attempt == 2:
                raise
            print(f"  reintento ({e})", file=sys.stderr)
            time.sleep(5 * (attempt + 1))


def record(store, sku, name, final, regular, cat, url, available, qty=None, unit=None):
    if not final:
        return None
    if qty is None:
        qty, unit = parse_size(name, cat)
    rec = {"s": sku, "t": store, "n": re.sub(r"\s+", " ", name).strip(), "p": round(final, 2), "c": cat, "u": url}
    if regular and regular > final:
        rec["r"] = round(regular, 2)
    if qty:
        rec["q"], rec["m"] = qty, unit
    if not available:
        rec["x"] = 1  # agotado
    return rec


def fetch_nacional():
    seen = {}
    for path, cat in NAC_CATEGORIES.items():
        page = 1
        while True:
            body = json.dumps({"query": NAC_QUERY, "variables": {"path": path, "page": page, "size": 100}}).encode()
            data = http_json(NAC_API, body)
            if data.get("errors"):
                raise RuntimeError(data["errors"][0].get("message"))
            res = data["data"]["products"]
            for it in res["items"]:
                sku = str(it["sku"])  # los SKU de Nacional quedan como estaban (enlaces ya guardados)
                if sku in seen:
                    continue
                pr = it["price_range"]["minimum_price"]
                rec = record("N", sku, it["name"], pr["final_price"]["value"], pr["regular_price"]["value"], cat,
                             (it.get("url_key") or "") + (it.get("url_suffix") or ""), it.get("stock_status") == "IN_STOCK")
                if rec:
                    seen[sku] = rec
            print(f"Nacional {path}: página {page}, {len(res['items'])} de {res['total_count']}", file=sys.stderr)
            if page * 100 >= res["total_count"] or not res["items"]:
                break
            page += 1
            time.sleep(PAUSE)
        time.sleep(PAUSE)
    return list(seen.values())


def fetch_sirena():
    seen = {}
    for path, cat in SIR_CATEGORIES.items():
        start = 0
        while True:
            url = f"{SIR_API}?fq=C:/{path}/&_from={start}&_to={start + SIR_PAGE - 1}"
            res = http_json(url)
            for p in res:
                sku = "S" + str(p["productId"])  # prefijo S: no choca con los SKU de Nacional
                if sku in seen or not p.get("items"):
                    continue
                it = p["items"][0]
                offer = (it.get("sellers") or [{}])[0].get("commertialOffer") or {}
                qty = unit = None
                mu = (it.get("measurementUnit") or "").lower()
                if mu in ("lb", "kg", "g") and re.search(r"\b(?:lb|kg)\.?$|\bpor\s+libra\b", p["productName"].lower()):
                    qty, unit = 1.0, mu  # se vende por peso: el precio es por 1 lb / 1 kg
                rec = record("S", sku, p["productName"], offer.get("Price"), offer.get("ListPrice"), cat,
                             f"{p['linkText']}/p", bool(offer.get("IsAvailable")), qty, unit)
                if rec:
                    seen[sku] = rec
            print(f"Sirena C:/{path}: {start}-{start + len(res) - 1}", file=sys.stderr)
            if len(res) < SIR_PAGE or start + SIR_PAGE >= 2500:
                break
            start += SIR_PAGE
            time.sleep(PAUSE)
        time.sleep(PAUSE)
    return list(seen.values())


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    solo = sys.argv[sys.argv.index("--solo") + 1] if "--solo" in sys.argv else None
    if solo in args:
        args.remove(solo)
    out = Path(args[0]) if args else Path(__file__).resolve().parent.parent / "catalogo.json"

    try:
        old_doc = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    except Exception:
        old_doc = {}
    previous = old_doc.get("productos", [])
    old_dates = {c: (t or {}).get("fecha") for c, t in (old_doc.get("tiendas") or {}).items()}
    old_dates.setdefault("N", old_doc.get("fecha"))  # catálogo viejo: solo Nacional
    now = datetime.now(timezone(timedelta(hours=-4)))  # hora de República Dominicana
    tiendas, items = {}, []
    for code, fetch, minimum in (("N", fetch_nacional, 200), ("S", fetch_sirena, 200)):
        old = [r for r in previous if r.get("t", "N") == code]
        for r in old:
            r.setdefault("t", code)
        if solo and solo != code:
            got, ok = old, False
        else:
            try:
                got = fetch()
                ok = len(got) >= minimum
                if not ok:
                    print(f"{STORES[code]['nombre']}: solo {len(got)} productos, se conserva el catálogo anterior.", file=sys.stderr)
            except Exception as e:
                got, ok = [], False
                print(f"{STORES[code]['nombre']}: falló ({e}), se conserva el catálogo anterior.", file=sys.stderr)
            if not ok:
                got = old
        items += got
        tiendas[code] = {**STORES[code], "fecha": now.isoformat(timespec="minutes") if ok else old_dates.get(code),
                         "total": len(got), "ok": ok}

    if len(items) < 200:
        sys.exit(f"Solo {len(items)} productos: algo falló, no se guarda el catálogo.")
    items.sort(key=lambda r: (r["c"], r["n"].lower(), r["t"]))
    fechas = [t["fecha"] for t in tiendas.values() if t["fecha"]]
    doc = {"fecha": max(fechas) if fechas else now.isoformat(timespec="minutes"), "tiendas": tiendas,
           "total": len(items), "productos": items}
    out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for code, t in tiendas.items():
        sin = sum(1 for r in items if r["t"] == code and "q" not in r)
        print(f"{t['nombre']}: {t['total']} productos ({sin} sin presentación){'' if t['ok'] else ' — catálogo anterior'}", file=sys.stderr)
    print(f"Guardado {out}: {len(items)} productos.", file=sys.stderr)


if __name__ == "__main__":
    main()
