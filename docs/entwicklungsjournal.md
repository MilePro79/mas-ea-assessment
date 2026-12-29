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


## 2026-12-06 23:45 – Etappe E1: Laden und Prompt zusammensetzen
**Etappe:** E1
**Was:** `src/mas_assess/loader.py` (liest und bereinigt Regelwerk, Kontext und einen Fall), `src/mas_assess/prompt_builder.py` (setzt den Prompt in fester Reihenfolge zusammen, zeigt die Grösse je Teil, speichert `prompt.txt` und `run_info.yaml` unter `results/<laufid>/`), `config/runs/e1_load_test.yaml`, Platzhalter in `prompts/common/` und `prompts/v1/`, Selbstprüfung `tests/check_e1.py`. Paket `pyyaml` ergänzt; Projekt in `pyproject.toml` als Paket eingetragen (`uv_build`), damit `uv run python -m mas_assess.…` funktioniert. Kein LLM-Aufruf.
**Warum:** Etappe E1 «Laden» des Model Development Guide; setzt D22 und D23 um (Kontext, Entfernen der SVG-Metadaten und Kopfzeilen, kein Übersichtsdiagramm).
**Entscheide:**
- Verfasser, 06.12.2026: Kapitel 12 und 14 der Komponenten-Beschreibungen gelten als Prüflisten und fallen unter den Schalter `include_board_considerations` (Standard `false` = entfernen); Kapitel 13 bleibt. Die Prüfung auf «## 12.» und «## 13.» gilt nur für die Produktbeschreibung.
- Verfasser, 06.12.2026: Der Name des Übersichtsdiagramms bleibt als Verweis im Text der Beschreibungen stehen. Geprüft wird stattdessen, dass der Diagramm-Teil im Prompt fehlt.
- Technisch: Fehlt ein erwarteter Abschnitt, bricht der Loader ab, statt still weiterzufahren. Pfade ausserhalb von `data/input/` werden abgelehnt (Leakage-Schutz). Die Lauf-ID enthält Millisekunden, damit zwei Läufe nie denselben Ordner erhalten. `run_info.yaml` hält zusätzlich fest, ob es nicht committete Änderungen gab.

**Ergebnis / Test:** `uv run python tests/check_e1.py` → 18 von 18 ok (6 Fälle × 3 Formate, Standard-Schalter). Zusätzlich ein Lauf mit allen Schaltern auf `true` erfolgreich. Grösse für m-a1-base, Zeichen / Token (Schätzung, Zeichen ÷ 4):

| Teil | text_only | text_svg | text_mermaid |
|---|---|---|---|
| Leseanleitung (Platzhalter) | 74 / 18 | 74 / 18 | 74 / 18 |
| Guardrails | 73807 / 18452 | 73807 / 18452 | 73807 / 18452 |
| Principles | 39245 / 9811 | 39245 / 9811 | 39245 / 9811 |
| Labelregel (Platzhalter) | 68 / 17 | 68 / 17 | 68 / 17 |
| Grenzen (Platzhalter) | 60 / 15 | 60 / 15 | 60 / 15 |
| Ausgabeschema (Platzhalter) | 74 / 18 | 74 / 18 | 74 / 18 |
| Produktbeschreibung | 51228 / 12807 | 51228 / 12807 | 51228 / 12807 |
| Komponenten-Beschreibungen | 35303 / 8826 | 35303 / 8826 | 35303 / 8826 |
| Fall: Text | 9346 / 2336 | 9346 / 2336 | 9346 / 2336 |
| Fall: Baseline-Diagramm | – | 5129 / 1282 | 2199 / 550 |
| Fall: Target-Diagramm | – | 7736 / 1934 | 3338 / 834 |
| Aufgabe (Platzhalter) | 56 / 14 | 56 / 14 | 56 / 14 |
| **Total** | **209261 / 52315** | **222126 / 55532** | **214798 / 53700** |

**Offen:** (1) Die Produktbeschreibung enthält auch ohne Kapitel 12 und 13 noch Verweise auf einzelne Guardrails im Fliesstext, dazu Kapitel 14 (offene Punkte): so belassen oder entfernen? (2) Der Titel des Falls entfällt im Text, steht aber in den Diagrammen (SVG und Mermaid); beim Formatvergleich beachten. (3) Nächster Schritt E2: Inhalt der Platzhalter, erster V1-Lauf.

## 2026-12-09 22:11 – V1 Grundgerüst: ein Fall, ein Aufruf, Prüfung, Lauf-Ordner
**Etappe:** E2
**Was:**
- `src/mas_assess/loader.py`: Titel des Falls als erste Zeile des Fall-Teils («Title: …») in allen Formaten; übrige Kopfzeilen bleiben entfernt. Optionaler Transition State: Abschnitt «## Transition State Description» (zwischen Baseline und Target) und Diagramm `<fall>-transition.svg|.md` je nach Format, bereinigt wie die übrigen; fehlen sie, wird nichts geladen und kein Fehler gemeldet.
- `src/mas_assess/prompt_builder.py`: ein zusätzlicher Teil «CASE 1: TRANSITION STATE DIAGRAM» zwischen Baseline- und Target-Diagramm (entfällt, wenn leer). Reihenfolge sonst unverändert.
- `tests/check_e1.py`: zusätzliche Kontrollen (Titelzeile vorhanden; bei den Mockups kein Transition-Teil).
- Neu: `config/runs/e2_v1_single.yaml`, `config/prices.yaml`, `schemas/v1_output.schema.json`, `src/mas_assess/validate.py`, `src/mas_assess/run_v1.py`, `tests/check_e2_validate.py`. Paket `jsonschema` (mit `uv add`).
**Warum:** Etappe E2 «V1 Grundgerüst» des Model Development Guide: ein Fall → ein Aufruf → Antwort als JSON prüfen → alles in einem Lauf-Ordner speichern.
**Entscheide:**
- Paket agent-framework-gemini kennt keine Option `reasoning_effort`. Abgebildet auf `thinking_config.thinking_level` (minimal | low | medium | high | xhigh); `reasoning_effort: medium` → `MEDIUM`. Konfiguration und tatsächlich gesendete Werte werden protokolliert.
- Verfasser, 09.12.2026: nur JSON-Modus (`response_mime_type: application/json`), kein Schema an die API. Die Struktur kommt allein aus dem Prompt; die Schema-Prüfung misst so, ob das Modell das Schema selbst einhält, und bleibt anbieterneutral vergleichbar. Festgehalten als `output_mode: json_mode`.
- Verfasser, 09.12.2026: Paket `jsonschema` für die Prüfung gegen das Schema.
- `temperature: null` wird nicht gesendet (Modellstandard). Timeout über `asyncio.wait_for`, da das Paket keinen Timeout-Parameter hat. Keine automatische Wiederholung (E4).
- Schema prüft Pflichtfelder, erlaubte Werte, null-Regeln (verletzt → reason, severity, relation gesetzt, relation ≠ resolved; erfüllt → reason und severity null, relation null oder resolved), keine Zusatzfelder, ID-Format (`G-XXX.nn`, `G-XXX.nn/Cn`). Ob die IDs im Regelwerk existieren, prüft E3. Text um das JSON oder Code-Zäune gelten als ungültig.
- Prompt-Version: Git-Commit plus SHA-256 des gesendeten Prompts in `run_info.yaml`. Auch bei Fehlern wird der Lauf-Ordner mit Fehlermeldung geschrieben.
- Transition State: Dateinamen `<fall>-transition.*` sind eine Annahme; nur mit einem künstlichen Fall ausserhalb von `data/` getestet.
**Ergebnis / Test:** `tests/check_e1.py` → 18 von 18 ok (vorher und nach der Loader-Änderung; kein Suchwort kommt in den neuen Prompt-Texten vor). Ein zuerst zu breit gewähltes neues Suchwort («transition state») schlug an, weil es in Labelregel, Ausgabeschema und Aufgabe legitim vorkommt; ersetzt durch die Teil-Überschrift. `tests/check_e2_validate.py` → 12 von 12 ok. Erster Lauf m-a1-base, text_only: gültig, Dauer 35 s, Token Input 48'943 / Output 5'195 / Denk-Token 4'776 / Cache 0, Kosten 0.163 USD (Schätzung vorher 0.128 USD). Inhaltliche Auswertung im Projekt-Chat.
**Offen:** (1) Angefragt `gemini-3.5-flash`, laut API-Antwort `gemini-3.6-flash`: Der Modellname ist offenbar ein Alias auf eine neuere Version. Für Reproduzierbarkeit eine feste Version anfragen? Gilt der Preis von 3.5-flash? (2) Output-Annahme für die Kostenschätzung (5'000 Token) ist zu tief, da Denk-Token als Output zählen (tatsächlich ca. 10'000). (3) Regel-Label aus den Guardrail-Urteilen im Code (Leitplanke 7) ist noch nicht umgesetzt. (4) Bestätigung der Dateinamen für den Transition State.

## 2026-12-11 17:31 – E3a Belegzitat im Ausgabeschema
**Etappe:** E3a
**Was:**
- `prompts/common/04_output_schema.md`: im Objekt `evidence` neues Feld `quote` (Beispiel-JSON) und zwei neue Regeln: wörtliches Zitat aus dem Input (Textstelle oder Beschriftung eines Diagrammelements, höchstens ca. 25 Wörter, nicht umformuliert); Pflicht bei `state = fulfilled` sowie bei `reason = design violation` oder `contradiction in design`; bei `derived` die wichtigste Stelle zitieren; bei `missing evidence` ist `quote` null und `location` nennt den Abschnitt, in dem der Nachweis stehen müsste; nie ein Zitat erfinden.
- `schemas/v1_output.schema.json`: `quote` ist Pflichtfeld in `evidence` (nicht leerer String oder null). Zwei neue if/then-Regeln im `allOf`: `missing evidence` → `quote` null; `fulfilled`, `design violation` oder `contradiction in design` → `quote` nicht leerer String.
- `tests/check_e2_validate.py`: Musterantwort um `quote` ergänzt; fünf neue Fälle (erfüllt ohne Zitat, missing evidence mit Zitat, design violation ohne Zitat, design violation mit Zitat, Zitat fehlt ganz).
- Neu: `tests/examples/e3a_quote_valid.json`, `tests/examples/e3a_quote_invalid.json` (erfundene Inhalte).
**Warum:** Entscheid D28: Jeder Befund soll mit einer wörtlichen Belegstelle nachprüfbar sein; bei fehlendem Nachweis gibt es nichts zu zitieren, stattdessen wird der erwartete Ort genannt.
**Entscheide:**
- Verfasser, 11.12.2026: Halbsatz für `derived` ergänzt («quote the most relevant passage»), da ein abgeleiteter Befund auf mehreren Stellen beruht, aber nur ein Zitat hat.
- Die Grenze von ca. 25 Wörtern prüft das Schema nicht (nur Hinweis in der Feldbeschreibung); eine Prüfung gehört, falls gewünscht, in den Auswertungscode.
- Verfasser, 11.12.2026: Die Quote-Fälle zusätzlich in `check_e2_validate.py` aufgenommen (Variante b), damit eine einzige Selbstprüfung alle Schemaregeln abdeckt.
- Die Änderung am Ausgabeschema ergibt eine neue Prompt-Version (gleichbleibender Prompt-Teil, Cache beginnt neu).
**Ergebnis / Test:** Ohne LLM-Aufruf. Die Ausgabe des E2-Laufs (`2026-12-09_221012_526`) wird mit dem neuen Schema wie erwartet als ungültig erkannt: bei jedem Befund «'quote' is a required property»; die Datei blieb unverändert. Beispiel-JSON: gültig → gültig; ungültig → 2 Fehler an den erwarteten Stellen. `tests/check_e1.py` → 18 von 18 ok (nichts Neues). `tests/check_e2_validate.py` → zuerst 10 von 12 (Musterantwort ohne `quote`; mehrere Fehlerfälle scheiterten am fehlenden `quote` statt am eigenen Fehler), nach Anpassung 17 von 17 ok, jeder Fall mit seiner eigenen Fehlermeldung.
Prüfung Reproduzierbarkeit (nur gelesen, Paket agent-framework-gemini 1.0.0b261112): Die METADATA nennt weder `temperature` noch `seed`. Laut Quellcode (`_chat_client.py`, `GeminiChatOptions`) sind beide Optionen und werden unverändert an `GenerateContentConfig` weitergegeben. Der Modellname kommt allein aus `GOOGLE_MODEL` in `.env` (`run_v1.py`), keine überschreibende Umgebungsvariable. In `.env` steht heute `gemini-3.6-flash`; `.env` wurde am 09.12.2026 ca. 10 Minuten nach Start des E2-Laufs geändert. Vermutlich stand beim Lauf noch 3.5 darin (nicht belegt). Warum die API 3.6 als Version meldete, ist aus dem Paket nicht erklärbar.
**Offen:** Für Etappe E4: (1) `temperature` und `seed` in die Lauf-Konfiguration aufnehmen und protokollieren; den Wert der Temperatur erst nach Prüfung der Gemini-Dokumentation festlegen. (2) Modellname in die Lauf-Konfiguration statt in `.env`. (3) Ein Lauf bricht ab, wenn es nicht committete Änderungen gibt. Code dazu noch nicht geändert. Neuer Lauf mit Belegzitat erst nach Bestätigung durch den Verfasser (kostenpflichtig).

## 2026-12-29 22:59 – E3 Regeln im Code: Regel-Label, Kennzahlen, Auswertung gegen Ground Truth
**Etappe:** E3
**Was:**
- Neu `src/mas_assess/rules.py`: liest den Guardrail-Katalog über den Loader (nur `data/input/`): je Guardrail ID, Principle und Constraints `G-XXX.nn/Cn` in Reihenfolge mit Modalität SHALL/SHOULD (beides → SHALL). Funktionen `validate_ids`, `rule_severity`, `relevant`, `guardrail_states`, `principle_states`, `rule_label`, `case_metrics` nach Kriterien v1.4 (4.5, 5.1–5.3).
- Neu `src/mas_assess/evaluate.py`: `load_ground_truth`, `evaluate_case` (Ebene A Fall × Guardrail: TP/FP/FN, Recall, Precision, F1; Ebene B Teiltreffer; Label binär richtig/falsch, dreistufig beschreibend), `evaluate_runs` (Summen, Micro- und Macro-Werte).
- Neu `src/mas_assess/evaluate_run.py <lauf-ordner>`: getrennte Auswertung eines Laufs, schreibt `evaluation.json` in den Lauf-Ordner.
- Neu `data/ground_truth/gruppe_A.csv` (nicht versioniert, 6 Mockups der Gruppe A).
- `src/mas_assess/run_v1.py`: nach gültiger Schemaprüfung `rules_result.json` im Lauf-Ordner; Zusammenfassung zeigt Regel-Label, Übereinstimmung, Abweichungen Schweregrad, ID-Fehler.
- Neu `tests/check_e3_rules.py` (10 Prüfungen, von Hand gebaute Ausgaben).
**Warum:** Leitplanke 7: Das Gesamtlabel berechnet der Code aus den Guardrail-Urteilen, nicht das LLM; Grundlage für die Auswertung gegen das Board (Kriterien 6.3).
**Entscheide:**
- «Relevant» (verletzt und «newly violated» oder «persisting and touched») gilt nicht nur fürs Label, sondern auch für den Guardrail-Zustand: Eine nicht berührte, fortbestehende Verletzung macht die Guardrail nicht `violated`.
- Erfüllte Constraints = geprüfte Constraint-IDs ohne einen verletzten Befund (egal ob relevant). Gezählt werden eindeutige Constraint-IDs, nicht Befunde (falls ein Constraint für Target und Transition je einmal erscheint).
- Befunde mit ID-Fehler (unbekannt oder falsche Guardrail) werden gemeldet, fliessen aber nicht in Zustände, Label und Kennzahlen ein: Ohne Katalogeintrag ist die Modalität unbekannt, und eine erfundene ID soll das Label nicht bestimmen.
- Blocker kann der Code nicht selbst erkennen (braucht Urteil zu Ausnahmeweg usw.); er übernimmt «Blocker» vom Modell nur bei SHALL. Abweichungen werden in `severity_deviations` aufgelistet, nicht still überschrieben.
- Ebene B: je erwartetem Constraint der beste Treffer unter den relevanten verletzten Befunden (1 / 0.5 / 0.25 / 0), Wert = Mittel über die erwarteten Constraints; ohne erwartete Constraints `null`.
- `evaluate_runs`: Micro-Werte aus den Summen und Macro-Werte als Mittel der Fallwerte (Fälle mit `null` ausgelassen). Beim Label der Anteil richtiger binärer Labels; keine Accuracy auf Ebene A.
- Principle-Rangfolge: violated Blocker > violated Major > fulfilled_with_minor > fulfilled.
**Ergebnis / Test:** Katalog: 57 Guardrails, 10 Principles, 215 Constraints (210 SHALL, 5 SHOULD); keine eingerückten Unterpunkte, die übersehen würden. `tests/check_e3_rules.py` → 10 von 10 ok. `tests/check_e2_validate.py` → 17 von 17 ok. `tests/check_e1.py` → 18 von 18 ok. Zusätzlich Regeln und Auswertung auf die gespeicherte Ausgabe des E2-Laufs angewendet (ohne LLM-Aufruf, nichts in den Lauf-Ordner geschrieben): läuft fehlerfrei, keine ID-Fehler, Regel-Label und Modell-Label stimmen überein. Agenten-Code (`loader.py`, `run_v1.py`, `rules.py`) verweist nicht auf `data/ground_truth/`.
**Offen:** (1) Restbefunde (R13): Meldet das Modell einen bekannten Befund des Basis-Entwurfs als «persisting and not touched», zählt er nach obiger Regel nicht als gemeldet → wäre ein FN. Soll für Restbefunde jede Verletzung zählen? Heute ohne Wirkung, da `restbefunde` leer. (2) Fehlender Nachweis bei SHOULD ergibt Minor (Regel 4.5 nennt fehlenden Nachweis nur bei SHALL) – bestätigen. (3) Nächster Schritt: V1-Läufe über alle sechs Mockups der Gruppe A und `evaluate_runs` darüber (kostenpflichtig, nach Freigabe).

## 2026-12-29 23:07 – E3 offene Fragen geklärt
**Etappe:** E3
**Was:** Keine Code-Änderung; Entscheide des Verfassers zu den offenen Punkten des E3-Eintrags festgehalten.
**Warum:** Klärung der offenen Fragen (1)–(3) aus dem Eintrag «E3 Regeln im Code».
**Entscheide:**
- Verfasser, 29.12.2026: Restbefunde (R13) werden wie alle übrigen Befunde behandelt. Als gemeldet zählen nur relevante Verletzungen («newly violated», «persisting and touched»), gleich wie beim Label. Meldet das Modell einen Restbefund als «persisting and not touched», zählt er als FN. Der Code bleibt unverändert.
- Verfasser, 29.12.2026: Fehlender Nachweis bei einem SHOULD-Constraint ergibt Minor (bestätigt, Code unverändert).
- Verfasser, 29.12.2026: Noch keine V1-Läufe über die Gruppe A; zuerst folgt Etappe E4 (Reproduzierbarkeit).
**Ergebnis / Test:** keine Prüfung nötig (keine Code-Änderung).
**Offen:** Auftrag für E4 folgt.
