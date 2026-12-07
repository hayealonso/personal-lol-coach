# Gwen MID en sitios de estadísticas (v0.1, leído el 2026-12-07)

Lectura manual en el navegador, una página por sitio. Sin scraping, sin login, sin instalar nada.
Rango: Emerald+ en lolalytics y u.gg. En op.gg el filtro de rango no se veía en el texto (**SUPUESTO**: su default, Emerald+).
Parche: lolalytics y op.gg dicen "16.23", u.gg dice "26.23". **SUPUESTO**: es el mismo parche con distinta numeración.

## 1. Qué ofrece cada sitio y qué dicen sus términos

| Sitio | Stats Gwen (matchup/build/runas) | Perfil propio | Coach IA | API pública / exportar | Términos sobre scraping |
|---|---|---|---|---|---|
| op.gg | Sí, por carril | Sí | No visto | No. Su ayuda dice que los datos vienen de la API de Riot y son "solo uso personal", sin reprocesar ni pasar a terceros | **Prohíbe** scraping, data mining y scripts automáticos |
| u.gg | Sí, por carril y rango | Sí (PLUS de pago para "tus counters") | No | No | ToS de 2018 sin cláusula de scraping explícita; tiene una cláusula de "no divulgar sus ideas" |
| lolalytics | Sí, la más detallada (deltas, 40+ rivales mid) | No (lo deriva a XDX.gg) | No | No pública (**SUPUESTO**, no hallé docs) | No encontré página de términos (pendiente) |
| Mobalytics | Sí | Sí | Sí (GPI) | No | **Prohíbe** bots/crawlers y extraer datos **para entrenar IA** (choca con la idea de la red neuronal) |
| Blitz | Sí | Sí | No visto | No | Prohíbe copiar, reproducir o "espejar" el contenido; la app es de escritorio (no la bajé) |
| iTero | Stats de campeón web; coach de draft + "Macro Coach" IA post-partida | Sí, vía app | Sí | No mencionan | No revisado; requiere app .exe para lo principal (no la bajé) |
| "Professor" | **SUPUESTO**: es Porofessor (porofessor.gg), app de Overwolf de partida en vivo | Sí | No | No | No revisado |

Conclusión: todos sacan sus datos de la misma API oficial de Riot. Sirven para **mirar y comparar a mano**. Para entrenar la red, lo limpio es calcular lo mismo con tus datos de la API de Riot (ya los tienes) y usar estos sitios solo como control.

## 2. Build y runas Gwen mid

| Elemento | lolalytics | u.gg | op.gg |
|---|---|---|---|
| WR general | 55.45% (17,626 partidas), S-, #7/93 | 54.3% (13,010), A, #3/60 | — |
| Runas más jugadas | **First Strike** + Cash Back, Biscuits/Triple Tonic, Jack of All Trades; secundaria Brujería (Absolute Focus, Gathering Storm): 56.35% (9,551) | Igual (First Strike + Brujería): 55.1% (4,114) | First Strike + Brujería: 52% pick, 54.88% WR (8,327). Storm Raider's + Inspiración: 24% pick, 54.08% (3,852) |
| Hechizos | Flash+TP 55.01% (7,164); Flash+Exhaust mejor WR pero 514 partidas | Flash+Ignite 55.14% | Flash+TP 41% pick, 53.6% |
| Orden | Q > E > W | Q > E > W | Q > E > W |
| Inicio | Doran's Ring + 2 pociones (55.97%) | Igual | Igual |
| Core | Dusk and Dawn → Sorcerer's → Shadowflame (58.61%, 5,960). Alternativa Lich Bane → Shadowflame (59.62%, 2,717) | Dusk and Dawn core (57.99%, 4,244) | DaD → Shadowflame → Rabadon 63% (4,091); Lich Bane → Shadowflame → Rabadon 60.9% (1,884) |
| 4º/5º | Rabadon, Malignance, Void Staff, Zhonya's | Similar | Rabadon, Zhonya's, Malignance, Void, Stormsurge |

Nota: el WR de "core build" siempre sale inflado (quien completa 3 ítems suele ir ganando). Compara entre opciones, no contra el 50%.

## 3. Matchups mid (lo más útil)

Lista completa de lolalytics en `lolalytics_gwen_mid_2026-12-07.csv` (42 rivales, con Δ2 = cuánto mejor/peor que lo esperado).

| Rival | lolalytics WR (partidas) | u.gg WR | op.gg WR | Lectura |
|---|---|---|---|---|
| LeBlanc | 44.95% (327) | 48.1% | 43.7% (261) | Peor matchup en los 3 sitios |
| Xerath | 50.39% (256) | 47.7% | 45.5% (202) | Difícil en los 3 |
| Talon | 49.67% (151) | — | — | Difícil |
| Akali | 51.46% (616) | 49.2% | — | Difícil |
| Lissandra | 50.65% (383) | 52.5% | — | Difícil |
| Ahri | 52.26% (1,016) | 50.3% | — | Algo difícil, muy común |
| Galio | 53.50% (443) | 50.2% | — | Molesto |
| Kayle / Riven / Pantheon | — | — | 39.6% / 44.1% / 44.8% (≤60 partidas) | Muestra chica, no fiarse |
| Ezreal | 65.57% (366) | — | 63.9% (288) | Muy favorable |
| Anivia | 65.15% (198) | — | 62.7% (161) | Muy favorable |
| Veigar | 62.06% (398) | — | 61.4% (282) | Muy favorable |
| Lux | 60.98% (346) | — | 60.4% (260) | Favorable |

## 4. Comparación con la base de Gwen actual (v0.1)

1. **La base está escrita para TOP, no para mid.** Las guías (Ninkey, etc.) son de top. Los sitios muestran que en mid la página dominante es **First Strike + Brujería**, que la base no menciona. Conqueror casi no aparece en mid.
2. **Build coincide en lo esencial:** Doran's Ring, Dusk and Dawn → Shadowflame → Rabadon → Void/Zhonya's, Q>E>W. Nuevo para mid: **Lich Bane** como primer ítem alternativo y **Malignance** como 4º/5º, que la base solo trata como "ultra late".
3. **Hechizos:** la base dice Flash+TP (top). En mid, Flash+TP sigue siendo lo más jugado, con Ignite cerca.
4. **Matchups:** `matchups.json` tiene 22 rivales casi todos de top. Solo 4 se cruzan con mid: Yasuo (base "media", sitios ~54.7%: más fácil de lo que dice), Yone (base "media", lolalytics 51.8% y Δ2 −3.6: algo más difícil), Galio (base "molesto", sitios 50–53.5%: coincide), Vladimir (base "media", 53.3%: coincide). Faltan todos los magos/asesinos de mid: LeBlanc, Xerath, Talon, Akali, Lissandra, Ahri, Syndra, Viktor, etc.

## 5. Siguientes pasos sugeridos
- Correr `analizar_matchups.py` filtrando `teamPosition == MIDDLE` en los datos de Challenger/GM para tener estas mismas cifras desde la API oficial.
- Buscar guías de Gwen **mid** (no top) para la base cualitativa, sobre todo vs LeBlanc, Xerath, Talon, Akali y Lissandra.
