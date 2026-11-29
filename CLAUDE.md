# CLAUDE.md – Anweisungen für Claude Code in diesem Repository

Masterarbeit MAS Data Science, ZHAW: **Agentic Enterprise Architecture Assessment with Large Language Models**. Abgabe 31. Januar 2027.
Ein LLM-System bewertet Architekturentwürfe gegen Enterprise Architecture Principles und Guardrails; verglichen wird mit den echten Entscheiden eines Architecture Boards. **Beurteilt wird der Bericht, nicht der Code.**

## 1. Zusammenarbeit

- Der Verfasser ist Enterprise Architect, **kein Entwickler**. Erkläre jeden Schritt kurz und verständlich, bevor du ihn ausführst. Einfacher, gut lesbarer Code geht vor eleganter Code.
- **Ein Schritt nach dem anderen.** Nach jedem Schritt: was erledigt ist, woran man es erkennt, was als Nächstes kommt.
- Kommunikation auf **Deutsch, Schweizer Schreibweise** (ss statt ß). Code, Variablennamen und Code-Kommentare auf Englisch.
- Pakete nur mit **`uv add`** installieren, nie mit `pip`. Vorher fragen.
- **Nie ohne Rückfrage committen oder pushen.** Commit-Nachrichten auf Deutsch, aussagekräftig: was geändert wurde und warum.
- Widerspricht eine Anweisung einem früheren Entscheid (siehe Abschnitt 6), weise zuerst darauf hin.

## 2. Feste Leitplanken (nicht verhandelbar)

1. **Vertraulichkeit:** Keine Namen von Arbeitgeber, Kunden oder Personen in Code, Prompts, Kommentaren, Commit-Nachrichten oder im Journal.
2. **Nicht versioniert:** `data/` (Artefakte, Ground Truth), `results/` (Rohausgaben der Läufe), `.env` (API-Schlüssel), `mlruns/`, `mlflow.db`. Nie Auszüge daraus in versionierte Dateien kopieren.
3. **Leakage-Schutz:** Pipeline-Code (Agenten) liest nur `data/input/`. Nur Auswertungscode und Notebooks dürfen `data/ground_truth/` lesen.
4. **Kein RAG:** keine Embeddings, keine Vektordatenbank, kein Retrieval. Regelwerk und Fall werden deterministisch aus Dateien in den Prompt geladen.
5. **Reproduzierbarkeit:** Jeder Lauf startet über eine Konfigurationsdatei (`config/runs/*.yaml`) und protokolliert Modell, Modellversion, Temperatur, Reasoning Effort, Prompt-Version, Git-Commit, Zeitstempel und Tokens.
6. **Prompts** liegen als Dateien in `prompts/`, nie fest im Code. Reihenfolge im Prompt: zuerst Gleichbleibendes (Leseanleitung, Regelwerk, Labelregel, Grenzen, Ausgabeschema, Fall), zuletzt Wechselndes (Aufgabe, Diskussionsverlauf) – wegen Prompt Caching.
7. **Gesamtlabel im Code:** Das Regel-Label (Approval / Conditional Approval / Rejected) berechnet der Code aus den Guardrail-Urteilen; das Label des Modells wird zusätzlich gespeichert.
8. **Echte Board-Fälle** nie über kostenlose Modelle schicken, deren Anbieter Eingaben zur Produktverbesserung nutzt.
9. **API-Schlüssel** nur in `.env`. Keine Umgebungsvariable `ANTHROPIC_API_KEY` global setzen (sonst rechnet Claude Code über die API ab).

## 3. Technischer Rahmen

- Python 3.12 (gepinnt), Pakete mit `uv` (`pyproject.toml`, `uv.lock`), Ausführen mit `uv run …`
- Agent-Framework: **Microsoft Agent Framework** (Python)
- Entwicklung in **VS Code**, Auswertung in Jupyter Notebooks in VS Code
- Varianten: **V1** Single Agent; **V2** Lead Architect + 7 Rollenagenten, parallel und unabhängig; **V3** moderierte Diskussion auf den gespeicherten V2-Ergebnissen
- Aktuelle Etappe und Plan: siehe Model Development Guide (Abschnitt 6)

## 4. Entwicklungsjournal – Pflicht

Nach **jeder abgeschlossenen Aufgabe** (vor dem Commit) ergänzt du `docs/entwicklungsjournal.md` am Ende um einen Eintrag:

```markdown
## JJJJ-MM-TT HH:MM – <Kurztitel>
**Etappe:** E0 | E1 | …
**Was:** <was gebaut oder geändert wurde, Dateien>
**Warum:** <Zweck, Bezug zu Entscheid oder Etappe>
**Entscheide:** <technische Entscheide dieser Aufgabe, mit Begründung> | keine
**Ergebnis / Test:** <wie geprüft, Ausgabe in Kurzform>
**Offen:** <offene Fragen, nächster Schritt> | –
```

Nur anhängen, nie bestehende Einträge ändern. Keine Daten aus `data/` oder `results/` ins Journal.
Das Journal ist die Brücke zum Projekt-Chat, in dem Methodik und Bericht geführt werden: Dort werden Journal und Git-Historie gelesen und ins Berichtsprotokoll übernommen.

## 5. Ordnerstruktur (Zielbild)

```
config/runs/        Lauf-Konfigurationen (YAML)
prompts/common/     identisch in allen Varianten
prompts/v1|v2|v3/   variantenspezifisch
src/mas_assess/     Python-Code der Pipeline
notebooks/          Auswertung (Ausgaben vor dem Commit entfernen)
tests/
docs/               Entwicklungsjournal
data/               NICHT versioniert (input/, ground_truth/)
results/            NICHT versioniert (Rohausgaben je Lauf)
```

## 6. Massgebliche Dokumente (ausserhalb des Repositorys)

- Model Development Guide: `C:\Users\proda\Documents\MAS DS\Development\Model_development_guide.md` (Leitplanken, Etappen E0–E10, Entscheidungslog)
- Bewertungskriterien: `C:\Users\proda\Documents\MAS DS\Repos\arch assessment criteria\eal_assessment_criterias_v<x.y>.md` (höchste Version)
- Model Design: `C:\Users\proda\Documents\MAS DS\Repos\model design\mas_model_design_v<x.y>.md`

Bei Widerspruch gelten diese Dokumente; frag den Verfasser, bevor du davon abweichst.
