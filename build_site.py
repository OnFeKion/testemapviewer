#!/usr/bin/env python3
"""Utilitários do workflow.

  discover <repo_do_jogo> [--only id1,id2] --out ids.json
      Lista os gameMap do Dumont (id + nome) lendo Resources/Prototypes.

  build <pasta_MapImages> <ids.json> <site_dir>
      Copia o maior PNG de cada mapa para <site_dir>/maps/<id>.png
      e escreve <site_dir>/maps.json (id, name, file, w, h).
"""
import argparse, json, re, shutil, struct, sys
from pathlib import Path

# Arquivos de Resources/Maps/_Dumont. Mova o nome de uma lista para a outra
# quando a rotação mudar.
IN_ROTATION = [
    "bagel", "box", "cluster", "cog", "core", "eclipse", "farragus", "gamma",
    "marathon", "meta", "omega", "origin", "packed", "saltern", "tram2",
]
OUT_OF_ROTATION = [
    "falcon", "gaxstation", "glacier", "hyperion", "oasis", "train",
]


def discover(game, only, out):
    found = {}
    for f in Path(game, "Resources", "Prototypes").rglob("*.yml"):
        text = f.read_text(encoding="utf-8", errors="ignore")
        if "type: gameMap" not in text:
            continue
        for block in re.split(r"(?m)^- type: gameMap\s*$", text)[1:]:
            block = re.split(r"(?m)^- type:", block)[0]
            mid = re.search(r"(?m)^\s+id:\s*(\S+)", block)
            if not mid:
                continue
            mid = mid.group(1)
            name = re.search(r"(?m)^\s+mapName:\s*(.+?)\s*$", block)
            name = name.group(1).strip("'\"") if name else mid
            if name.startswith("map-name-"):
                name = mid
            path = re.search(r"(?m)^\s+mapPath:\s*(\S+)", block)
            if path:
                found[path.group(1).strip("'\"")] = {"id": mid, "name": name}

    result = []
    for stem in IN_ROTATION + OUT_OF_ROTATION:
        m = found.get(f"/Maps/_Dumont/{stem}.yml")
        if m:
            result.append({**m, "rotation": stem in IN_ROTATION})
        else:
            print(f"::warning::nenhum gameMap usa _Dumont/{stem}.yml")

    if only:
        ids = {i.strip().lower() for i in only.split(",") if i.strip()}
        result = [m for m in result if m["id"].lower() in ids]

    Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(result)} mapas: " + ", ".join(m["id"] for m in result))


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("não é PNG")
    return struct.unpack(">II", head[16:24])


def build(images, ids_json, site):
    images, site = Path(images), Path(site)
    (site / "maps").mkdir(parents=True, exist_ok=True)
    pngs = list(images.rglob("*.png"))
    out = []
    for m in json.loads(Path(ids_json).read_text(encoding="utf-8")):
        key = m["id"].lower()
        # pasta exata: "origin" não pode pegar "originhighpop"
        cands = [p for p in pngs if p.parent.name.lower() == key]
        if not cands:
            print(f"aviso: nenhuma imagem para {m['id']}", file=sys.stderr)
            continue
        best = max(cands, key=lambda p: p.stat().st_size)  # a grade da estação, não um shuttle
        dest = site / "maps" / f"{m['id']}.png"
        shutil.copyfile(best, dest)
        w, h = png_size(dest)
        out.append({"id": m["id"], "name": m["name"], "rotation": m["rotation"], "file": f"maps/{m['id']}.png", "w": w, "h": h})
    out.sort(key=lambda m: m["name"].lower())
    (site / "maps.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(out)} mapas publicados")
    if not out:
        sys.exit("nenhum mapa foi renderizado")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("discover"); d.add_argument("game"); d.add_argument("--only", default=""); d.add_argument("--out", required=True)
    b = sub.add_parser("build"); b.add_argument("images"); b.add_argument("ids"); b.add_argument("site")
    a = ap.parse_args()
    if a.cmd == "discover":
        discover(a.game, a.only, a.out)
    else:
        build(a.images, a.ids, a.site)
