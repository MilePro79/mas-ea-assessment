# Entwicklungsjournal – mas-ea-assessment

Laufendes Journal der Code-Entwicklung. Wird von Claude Code (VS Code) nach jeder abgeschlossenen Aufgabe ergänzt und im Projekt-Chat gelesen. Nur anhängen. Format: siehe `CLAUDE.md`, Abschnitt 4.

---

## 2026-11-29 22:45 – Etappe E0: Umgebung eingerichtet (nachgetragen)
**Etappe:** E0
**Was:** Privates Repository `MilePro79/mas-ea-assessment` angelegt und nach `C:\Users\proda\dev\mas-ea-assessment` geklont; Python 3.12.16 mit uv (`pyproject.toml`, `.python-version`, `uv.lock`); `hello.py`; `.gitignore` um `data/`, `results/`, `mlruns/`, `mlflow.db`, `.env` ergänzt; VS Code auf `.venv` gestellt; Claude Code installiert (Modus «Manual»); `CLAUDE.md` und dieses Journal angelegt.
**Warum:** Etappe E0 «Hello World» des Model Development Guide.
**Entscheide:** D13 VS Code (statt PyCharm), D14 nicht versionierte Ordner, D15 Claude Code im Modus «Manual»; Git-Identität nur für dieses Repository mit anonymer GitHub-Adresse.
**Ergebnis / Test:** `uv run hello.py` → «Hallo Welt – MAS EA Assessment», Python 3.12.16; Commit 24c15d6 auf GitHub.
**Offen:** Erster LLM-Aufruf über das Microsoft Agent Framework (setzt Entscheid D10 und API-Schlüssel voraus).
