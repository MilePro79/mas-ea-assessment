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

## 2026-11-30 00:05 – Etappe E0: erster LLM-Aufruf (Eintrag durch Projekt-Chat)
**Etappe:** E0
**Was:** Pakete `agent-framework-gemini` (1.0.0b261112, Beta) und `python-dotenv` mit uv installiert (`pyproject.toml`, `uv.lock`); `list_models.py` (listet verfügbare Gemini-Flash-Modelle) und `hello_llm.py` (erster Aufruf über `Agent` + `GeminiChatClient`, Timeout 60 s, Fehler lesbar) angelegt; `.env` mit `GOOGLE_API_KEY` und `GOOGLE_MODEL` (nicht versioniert).
**Warum:** Abschluss Etappe E0 «Hello World» des Model Development Guide.
**Entscheide:** D10 Gemini Free Tier; D18/D19 Entwicklungsmodell `gemini-3.5-flash` (`gemini-3.8-flash` lieferte 503); Variable `GOOGLE_API_KEY` statt `GEMINI_API_KEY` (installierte Paketversion).
**Ergebnis / Test:** `uv run hello_llm.py` → Antwort nach 4,2 s; Tokens 27 Input, 312 Reasoning, 18 Output.
**Offen:** Commit und Push; Reasoning Effort konfigurieren; Wiederholung bei 503 einbauen (E4); Modellversion aus der API-Antwort protokollieren (E2).
