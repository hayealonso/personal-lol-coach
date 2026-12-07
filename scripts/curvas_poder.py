#!/usr/bin/env python3
"""
Curvas de poder por minuto de un campeón (por defecto Gwen mid), siguiendo la
idea de "comparar igual con igual" del video de MachineLoLing
"The math behind champion scaling" (fase 1, sin modelo).

Para cada fuente de partidas (tú, Challenger/GM, un jugador de referencia)
calcula, minuto a minuto:
  - diferencia media de oro, XP y CS con el rival de línea (con margen de error)
  - ritmo: cuánto oro gana o pierde el equipo frente al rival en ese minuto
  - winrate "a la par": de las partidas con el oro de equipo parejo en ese
    minuto, cuántas se ganaron (intervalo de Wilson)
  - el winrate clásico según la duración de la partida, para comparar

Y por rival de línea (y por tipo de rival, si Data Dragon responde), quién gana
cada ventana de la partida: 1-6, 6-14, 14-20 y 20-25 minutos.

Uso:
    python curvas_poder.py
    python curvas_poder.py --fuente "Tú=datos_lol" --fuente "Challenger=datos_top/Gwen" --fuente "Sol1XD=datos_sol"

Si una carpeta tiene cuenta.json (la crea descargar_perfil.py), solo se usan
las partidas de esa cuenta. Genera <salida>/curvas_poder.md, curvas_minuto.csv
y ventanas_rival.csv. No usa la API de Riot (solo Data Dragon, oficial, para
el tipo de campeón).
"""
import argparse
import csv
import json
import math
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from estados_partida import cs, estados, ids_timeline, recorrer  # noqa: E402

UA = {"User-Agent": "personal-lol-coach/1.0"}
FUENTES_DEFECTO = ["Tú=datos_lol", "Challenger/GM=datos_top/Gwen", "Sol1XD=datos_sol"]
VENTANAS = [(1, 6), (6, 14), (14, 20), (20, 25)]
DURACIONES = [(15, 20), (20, 25), (25, 30), (30, 35), (35, 99)]
POCAS = 20  # menos muestras que esto en un minuto: se marca con *
BARRAS = "▁▂▃▄▅▆▇█"


# ---------- estadística ----------

def wilson(g, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = g / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    d = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - d, c + d)


def media_err(xs):
    """(media, margen 95%) de una lista de números."""
    xs = [x for x in xs if x is not None]
    n = len(xs)
    if n == 0:
        return (None, None)
    m = sum(xs) / n
    if n < 2:
        return (m, None)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, 1.96 * sd / math.sqrt(n))


def sparkline(vals):
    nums = [v for v in vals if v is not None]
    if not nums:
        return ""
    lo, hi = min(nums), max(nums)
    rango = hi - lo or 1
    return "".join(" " if v is None else BARRAS[round((v - lo) / rango * (len(BARRAS) - 1))] for v in vals)


# ---------- Data Dragon (opcional) ----------

def tipos_campeon():
    """championId -> primera etiqueta de Data Dragon (Assassin, Mage, Tank...)."""
    try:
        def bajar(url):
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        v = bajar("https://ddragon.leagueoflegends.com/api/versions.json")[0]
        data = bajar(f"https://ddragon.leagueoflegends.com/cdn/{v}/data/es_MX/champion.json")["data"]
    except Exception as e:
        print(f"Aviso: no pude bajar los campeones de Data Dragon ({e}); no agrupo por tipo de rival.")
        return {}
    nombres = {"Assassin": "Asesino", "Mage": "Mago", "Tank": "Tanque", "Fighter": "Luchador",
               "Marksman": "Tirador", "Support": "Soporte"}
    return {int(c["key"]): nombres.get(c["tags"][0], c["tags"][0]) for c in data.values() if c.get("tags")}


# ---------- extracción por partida ----------

def series_partida(m, tl, campeon, rol, puuid=None):
    """Series por minuto del jugador con ese campeón y su rival de línea, o None."""
    parts = m["info"]["participants"]
    yo = next((p for p in parts if p["championName"].lower() == campeon.lower()
               and (puuid is None or p["puuid"] == puuid)), None)
    if not yo or (rol and yo.get("teamPosition") != rol):
        return None
    rival = next((p for p in parts if p.get("teamPosition") == yo.get("teamPosition")
                  and p["teamId"] != yo["teamId"]), None)
    if not rival or not yo.get("teamPosition"):
        return None
    pid = ids_timeline(m, tl)
    a, b = str(pid.get(yo["puuid"])), str(pid.get(rival["puuid"]))
    equipo = {e["minuto"]: e for e in estados(m, tl) if e["equipo"] == yo["teamId"]}
    s = {"rival": rival["championName"], "rival_id": rival["championId"], "gano": bool(yo["win"]),
         "duracion": m["info"]["gameDuration"] / 60, "oro": [], "xp": [], "cs": [], "oro_eq": []}
    for t, f in enumerate(tl["info"]["frames"]):
        pf = f.get("participantFrames", {})
        if a not in pf or b not in pf:
            break
        s["oro"].append(pf[a].get("totalGold", 0) - pf[b].get("totalGold", 0))
        s["xp"].append(pf[a].get("xp", 0) - pf[b].get("xp", 0))
        s["cs"].append(cs(pf[a]) - cs(pf[b]))
        s["oro_eq"].append(equipo[t]["dif_oro"] if t in equipo else None)
    return s


def cargar_fuente(carpeta, campeon, rol):
    carpeta = Path(carpeta)
    puuid = None
    if (carpeta / "cuenta.json").exists():
        puuid = json.loads((carpeta / "cuenta.json").read_text(encoding="utf-8")).get("puuid")
    out = []
    for _, m, tl in recorrer(carpeta):
        try:
            s = series_partida(m, tl, campeon, rol, puuid)
        except (KeyError, TypeError):
            continue
        if s:
            out.append(s)
    return out


# ---------- cálculos ----------

def en(serie, t):
    return serie[t] if t < len(serie) else None


def curva_minutos(partidas, max_min, umbral):
    filas = []
    for t in range(1, max_min + 1):
        vivas = [s for s in partidas if len(s["oro"]) > t]
        oro = media_err([s["oro"][t] for s in vivas])
        xp = media_err([s["xp"][t] for s in vivas])
        csd = media_err([s["cs"][t] for s in vivas])
        ritmo = media_err([s["oro_eq"][t] - s["oro_eq"][t - 1] for s in vivas
                           if s["oro_eq"][t] is not None and s["oro_eq"][t - 1] is not None])
        par = [s for s in vivas if s["oro_eq"][t] is not None and abs(s["oro_eq"][t]) <= umbral]
        g = sum(s["gano"] for s in par)
        lo, hi = wilson(g, len(par))
        filas.append({
            "minuto": t, "partidas": len(vivas),
            "dif_oro": oro[0], "dif_oro_err": oro[1],
            "dif_xp": xp[0], "dif_cs": csd[0],
            "ritmo_oro_equipo": ritmo[0], "ritmo_err": ritmo[1],
            "par_partidas": len(par),
            "wr_par": 100 * g / len(par) if par else None,
            "wr_par_min": 100 * lo if par else None, "wr_par_max": 100 * hi if par else None,
        })
    return filas


def wr_duracion(partidas):
    out = []
    for lo, hi in DURACIONES:
        rs = [s for s in partidas if lo <= s["duracion"] < hi]
        g = sum(s["gano"] for s in rs)
        out.append((f"{lo}-{hi}" if hi < 99 else f"{lo}+", len(rs), 100 * g / len(rs) if rs else None))
    return out


def ventanas(grupo):
    """Cambio medio de la dif. de oro con el rival en cada ventana (oro/min)."""
    r = {}
    for a, b in VENTANAS:
        cambios = [(en(s["oro"], b) - en(s["oro"], a)) / (b - a) for s in grupo
                   if en(s["oro"], b) is not None and en(s["oro"], a) is not None]
        r[f"{a}-{b}"] = (sum(cambios) / len(cambios), len(cambios)) if cambios else (None, 0)
    return r


# ---------- salida ----------

def f(x, dec=0, signo=True):
    if x is None:
        return ""
    return f"{x:+.{dec}f}" if signo else f"{x:.{dec}f}"


def main():
    p = argparse.ArgumentParser(description="Curvas de poder por minuto (fase 1, sin modelo).")
    p.add_argument("--fuente", action="append",
                   help='Nombre=carpeta, se puede repetir. Por defecto: ' + ", ".join(FUENTES_DEFECTO))
    p.add_argument("--campeon", default="Gwen")
    p.add_argument("--rol", default="MIDDLE", help="TOP, JUNGLE, MIDDLE, BOTTOM, UTILITY o vacío para todos")
    p.add_argument("--umbral-par", type=int, default=1000,
                   help="Diferencia de oro de equipo máxima para considerar la partida a la par")
    p.add_argument("--minutos", type=int, default=30)
    p.add_argument("--min-rival", type=int, default=5, help="Mínimo de partidas para listar un rival")
    p.add_argument("--salida", default="curvas")
    a = p.parse_args()
    rol = a.rol.upper().replace("MID", "MIDDLE").replace("MIDDLEDLE", "MIDDLE")

    fuentes = {}
    for spec in a.fuente or FUENTES_DEFECTO:
        nombre, _, carpeta = spec.partition("=")
        if not Path(carpeta, "partidas").exists():
            print(f"Salto {nombre}: no existe {carpeta}/partidas.")
            continue
        datos = cargar_fuente(carpeta, a.campeon, rol)
        print(f"{nombre}: {len(datos)} partidas de {a.campeon} {rol or ''} con timeline.")
        if datos:
            fuentes[nombre] = datos
    if not fuentes:
        sys.exit("No hay partidas para analizar. Revisa las carpetas con --fuente.")

    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    curvas = {n: curva_minutos(d, a.minutos, a.umbral_par) for n, d in fuentes.items()}
    tipos = tipos_campeon()

    with open(salida / "curvas_minuto.csv", "w", newline="", encoding="utf-8") as fh:
        campos = ["fuente"] + list(next(iter(curvas.values()))[0].keys())
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        for n, filas in curvas.items():
            for r in filas:
                w.writerow({"fuente": n, **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}})

    filas_v = []
    for n, datos in fuentes.items():
        grupos = defaultdict(list)
        for s in datos:
            grupos[("rival", s["rival"])].append(s)
            if tipos:
                grupos[("tipo", tipos.get(s["rival_id"], "?"))].append(s)
        for (clase, nombre), g in grupos.items():
            if len(g) < a.min_rival:
                continue
            v = ventanas(g)
            filas_v.append({"fuente": n, "agrupa": clase, "rival": nombre, "partidas": len(g),
                            "wr": round(100 * sum(s["gano"] for s in g) / len(g), 1),
                            **{f"oro_min_{k}": (round(x, 1) if x is not None else "") for k, (x, _) in v.items()}})
    filas_v.sort(key=lambda r: (r["fuente"], r["agrupa"], -r["partidas"]))
    if filas_v:
        with open(salida / "ventanas_rival.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas_v[0].keys()))
            w.writeheader()
            w.writerows(filas_v)

    # ---- informe Markdown ----
    L = [f"# Curvas de poder: {a.campeon} {rol}".rstrip(), "",
         "Fase 1 del método de MachineLoLing (\"The math behind champion scaling\"), sin modelo. "
         f"Partida a la par = oro de equipo dentro de ±{a.umbral_par}. "
         f"Los minutos con menos de {POCAS} partidas llevan *. Ojo: en los minutos altos solo quedan "
         "las partidas que duraron eso, así que se mezclan con el sesgo de duración.", "",
         "## Partidas por fuente", ""]
    L += [f"- {n}: {len(d)} partidas, winrate {100 * sum(s['gano'] for s in d) / len(d):.1f}%" for n, d in fuentes.items()]

    L += ["", "## Forma de las curvas (mín. → máx. de cada fila)", "",
          "| Fuente | Dif. oro con el rival | Ritmo de oro del equipo | Winrate a la par |", "|---|---|---|---|"]
    for n, filas in curvas.items():
        L.append(f"| {n} | `{sparkline([r['dif_oro'] for r in filas])}` | "
                 f"`{sparkline([r['ritmo_oro_equipo'] for r in filas])}` | "
                 f"`{sparkline([r['wr_par'] for r in filas])}` |")

    nombres = list(curvas)
    L += ["", "## Diferencia de oro con el rival de línea", "",
          "Media ± margen de error del 95%. Positivo = ventaja de " + a.campeon + ".", "",
          "| Minuto | " + " | ".join(nombres) + " |", "|---" * (len(nombres) + 1) + "|"]
    for i in range(a.minutos):
        celdas = []
        for n in nombres:
            r = curvas[n][i]
            if r["dif_oro"] is None:
                celdas.append("")
                continue
            err = f" ± {r['dif_oro_err']:.0f}" if r["dif_oro_err"] is not None else ""
            celdas.append(f"{f(r['dif_oro'])}{err}{'*' if r['partidas'] < POCAS else ''}")
        L.append(f"| {i + 1} | " + " | ".join(celdas) + " |")

    L += ["", "## Ritmo: oro que gana el equipo frente al rival en cada minuto", "",
          "Versión sin modelo del \"poder por minuto\" del video: cuánto cambia la diferencia de oro "
          "de equipo durante ese minuto.", "",
          "| Minuto | " + " | ".join(nombres) + " |", "|---" * (len(nombres) + 1) + "|"]
    for i in range(a.minutos):
        L.append(f"| {i + 1} | " + " | ".join(
            f(curvas[n][i]["ritmo_oro_equipo"]) + ("*" if curvas[n][i]["partidas"] < POCAS else "")
            for n in nombres) + " |")

    L += ["", "## Winrate a la par", "",
          "De las partidas con el oro de equipo parejo en ese minuto, % ganadas (intervalo 95%). "
          "Por encima de 50% = el campeón valora más un estado parejo que el promedio.", "",
          "| Minuto | " + " | ".join(nombres) + " |", "|---" * (len(nombres) + 1) + "|"]
    for i in range(a.minutos):
        celdas = []
        for n in nombres:
            r = curvas[n][i]
            celdas.append("" if r["wr_par"] is None else
                          f"{r['wr_par']:.0f}% ({r['wr_par_min']:.0f}-{r['wr_par_max']:.0f}, n={r['par_partidas']})"
                          + ("*" if r["par_partidas"] < POCAS else ""))
        L.append(f"| {i + 1} | " + " | ".join(celdas) + " |")

    L += ["", "## Winrate según duración (gráfico clásico, para comparar)", "",
          "| Duración (min) | " + " | ".join(nombres) + " |", "|---" * (len(nombres) + 1) + "|"]
    tablas = {n: wr_duracion(d) for n, d in fuentes.items()}
    for i, (et, _, _) in enumerate(tablas[nombres[0]]):
        L.append(f"| {et} | " + " | ".join(
            "" if tablas[n][i][2] is None else f"{tablas[n][i][2]:.0f}% (n={tablas[n][i][1]})"
            for n in nombres) + " |")

    if filas_v:
        cab = [f"{x}-{y}" for x, y in VENTANAS]
        for clase, titulo in (("tipo", "tipo de rival"), ("rival", "rival")):
            fv = [r for r in filas_v if r["agrupa"] == clase]
            if not fv:
                continue
            L += ["", f"## Ventanas de poder por {titulo}", "",
                  "Oro por minuto que " + a.campeon + " gana (+) o pierde (−) frente al rival de línea "
                  f"en cada ventana. Solo grupos con {a.min_rival}+ partidas.", "",
                  "| Fuente | Rival | Partidas | WR | " + " | ".join(f"min {c}" for c in cab) + " |",
                  "|---" * (4 + len(cab)) + "|"]
            for r in fv:
                L.append(f"| {r['fuente']} | {r['rival']} | {r['partidas']} | {r['wr']}% | " +
                         " | ".join(f(r[f'oro_min_{c}'], 1) if r[f'oro_min_{c}'] != "" else "" for c in cab) + " |")

    (salida / "curvas_poder.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"Listo: {salida / 'curvas_poder.md'}, curvas_minuto.csv y ventanas_rival.csv.")


if __name__ == "__main__":
    main()
