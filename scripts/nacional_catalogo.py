#!/usr/bin/env python3
"""Descarga el catálogo de Supermercados Nacional para las categorías que usa CERAS.

Uso:  python3 scripts/nacional_catalogo.py [salida.json]
Por defecto escribe catalogo.json en la raíz del proyecto.

Lee la API de catálogo de la tienda (Magento GraphQL, POST /graphql), una
categoría a la vez y con una pausa entre pedidos para no cargar su servidor.
Solo usa la biblioteca estándar de Python.
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://supermercadosnacional.com/graphql"
SITE = "https://supermercadosnacional.com/"
PAUSE = 1.5  # segundos entre pedidos
PAGE = 100

# Categorías de Nacional -> categoría corta que se guarda en el catálogo
CATEGORIES = {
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

QUERY = """query($path:String!,$page:Int!,$size:Int!){
  products(filter:{category_url_path:{eq:$path}}, pageSize:$size, currentPage:$page){
    total_count
    items{ sku name url_key url_suffix stock_status
      price_range{ minimum_price{ regular_price{value} final_price{value} } } }
  }
}"""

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
    (r"(?:unidades|unidad|und|uds?|u)", "unidad"),
]
NUM = r"(\d+(?:[.,]\d+)?)"


def parse_size(name, cat=""):
    """Saca la presentación del nombre: 'Harina Líder 2 Kg' -> (2, 'kg')."""
    n = name.lower().replace("½", ".5")
    n = re.sub(r"\(\s*aprox[^)]*\)", " ", n)  # "(Aprox. 1-3 unidades por libra)" es solo una nota
    if re.search(r",\s*(?:lb|libra)\b|\bpor\s+libra\b|\bxlb\b", n):
        return 1.0, "lb"  # se vende por libra
    if cat == "Desechables y empaques":
        # en empaques las onzas son capacidad, no contenido: contar unidades
        m = re.search(r"(\d+)\s*(?:ct|und|unidades|uds?|piezas|pzas?)\b", n)
        return (float(m.group(1)), "unidad") if m else (1.0, "unidad")
    m = re.search(r"(\d+)\s*ct\b", n)
    if m:
        return float(m.group(1)), "unidad"
    for pat, unit in UNIT_WORDS:
        # paquetes múltiples: "6 x 200 g", "Pack 3 Und x 100 Gr"
        m = re.search(rf"(\d+)\s*(?:und\.?|unidades|u)?\s*x\s*{NUM}\s*{pat}\b", n)
        if m:
            return round(int(m.group(1)) * float(m.group(2).replace(",", ".")), 3), unit
        m = re.search(rf"{NUM}\s*{pat}\b\.?", n)
        if m:
            return float(m.group(1).replace(",", ".")), unit
    if re.search(r"\bdocena\b", n):
        return 1.0, "docena"
    if re.search(r"\b(?:por\s+)?libra\b|\blb\.?$|\bxlb\b", n):  # productos que se venden por libra
        return 1.0, "lb"
    return None, None


def post(variables):
    body = json.dumps({"query": QUERY, "variables": variables}).encode()
    req = urllib.request.Request(API, data=body, headers={
        "Content-Type": "application/json",
        "User-Agent": "CERAS-cotizador/1.0 (uso interno)",
    })
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                data = json.load(r)
            if data.get("errors"):
                raise RuntimeError(data["errors"][0].get("message"))
            return data["data"]["products"]
        except Exception as e:  # reintenta con espera creciente
            if attempt == 2:
                raise
            print(f"  reintento ({e})", file=sys.stderr)
            time.sleep(5 * (attempt + 1))


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "catalogo.json"
    seen = {}
    for path, cat in CATEGORIES.items():
        page, total = 1, None
        while True:
            res = post({"path": path, "page": page, "size": PAGE})
            total = res["total_count"]
            for it in res["items"]:
                sku = str(it["sku"])
                if sku in seen:
                    continue
                pr = it["price_range"]["minimum_price"]
                final, regular = pr["final_price"]["value"], pr["regular_price"]["value"]
                if not final:
                    continue
                qty, unit = parse_size(it["name"], cat)
                rec = {"s": sku, "n": it["name"].strip(), "p": round(final, 2), "c": cat,
                       "u": (it.get("url_key") or "") + (it.get("url_suffix") or "")}
                if regular and regular > final:
                    rec["r"] = round(regular, 2)
                if qty:
                    rec["q"], rec["m"] = qty, unit
                if it.get("stock_status") != "IN_STOCK":
                    rec["x"] = 1  # agotado
                seen[sku] = rec
            print(f"{path}: página {page}, {len(res['items'])} de {total}", file=sys.stderr)
            if page * PAGE >= total or not res["items"]:
                break
            page += 1
            time.sleep(PAUSE)
        time.sleep(PAUSE)

    items = sorted(seen.values(), key=lambda r: (r["c"], r["n"].lower()))
    if len(items) < 200:
        sys.exit(f"Solo {len(items)} productos: algo falló, no se guarda el catálogo.")
    now = datetime.now(timezone(timedelta(hours=-4)))  # hora de República Dominicana
    doc = {"tienda": "Supermercados Nacional", "sitio": SITE, "fecha": now.isoformat(timespec="minutes"),
           "total": len(items), "productos": items}
    out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    sin = sum(1 for r in items if "q" not in r)
    print(f"Guardado {out}: {len(items)} productos ({sin} sin presentación reconocida).", file=sys.stderr)


if __name__ == "__main__":
    main()
