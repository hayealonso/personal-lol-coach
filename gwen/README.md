# Gwen — base de conocimiento para el coach (v0.1, parche 26.23)

- `base_conocimiento_gwen.md`: guía completa en español (runas, hechizos, build, combos, W, línea, mid/late, matchups), con fuente y minuto en cada regla.
- `tips.json`: consejos atómicos `{fase, consejo, por_que, fuentes[{id,t}]}` para que el modelo los recupere por situación.
- `matchups.json`: un objeto por rival con runas, hechizos, ítems y cómo jugarlo; `stats.*` vacío, para rellenar con datos de Challenger/GM (API oficial de Riot).
- `fuentes.json` y `fuentes/*.md`: notas con marca de tiempo de cada video, leídas en el panel oficial "Mostrar transcripción" de YouTube. Son paráfrasis en español, no copias literales: así se pueden subir a un repo público sin reproducir el contenido de los creadores.

Fuentes: Ninkey (Rank 1 Gwen NA), Sol1XD (Challenger OTP Gwen EUW), Maurogarih (coach de LEC) coacheando a Sol1XD, y SrSolii.
