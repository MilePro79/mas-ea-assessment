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

## 2026-12-29 23:20 – E4 Reproduzierbarkeit und Robustheit
**Etappe:** E4
**Was:**
- Neu `src/mas_assess/llm_client.py`: `make_client(config)` wählt den Client nach `provider` (nur `gemini`; sonst Fehlermeldung). Der Gemini-Aufruf (bisher in `run_v1.py`) liefert eine einheitliche Antwort (Text, gemeldete Modellversion, Response-ID, Finish Reason, Tokens). Prüft, ob der Client `temperature` und `seed` weitergeben kann.
- Neu `src/mas_assess/repro.py`: Code-Stand (Commit, Branch, `dirty`, geänderte Dateien in `src/`, `prompts/`, `schemas/`, `config/`, inkl. neuer Dateien), SHA-256 von Text und Dateien, Paketversionen.
- `src/mas_assess/run_v1.py` neu aufgebaut: Konfiguration prüfen und Standardwerte ergänzen (`provider` gemini, `temperature` 0, `seed` 42, `repetitions` 1, `max_retries` 2; `null` abgelehnt); `model` aus der Konfiguration, `GOOGLE_MODEL` nur noch als Ersatz mit Warnung; Abbruch bei nicht committeten Änderungen, Option `--allow-dirty`; eine Kostenabfrage für alle Wiederholungen; je Wiederholung Ordner `rep_nn/` mit `raw_response.txt`, `validation.txt`, `output.json`, `rules_result.json`, `run_info.yaml`; Neuversuche mit Wartezeit 5 s / 15 s; `summary.json` im Lauf-Ordner. `prompt.txt` einmal im Lauf-Ordner (gleich für alle Wiederholungen).
- `src/mas_assess/loader.py`: `input_files(config)` listet die gelesenen Eingabedateien (gleiche Schalter wie beim Laden). `src/mas_assess/prompt_builder.py`: Prompt-Dateien als Konstanten (`PROMPT_FILES`), Inhalt des Prompts unverändert.
- Neu `config/runs/e4_v1_repro.yaml` (m-a1-base, text_only, `gemini-3.6-flash`, 3 Wiederholungen), neu `tests/check_e4_repro.py` (8 Prüfungen mit Ersatz-Client, ohne Netz).
**Warum:** Vorgabe des Betreuers (gleiche Anfrage mit gleichem Fall → gleiches Resultat, nachvollziehbar) und Befunde aus E2 (Temperatur nicht gesendet, Modell-Alias 3.5 → 3.6), offene Punkte aus E0 (Wiederholung bei 503) und E3a.
**Entscheide:**
- Neuversuch nur bei API-Fehler, Zeitüberschreitung oder ungültigem JSON. Gültiges JSON, das das Schema verletzt, wird **nicht** wiederholt: Ob das Modell das Schema einhält, ist Teil der Messung (Entscheid 09.12.2026, `json_mode`). Status je Wiederholung: `valid`, `invalid` (Schemafehler) oder `failed` (alle Versuche gescheitert).
- Rohantworten gescheiterter Versuche mit ungültigem JSON bleiben als `attempt_<n>_raw_response.txt` erhalten. Tokens und Kosten sind die Summe über alle Versuche (jeder Versuch wird verrechnet); je Versuch zusätzlich einzeln im Protokoll.
- Stabilität des Labels (`rule_label_agreement`): Anteil der Wiederholungen mit dem häufigsten Regel-Label; Nenner sind alle Wiederholungen, eine fehlgeschlagene oder ungültige Wiederholung zählt also als abweichend.
- Prüfsummen: SHA-256 des vollständigen Prompts, jeder Eingabedatei (Originalbytes vor der Bereinigung) und jeder Prompt-Datei.
- Paket `agent-framework` ist nicht als eigenes Paket installiert; protokolliert werden `agent-framework-core`, `agent-framework-gemini`, `google-genai`.
- Ob der Client `seed` unterstützt, wird vor dem Lauf geprüft (Feld in `GenerateContentConfig` vorhanden: ja). Ob das *Modell* den Seed beachtet, lässt sich nicht vorab prüfen; ein Seed gilt bei LLM-Anbietern in der Regel nur als «best effort» (für Gemini nicht nachgeprüft). Der Probelauf mit 3 Wiederholungen zeigt, wie stabil die Antworten tatsächlich sind.
- Annahme für die Kostenschätzung von 5'000 auf 10'000 Output-Token erhöht (Befund E2: Denk-Token zählen als Output).
- `config/runs/e2_v1_single.yaml` bleibt unverändert (dokumentiert den E2-Lauf); mit dem neuen Code wird sie wegen `temperature: null` abgelehnt.
- Abbruch bei `dirty` prüft nur `src/`, `prompts/`, `schemas/`, `config/`; Änderungen in `tests/` und `docs/` (z. B. dieses Journal) verhindern keinen Lauf.
**Ergebnis / Test:** Ohne LLM-Aufruf. `tests/check_e4_repro.py` → 8 von 8 ok (Lauf-Ordner im temporären Verzeichnis, nicht in `results/`). `check_e1.py` → 18 von 18 ok, `check_e2_validate.py` → 17 von 17 ok, `check_e3_rules.py` → 10 von 10 ok. Kommandozeile: mit nicht committeten Änderungen Abbruch mit Liste der Dateien (Exit-Code 1); E2-Konfiguration → «'temperature: null' ist nicht erlaubt». `GenerateContentConfig` nimmt temperature 0, seed 42, thinking_level MEDIUM an. Prompt m-a1-base text_only: 221'187 Zeichen, ca. 55'297 Token (Schätzung).
**Offen:** (1) Kein Preis für `gemini-3.6-flash` in `config/prices.yaml` → Kosten «unbekannt»; Preis vom Verfasser nachtragen (Quelle, Datum). (2) Wert der Temperatur (0) nach Prüfung der Gemini-Dokumentation bestätigen. (3) Bei einer Zeitüberschreitung bricht nur das Warten ab; ob der Aufruf trotzdem verrechnet wird, ist unbekannt (Tokens fehlen dann). (4) Nächster Schritt: Commit durch den Verfasser, danach echter Probelauf mit `e4_v1_repro.yaml` (3 Wiederholungen, kostenpflichtig, nach Freigabe).

## 2026-12-29 23:40 – E4 Entscheide zu Temperatur, Preis und Zeitüberschreitung
**Etappe:** E4
**Was:**
- `src/mas_assess/run_v1.py`: Standard-Temperatur 1.0 statt 0 (wird weiterhin immer gesendet und protokolliert; Seed 42 bleibt). `actual_cost`: ist der Cache-Lesepreis unbekannt (`null`), werden Cache-Token zum Input-Preis gerechnet; die Kosten sind dann eine Obergrenze, und im Protokoll steht eine Warnung. Bei Zeitüberschreitung steht im Protokoll, dass die Tokens dieses Versuchs unbekannt und nicht in den Kosten enthalten sind.
- `config/runs/e4_v1_repro.yaml`: `temperature: 1.0`.
- `config/prices.yaml`: neuer Eintrag `gemini-3.6-flash` (input 1.50, output 7.50 USD pro 1M Token, `cache_read: null`).
- `tests/check_e4_repro.py`: Prüfungen 9 (Standard-Temperatur 1.0; Vermerk fehlender Tokens bei Zeitüberschreitung) und 10 (unbekannter Cache-Lesepreis → Obergrenze mit Warnung).
**Warum:** Klärung der offenen Punkte (1)–(3) des Eintrags «E4 Reproduzierbarkeit und Robustheit».
**Entscheide:**
- Verfasser, 29.12.2026: Entscheide 1–3 des E4-Eintrags bestätigt (kein Neuversuch bei Schemafehlern; Nenner der Label-Stabilität sind alle Wiederholungen; Output-Annahme 10'000 Token).
- Verfasser, 29.12.2026: Temperatur-Standard 1.0. Google empfiehlt für Gemini 3 ausdrücklich 1.0; Werte unter 1.0 können zu Schleifen oder schlechterer Leistung führen. Der Vergleich 1.0 gegen einen tieferen Wert folgt in der Pilotstudie.
- Verfasser, 29.12.2026: Preis `gemini-3.6-flash` = Standardpreis ab 1.1.2027 (1.50 / 7.50 USD pro 1M Token); Quelle Google Cloud Vertex AI Pricing (Einführungspreis 0.75 / 3.75 bis 31.12.2026), abgerufen am 29.12.2026. Cache-Lesepreis nicht belegt → `null`.
- Hinweis: Die Läufe nutzen die Gemini API (`GOOGLE_API_KEY`), nicht Vertex AI; der Eintrag für 3.5-flash stammt aus der Preisliste der Gemini API. Ob die Preise beider Kanäle gleich sind, ist nicht geprüft.
- Verfasser, 29.12.2026: Paketnamen (`agent-framework-core`, `agent-framework-gemini`, `google-genai`) so in Ordnung; Zeitüberschreitung so in Ordnung, fehlende Tokens im Protokoll vermerken.
**Ergebnis / Test:** Ohne LLM-Aufruf. `tests/check_e4_repro.py` → 10 von 10 ok; `check_e1.py` 18 von 18, `check_e2_validate.py` 17 von 17, `check_e3_rules.py` 10 von 10 ok. Kostenschätzung neu: ca. 0.158 USD je Aufruf, 0.474 USD für 3 Wiederholungen (Input ca. 55'297 Token geschätzt, Output angenommen 10'000 Token).
**Offen:** (1) Preise Gemini API vs. Vertex AI für 3.6-flash abgleichen; Cache-Lesepreis nachtragen, sobald belegt. (2) Commit durch den Verfasser, danach Probelauf mit `e4_v1_repro.yaml` nach Freigabe.

## 2026-12-30 00:05 – E4b Wartezeiten und Zeitgrenze
**Etappe:** E4 (E4b)
**Anlass:** Erster Probelauf mit `e4_v1_repro.yaml` am 29.12.2026, 23.50 Uhr: Wiederholung 1 → Versuch 1 und 2 «503 UNAVAILABLE – model is currently experiencing high demand», Versuch 3 Zeitüberschreitung nach 300 s; Status `failed`. Lauf danach vom Verfasser mit Ctrl+C in Wiederholung 2 abgebrochen, ohne `summary.json`. Die Wartezeiten (5 s, 15 s) waren für Überlastung zu kurz, die Zeitgrenze von 300 s für ca. 55'000 Token Input mit Denkphase unter Last zu knapp.
**Was:**
- `src/mas_assess/run_v1.py`: Fehlerarten je Versuch (`error_type`): `overload` (503 UNAVAILABLE, 429 RESOURCE_EXHAUSTED), `timeout`, `response_error` (ungültiges JSON), `other_error` (übrige API-Fehler). Neuer Konfigurationsblock `retry` mit `overload_waits_s` (Standard [30, 60, 120, 240]) und `other_waits_s` (Standard [5, 15]); jeder Versuch protokolliert zusätzlich `wait_before_seconds`. `max_retries` entfällt; eine Konfiguration mit `max_retries` wird mit Hinweis auf `retry` abgelehnt. Neuer Parameter `pause_between_repetitions_s` (Standard 10). Ctrl+C: die laufende Wiederholung wird mit Status `aborted` gespeichert (eigener `run_info.yaml`, abgebrochener Versuch mit `outcome: aborted`), `summary.json` enthält neu `run_status` (`completed` | `aborted`), `repetitions_started` und `aborted_repetitions`. Ctrl+C vor dem Lauf-Ordner (z. B. bei der Kostenfrage) endet mit kurzer Meldung statt Fehlertext.
- `config/runs/e4_v1_repro.yaml`: `max_retries` ersetzt durch Block `retry`, `pause_between_repetitions_s: 10`, `timeout_seconds: 600`.
- `tests/check_e4_repro.py`: Prüfungen 11–14 neu; Prüfung 5 angepasst (dreimal sonstiger Fehler statt 503, ohne `max_retries`). Der Ersatz-Client kann einen Abbruch (KeyboardInterrupt) simulieren; Wartezeiten werden nur aufgezeichnet, nicht echt gewartet.
**Warum:** Befund des ersten Probelaufs (siehe Anlass); ein Lauf mit mehreren Wiederholungen soll bei vorübergehender Überlastung nicht scheitern und bei Abbruch trotzdem auswertbar bleiben.
**Entscheide:**
- Die beiden Listen werden **getrennt gezählt**: höchstens 4 Neuversuche wegen Überlastung und zusätzlich höchstens 2 wegen anderer Fehler, also höchstens 7 Versuche je Wiederholung. Beispiel Probelauf neu: 503 → 30 s → 503 → 60 s → Zeitüberschreitung → 5 s → nächster Versuch.
- Überlastung wird erkannt am Statuscode (429/503) oder am Statuswort (UNAVAILABLE, RESOURCE_EXHAUSTED) im Fehler oder in einem davon umhüllten Fehler (das Framework verpackt den Gemini-Fehler in eine eigene Ausnahme).
- Fehlt der Block `retry` oder eine der Listen, gelten die Standardwerte; unbekannte Einträge im Block werden abgelehnt (Schutz vor Tippfehlern). Eine leere Liste bedeutet: keine Neuversuche für diese Fehlerart.
- Die Pause gilt vor jeder Wiederholung ausser der ersten, unabhängig vom Ergebnis der vorherigen.
- Bei einem abgebrochenen Lauf ist der Nenner der Label-Stabilität die Zahl der **begonnenen** Wiederholungen (die abgebrochene zählt als abweichend); `repetitions` nennt weiterhin die geplante Zahl.
**Ergebnis / Test:** Ohne LLM-Aufruf. `tests/check_e4_repro.py` → 14 von 14 ok, u. a. (a) zweimal 503, dann gültig → 3 Versuche, Wartezeiten 30 und 60 s; (b) ungültiges JSON → 5 s aus `other_waits_s`; (c) `max_retries` → Fehlermeldung; (d) Abbruch in Wiederholung 2 → `summary.json` mit `run_status: aborted`, Wiederholung 2 `aborted`, Wiederholung 3 nicht begonnen, Pause 10 s aufgezeichnet. `check_e1.py` 18 von 18, `check_e2_validate.py` 17 von 17, `check_e3_rules.py` 10 von 10 ok.
**Offen:** (1) Ob Ctrl+C unter Windows während eines laufenden Gemini-Aufrufs sofort greift, ist nur mit dem Ersatz-Client geprüft; beim nächsten echten Lauf beobachten. (2) Höchstdauer einer Wiederholung im ungünstigsten Fall: höchstens 3 Versuche können in die Zeitgrenze laufen (erster Versuch plus 2 aus `other_waits_s`), also 3 × 600 s plus 470 s Wartezeit plus 4 rasch zurückgewiesene Überlastungs-Versuche, rund 38 Minuten; Verfasser entscheidet, ob das tragbar ist. (3) Commit durch den Verfasser, danach erneuter Probelauf nach Freigabe.

## 2026-12-30 00:09 – E4b offene Fragen geklärt
**Etappe:** E4 (E4b)
**Was:** Keine Code-Änderung. Antworten des Verfassers zu den offenen Fragen aus «E4b Wartezeiten und Zeitgrenze» festgehalten (als eigener Eintrag, da das Journal nur ergänzt wird).
**Warum:** Abschluss der offenen Punkte von E4b vor dem Commit.
**Entscheide:**
- Verfasser, 30.12.2026: Die Wartezeit-Listen werden getrennt gezählt (höchstens 4 Neuversuche wegen Überlastung plus 2 wegen anderer Fehler, höchstens 7 Versuche je Wiederholung). Bestätigt.
- Verfasser, 30.12.2026: Eine Wiederholung darf im ungünstigsten Fall rund 38 Minuten dauern (3 × 600 s Zeitgrenze plus 470 s Wartezeit). Tragbar, bleibt so.
- Verfasser, 30.12.2026: Bei einem abgebrochenen Lauf ist der Nenner der Label-Stabilität die Zahl der begonnenen Wiederholungen; die abgebrochene zählt als abweichend. Bestätigt.
- Verfasser, 30.12.2026: Ctrl+C während eines echten Gemini-Aufrufs wird beim nächsten echten Lauf beobachtet; vorerst keine Änderung.
**Ergebnis / Test:** Keine Prüfung nötig (nur Journal).
**Offen:** Commit durch den Verfasser, danach erneuter Probelauf mit `e4_v1_repro.yaml` nach Freigabe; dabei das Verhalten von Ctrl+C beobachten.

## 2026-12-30 01:05 – E4c Modellwechsel auf gemini-3.8-flash
**Etappe:** E4 (E4c)
**Anlass:** gemini-3.6-flash war am 29./30.12.2026 wiederholt überlastet (503 UNAVAILABLE). gemini-3.8-flash ist allgemein verfügbar (GA). Der Verfügbarkeitstest mit einer Wiederholung liegt im Lauf-Ordner `results/2026-12-30_003959_080` (nicht versioniert).
**Was:**
- `config/runs/e4_v1_repro.yaml`: `model` von `gemini-3.6-flash` auf `gemini-3.8-flash`, Kommentar zum Wechsel ergänzt.
- `config/prices.yaml`: Eintrag `gemini-3.8-flash` mit input 1.50, output 7.50 USD pro 1M Token (Standardpreis ab 01.01.2027; Einführungspreis 0.75 / 3.75 bis 31.12.2026), `cache_read: null`. Quelle: Gemini API, «What's new in Gemini 3.8 Flash» und Preisseite, abgerufen 30.12.2026. Eintrag 3.6-flash bleibt für frühere Läufe erhalten.
- `config/runs/test_model_38.yaml` gelöscht (war nur für den Verfügbarkeitstest, nie versioniert).
**Warum:** Der Reproduzierbarkeitslauf E4 mit drei Wiederholungen braucht ein Modell, das nicht laufend überlastet ist.
**Entscheide:** Modellwechsel auf gemini-3.8-flash (Verfasser, 30.12.2026).
**Ergebnis / Test:** Ohne LLM-Aufruf. `check_e1.py` 18 von 18, `check_e2_validate.py` 17 von 17, `check_e3_rules.py` 10 von 10, `check_e4_repro.py` 14 von 14 ok.
**Offen:** (1) Cache-Lesepreis für 3.8-flash nachtragen, sobald belegt. (2) Commit durch den Verfasser, danach E4-Lauf mit `e4_v1_repro.yaml` nach Freigabe.

## 2026-12-30 10:45 – E5a Werkzeug für die Qualitätsprüfung V1 (Serienlauf und Serienauswertung)
**Etappe:** E5 (E5a)
**Was:**
- `src/mas_assess/run_v1.py`: `run_case` aufgeteilt in `prepare_case` (Prompt bauen, Kosten schätzen, kein Aufruf) und `execute_case` (Lauf-Ordner, Wiederholungen, `summary.json`; fängt Ctrl+C ab). `run_case` ruft beide auf, Verhalten für Einzelläufe unverändert. Neu Konfigurationswert `assumed_output_tokens` (Standard 30'000, statt fester Konstante 10'000); `run_info.yaml` und `summary.json` enthalten neu `cost_estimate` (geschätzte Input-Token, angenommene Output-Token, geschätzte Kosten je Aufruf) und `batch_id`; jede Zeile in `summary.json` neu mit `duration_seconds`.
- Neu `src/mas_assess/run_batch.py`: Serienlauf über alle Kombinationen Fall × Format. Prüft vor dem Start, ob alle Eingabedateien da sind (Beschreibung; je Format Baseline- und Target-Diagramm), baut alle Prompts, zeigt die Liste aller Aufrufe mit geschätzten Kosten und fragt einmal j/n. Je Kombination `execute_case` aus `run_v1` (Wiederholungen, Neuversuche, Prüfsummen, Protokoll). Ablage `results/batch_<zeitstempel>/<fall>__<format>/rep_nn/`, dazu `batch_config.yaml` und `batch_summary.json` (nach jeder Kombination neu geschrieben).
- Neu `src/mas_assess/evaluate_batch.py`: Serienauswertung gegen die Ground Truth mit `evaluate_case`; schreibt `evaluation_batch.json`, `evaluation_batch.csv` (eine Zeile je Fall × Format × Wiederholung) und `evaluation_batch.md` (Deutsch, Tabelle je Format, Kennzahlen); am Bildschirm eine Kurzfassung.
- Neu `config/runs/e5_v1_gruppe_A.yaml` (6 Fälle der Gruppe A × 3 Formate, 1 Wiederholung, sonst wie `e4_v1_repro.yaml`).
- Neu `tests/check_e5_batch.py` (6 Prüfungen a–f, Ersatz-Client, ohne Netz).
- Prompt (`prompt_builder.py`, `prompts/`) nicht geändert.
**Warum:** Etappe E5: V1 an den 6 Mockups der Gruppe A inhaltlich prüfen (eingebauter Fehler gefunden, Label, Fehlalarme, Stabilität, Diagrammformate). Dafür fehlten Serienlauf und Serienauswertung. Kostenschätzung korrigiert, weil der Probelauf vom 30.12.2026 mit gemini-3.8-flash ca. 25'000–29'000 Output-Token inkl. Denk-Token zeigte.
**Entscheide:**
- Logik wiederverwendet statt kopiert: Der Serienlauf ruft `prepare_case` und `execute_case` aus `run_v1` auf; die Einzelläufe nutzen dieselben Funktionen.
- Reihenfolge: Fall für Fall, je Fall alle Formate. Zwischen zwei Kombinationen gilt dieselbe Pause wie zwischen Wiederholungen (`pause_between_repetitions_s`, 10 s); kein eigener Konfigurationswert.
- Ordnername des Serienlaufs `batch_<JJJJ-MM-TT_HHMMSS_mmm>`, damit Serien- und Einzelläufe in `results/` unterscheidbar sind.
- Status je Kombination: `valid` / `invalid` / `failed`, wenn alle Wiederholungen gleich enden; `mixed` bei unterschiedlichem Ergebnis; `aborted` bei Ctrl+C; `not_started` für nicht begonnene Kombinationen. Ein unerwarteter Programmfehler in einer Kombination wird als `failed` mit Fehlertext vermerkt, der Serienlauf geht weiter.
- Fehlende Diagrammdatei: geprüft werden Baseline- und Target-Diagramm je Format; das Transition-Diagramm bleibt optional wie im Loader.
- «Eingebaute Guardrail gefunden» = die Guardrail des eingebauten Fehlers steht unter den gemeldeten Guardrails (Zustand `violated` oder `fulfilled_with_minor`, nur relevante Befunde) – dieselbe Regel wie für TP auf Ebene A. Ausgewiesen nur bei Modalität SHALL; bei SHOULD (m-a1-v05) getrennt als `built_in_should_found`; bei Fällen ohne eingebauten Fehler (m-a1-base) leer. Die Modalität kommt aus der Spalte `modalitaet` der Ground Truth, nicht aus Fallnamen.
- Fehlalarme = FP auf Ebene A (gemeldete Guardrails ohne eingebauten Fehler), mit Liste je Wiederholung.
- «Als berührt geprüfte Guardrails» = Guardrails mit mindestens einem Befund mit bekannter ID (Schlüssel von `guardrail_states`); Constraints = Summe der geprüften Constraint-IDs.
- Kennzahlen je Format nur über die auswertbaren (gültigen) Wiederholungen; die Zahl der nicht auswertbaren wird ausgewiesen. Modell-Label binär zusätzlich zum Regel-Label.
- Stabilität: Anteil gleicher Labels mit allen Wiederholungen als Nenner (wie E4); Jaccard-Index nur über gültige Wiederholungen, Mittel über alle Paare; zwei leere Mengen gelten als gleich (1.0).
- Prüfung (d)/(e) mit erfundener Ground Truth im Test (IDs dynamisch aus dem Katalog), damit keine Inhalte aus `data/ground_truth/` in eine versionierte Datei gelangen. Prüfung (c) simuliert die fehlende Datei, ohne `data/input/` zu ändern; Prüfung (f) benennt `data/ground_truth/` kurz um und stellt ihn im `finally` zurück, zusätzlich wird geprüft, dass `run_batch` den Auswertungscode nicht importiert.
**Ergebnis / Test:** Ohne LLM-Aufruf. `tests/check_e5_batch.py` → 6 von 6 ok: (a) 4 Kombinationen, eine Frage, `batch_summary.json` vollständig; (b) Kombination 2 `failed`, übrige `valid`; (c) fehlendes Target-SVG → Abbruch vor dem ersten Aufruf und vor der Frage; (d) TP/FP/FN 3/1/1, SHALL gefunden 2 von 3, SHOULD getrennt; (e) Jaccard geprüft 0.667, gemeldet 0.167, Label-Anteil 0.667; (f) Lauf ohne Ground-Truth-Ordner ok. `check_e1.py` 18/18, `check_e2_validate.py` 17/17, `check_e3_rules.py` 10/10, `check_e4_repro.py` 14/14 ok. Kommandozeile: Abbruch bei nicht committeten Änderungen (Exit-Code 1). Kostenschätzung erster Serienlauf (Prompts gebaut, kein Aufruf): 18 Aufrufe, Input ca. 55'200–58'500 Token je Aufruf (text_only ca. 55'300, text_mermaid ca. 56'700, text_svg ca. 58'500), Output angenommen 30'000 → ca. 0.31 USD je Aufruf, **ca. 5.58 USD gesamt** (Standardpreis 1.50 / 7.50 USD pro 1M Token).
**Offen:** (1) Schätzung «4 Zeichen je Token» ist für SVG vermutlich zu günstig; nach dem ersten Serienlauf mit den gemeldeten Tokens vergleichen. (2) Preis: gerechnet mit dem Standardpreis ab 01.01.2027; ein Lauf am 30./31.12.2026 kostet zum Einführungspreis etwa die Hälfte. (3) Commit durch den Verfasser, danach Serienlauf `e5_v1_gruppe_A.yaml` nach Freigabe und Auswertung mit `evaluate_batch`.

## 2026-12-30 16:34 – E5b Runde 1 – Belegprüfung
**Etappe:** E5 (E5b, Runde 1)
**Anlass:** Im ersten Durchgang E5 (Serienläufe vom 30.12.2026, nicht versioniert) verpasst V1 zwei eingebaute Verstösse in allen Formaten. In beiden Fällen fehlt im Entwurf ein Nachweis; V1 wertet die Constraints trotzdem als erfüllt, weil es benachbarte oder allgemeine Aussagen als Beleg nimmt, denselben Satz für mehrere Constraints verwendet, abgeleitete Belege («derived») für «fulfilled» genügen lässt und in der Begründung mehr behauptet, als das Zitat sagt.
**Was:**
- `prompts/common/02_label_rule.md`: neuer Abschnitt «4a. Evidence check» direkt nach «4. Missing evidence»; Nummerierung der folgenden Abschnitte unverändert. Sonst keine Änderung am Prompt. Wortlaut:
  ```
  ## 4a. Evidence check
  Before you mark a constraint as "fulfilled", check its evidence:
  1. Required object: the evidence must state the specific object, artefact or
     measure that the constraint requires (for example a named document, test,
     owner or control). Statements about related activities or neighbouring
     topics do not fulfil the constraint.
  2. One check per constraint: check each constraint on its own. If you cite the
     same passage for several constraints, it must cover the specific requirement
     of each of them. A constraint that the passage does not cover is "violated"
     with the reason "missing evidence".
  3. Derived evidence: if a SHALL constraint requires that something exists, is
     documented, defined or tested, derived evidence is not enough to mark it as
     "fulfilled". Without explicit evidence, mark it as "violated" with the
     reason "missing evidence".
  4. Justification: your justification may only state what the cited evidence
     says. If the justification needs facts that are not in the quote, the
     evidence is insufficient.
  ```
- Neu `config/runs/e5_v1_diagramme.yaml`: Kopie von `e5_v1_gruppe_A.yaml` mit `formats: [text_svg, text_mermaid]` (Kommentarkopf und Startbefehl angepasst, sonst identisch).
**Warum:** Etappe E5b: V1 soll fehlende Nachweise als «missing evidence» erkennen statt sie mit Nachbaraussagen zu überbrücken. Die Regel ist bewusst allgemein formuliert und nennt keine Guardrails, Fälle oder Inhalte der Gruppe A (Schutz vor Überanpassung). Die Diagramm-Konfiguration erlaubt einen Serienlauf nur über die beiden Diagrammformate.
**Entscheide:** Wortlaut vom Verfasser vorgegeben, unverändert übernommen. Abschnitt als «4a» eingefügt, damit Verweise auf die Abschnittsnummern 5–8 gültig bleiben.
**Ergebnis / Test:** Ohne LLM-Aufruf. `check_e1.py` 18/18, `check_e2_validate.py` 17/17, `check_e3_rules.py` 10/10, `check_e4_repro.py` 14/14, `check_e5_batch.py` 6/6 ok; keine Prüfung erwartet Prompt-Länge oder Prüfsummen fest, nichts nachgeführt. Prompt-Grösse: Labelregel 3'551 → 4'623 Zeichen (+1'072, ca. +268 Token). Gesamtprompt je Format (6 Fälle, min–max): text_only 222'030–222'346 Zeichen (ca. 55'500–55'600 Token), text_svg 234'895–235'208 (ca. 58'700–58'800), text_mermaid 227'567–227'880 (ca. 56'900–57'000).
**Offen:** (1) `04_output_schema.md`, Feld `type`: «derived» ist dort allgemein erlaubt und für «fulfilled» mit Zitat vorgesehen («If "type" is "derived", quote the most relevant passage»). Kein harter Widerspruch, aber eine Spannung zu Regel 3: Das Schema sagt nicht, dass «derived» bei SHALL-Constraints zu Existenz, Dokumentation, Definition oder Test kein «fulfilled» tragen kann. Entscheid durch den Verfasser, ob das Schema einen Verweis auf 4a erhält (nicht geändert). (2) Commit durch den Verfasser, danach Serienlauf `e5_v1_gruppe_A.yaml` (18 Kombinationen) nach Freigabe.
## 2026-12-30 20:22 – Korrektur Gruppe A G-TRU.01/C3
**Etappe:** E5 (E5b, Runde 2)
**Was:** In allen 6 Beschreibungen der Gruppe A (`data/input/A/m-a1-*/m-a1-*-description.md`, nicht versioniert) je eine Ersetzung: Ein Halbsatz zur privilegierten Administration wird um die geforderte unabhängige Freigabe ergänzt (Wortlaut im Auftrag vom 30.12.2026, hier nicht wiedergegeben). Diagramme und übrige Dateien unverändert.
**Warum:** Entscheid Verfasser 30.12.2026: Korrektur der Mockups zu G-TRU.01/C3; die Fassung in `data/input/` soll der Referenzfassung der Mockup-Erstellung entsprechen.
**Entscheide:** Ersetzung byte-genau (Kodierung und Zeilenenden unverändert), vorher geprüft: Satz je Datei genau einmal.
**Ergebnis / Test:** Byte-Vergleich mit der Referenzfassung ausserhalb des Repositorys (m-a1-base: `run2_2026-12-04`, Varianten: `run1_2026-12-04`): 6 von 6 identisch. `git status` unverändert (Ordner nicht versioniert).
**Offen:** Läufe vor dieser Korrektur (u. a. E5b Runde 1) beruhen auf der alten Fassung und sind mit späteren Läufen nur eingeschränkt vergleichbar.

## 2026-12-30 20:22 – E5b Runde 2 – Vorprüfung und Selbstprüfung
**Etappe:** E5 (E5b, Runde 2)
**Anlass:** In E5b Runde 1 (Serienlauf vom 30.12.2026, nicht versioniert) schwankt die Zahl der geprüften Guardrails stark je Lauf (5 bis 35). Was in Schritt 1 nicht als berührt erkannt wird, wird gar nicht geprüft; ein eingebauter Verstoss blieb so in beiden Diagrammformaten ungeprüft. Zudem umgeht das Modell Regel 4a (derselbe allgemeine Satz für mehrere Constraints, als «explicit» gekennzeichnet).
**Was:**
- `prompts/v1/task.md`: Step 1 um die Vorprüfung aller 57 Guardrails ergänzt (je Guardrail berührt ja/nein mit einzeiligem Grund; im Zweifel berührt; feste Gruppe immer berührt; Step 2 prüft genau die berührten). Neuer Schritt «Step 2b» (Selbstprüfung jedes erfüllten SHALL-Constraints nach 4a, vor dem Verdichten). Wortlaut vom Verfasser vorgegeben.
- `prompts/common/04_output_schema.md`: neues Feld `screening` direkt nach `changes`, Feldregel «exactly one entry for each of the 57 guardrails, in the order of the rule set».
- `prompts/common/02_label_rule.md`, Abschnitt 2: Verweis «(see task, step 1, screening)».
- `schemas/v1_output.schema.json`: `screening` Pflichtfeld; Eintrag mit `guardrail_id` (Format), `touched` (boolesch), `reason` (nicht leer).
- `src/mas_assess/rules.py`: Konstante `FIXED_GROUP` (feste Gruppe aus Abschnitt 2 der Labelregel).
- `src/mas_assess/validate.py`: `screening_errors` (genau so viele Einträge wie Guardrails im Katalog, jede ID genau einmal, keine unbekannte ID) → ungültig. Neu `consistency_warnings`: jede berührte Guardrail und jede der festen Gruppe muss mit allen Constraints in `findings` stehen; jede Guardrail in `findings` muss in `screening` berührt sein. Nur Warnungen, `None` für Antworten ohne `screening`. `validation_report` schreibt die Warnungen mit Liste unter «gültig».
- `src/mas_assess/run_v1.py`: Warnungen in `validation.txt`.
- `src/mas_assess/evaluate_batch.py`: je Fall × Format × Wiederholung `screening_touched`, `built_in_screened`, `built_in_screening_reason`, `consistency_warnings` (CSV, JSON); Kennzahlen je Format; in `evaluation_batch.md` neue Spalten «Vorprüfung: eingebaute Guardrail berührt» (ja/nein mit Grund des Modells), «berührt markiert», «Konsistenz-Warnungen». Ohne `screening` überall «–».
- `config/runs/e5_v1_diagramme.yaml`: `assumed_output_tokens` 30'000 → 45'000.
- Tests: `check_e2_validate.py` (Hilfsfunktion `full_screening` aus dem Katalog, 5 neue Fälle), `check_e4_repro.py` (Beispielantwort um `screening` ergänzt, Datei in `tests/examples/` unverändert), `check_e5_batch.py` (neue Prüfungen g–j).
**Warum:** Etappe E5b: Die Auswahl der zu prüfenden Guardrails soll vollständig und nachvollziehbar sein (jede Guardrail einmal betrachtet, mit Grund), und erfüllte SHALL-Constraints sollen vor dem Label nochmals gegen 4a geprüft werden. Die Prompts nennen keine Guardrails, Fälle oder Inhalte der Gruppe A (Schutz vor Überanpassung).
**Entscheide:**
- Zahl und IDs der Vorprüfung werden im Code gegen den Katalog geprüft, nicht im JSON-Schema (die Zahl 57 hängt am Regelwerk). Die Prüfung läuft nur, wenn das Schema erfüllt ist.
- Die Reihenfolge der Einträge wird nicht geprüft (Prompt verlangt sie, Auftrag nennt sie nicht als Gültigkeitsbedingung).
- Konsistenz ist bewusst keine Gültigkeitsbedingung (Auftrag): so bleibt die Antwort auswertbar und die Abweichung zählbar. Die Auswertung berechnet die Warnungen aus `output.json` neu, damit auch nachträglich ausgewertet werden kann.
- Eine Guardrail der festen Gruppe, die in `screening` nicht als berührt markiert ist, aber in `findings` steht, ergibt eine Warnung (Regel «jede Guardrail in findings muss touched sein» gilt wörtlich).
- Output-Annahme 45'000: Runde 1 lag bei 8'800–38'400 Output-Token inkl. Denk-Token (Mittel ca. 25'700); die sichtbare Ausgabe wächst mit der Zahl der geprüften Guardrails. Dazu kommen 57 Vorprüfungseinträge (ca. 2'000–3'000 Token), voraussichtlich deutlich mehr berührte Guardrails («im Zweifel berührt») und die Selbstprüfung in Step 2b.
**Ergebnis / Test:** Ohne LLM-Aufruf. `check_e1.py` 18/18, `check_e2_validate.py` 22/22, `check_e3_rules.py` 10/10, `check_e4_repro.py` 14/14, `check_e5_batch.py` 10/10 ok: (g) ohne `screening` → ungültig; (h) 56 statt 57 Einträge → ungültig; (i) Guardrail berührt, aber nicht in `findings` → gültig mit Konsistenz-Warnung; (j) Auswertung erkennt «eingebaute Guardrail berührt» ja/nein mit Grund, Ausgabe ohne `screening` → «–». Serienlauf E5b Runde 1 im Speicher neu ausgewertet (ohne Dateien zu schreiben): auswertbar, neue Spalten «–». Prompt-Grösse: task 2'256 → ca. 3'290 Zeichen, Schema +ca. 130, Labelregel +11; Gesamtprompt ca. +1'300 Zeichen (ca. +330 Token): text_svg 59'042–59'120, text_mermaid 57'210–57'288 geschätzte Input-Token. Kostenschätzung `e5_v1_diagramme.yaml` (Prompts gebaut, Frage mit «nein» beantwortet, kein Aufruf): 12 Aufrufe, Output 45'000 → **ca. 5.10 USD** (Standardpreis 1.50 / 7.50 USD pro 1M Token).
**Offen:** (1) Keine Obergrenze für Output-Token in der Konfiguration; bei vielen berührten Guardrails könnte die Antwort am Modell-Limit abgeschnitten werden (ungültiges JSON) – nach dem Lauf `finish_reason` prüfen. (2) Prompt nennt die Zahl 57 fest; ändert sich das Regelwerk, müssen Prompt und Feldregel nachgeführt werden (der Code prüft gegen den Katalog). (3) Offener Punkt aus Runde 1 zum Feld `type` («derived») weiterhin offen. (4) Commit durch den Verfasser, danach Serienlauf `e5_v1_diagramme.yaml` nach Freigabe.

## 2026-12-30 21:32 – E5b Runde 3 – Schweregrad bei fehlendem Nachweis
**Etappe:** E5 (E5b, Runde 3; letzte Runde der Prompt-Verbesserung nach Abbruchregel vom 30.12.2026)
**Anlass:** Im Serienlauf E5b Runde 2 (30.12.2026, nicht versioniert) viele «missing evidence» zu allgemeinen Prozessen, die die Veränderung nicht betrifft. Nach der bisherigen Regel war jeder fehlende Nachweis auf einer berührten Guardrail Major; fehlerfreie Entwürfe wurden dadurch Conditional Approval.
**Was:**
- `prompts/common/04_output_schema.md`: neues Feld `change_id` je Finding direkt nach `relation`, mit Feldregel (Wortlaut vom Verfasser).
- `prompts/common/02_label_rule.md`, Abschnitt 6: Major und Minor neu (Wortlaut vom Verfasser); Blocker, Abschnitte 4 und 4a unverändert.
- `schemas/v1_output.schema.json`: `change_id` Pflichtfeld, Wert `D<n>` oder null.
- `src/mas_assess/rules.py`: `rule_severity` – SHALL verletzt mit «missing evidence» und `change_id` null → Minor; sonst wie bisher. Neue Hilfsfunktion `concerns_change`; neu `missing_evidence_counts` und in `rules_result.json` die Werte `missing_evidence_with_change` / `missing_evidence_without_change`. Docstring auf Kriterien v1.5, Regel 4.5.
- `src/mas_assess/validate.py`: `change_id_errors` (angegebener Wert muss als `id` in `changes` stehen, sonst ungültig); `change_id_warnings` (Verstoss im Design oder Widerspruch ohne `change_id` → Warnung); `validation_report` mit eigenem Warnungsblock «Bezug zur Veränderung (change_id)».
- `src/mas_assess/run_v1.py`: diese Warnungen in `validation.txt`.
- `src/mas_assess/evaluate_batch.py`: je Fall × Format × Wiederholung Zahl der fehlenden Nachweise mit und ohne `change_id` (CSV, JSON), Summen je Format, Spalte «fehlende Nachweise ohne Bezug zur Veränderung» («n von m») in `evaluation_batch.md`; ohne `change_id` überall «–».
- Tests: Beispielausgaben (`tests/examples/e3a_quote_*.json`, `check_e2_validate.py`, `check_e3_rules.py`, `check_e5_batch.py`) um `change_id` ergänzt; `check_e2_validate.py` 4 neue Fälle; neu `tests/check_e5b_severity.py` (Prüfungen a–e).
**Warum:** Entscheid des Verfassers vom 30.12.2026 (Kriterien v1.5, 4.5): Ein fehlender Nachweis ist nur Major, wenn er etwas betrifft, das die Veränderung einführt oder ändert; sonst Minor (gemeldet, ohne Einfluss auf das Label). Verstösse im Design und Widersprüche bleiben unverändert. Der Prompt nennt keine Guardrails oder Fälle der Gruppe A.
**Entscheide:**
- Alte Ausgaben ohne Feld `change_id` (vor Runde 3): fehlender Nachweis bleibt Major wie bisher; Zählung «–». Erkannt wird «alt», sobald ein Finding das Feld nicht hat. Neue Ausgaben ohne Feld sind ungültig (Schema).
- Die Prüfung «`change_id` in `changes`» läuft im Code nach dem Schema (wie die Vorprüfung), nicht im JSON-Schema.
- Die change_id-Warnungen sind getrennt von den Konsistenz-Warnungen der Vorprüfung, damit deren Zählung in der Auswertung (Runde 2) unverändert bleibt.
- Nicht geprüft (Auftrag nennt es nicht): ein erfülltes Constraint mit `change_id` ungleich null (Prompt verlangt null); hat keinen Einfluss auf Schweregrad oder Label.
- Gezählt werden alle verletzten «missing evidence»-Befunde, nicht nur die relevanten (Bezug «newly violated» / «persisting and touched»).
**Ergebnis / Test:** Ohne LLM-Aufruf. `check_e1.py` 18/18, `check_e2_validate.py` 26/26, `check_e3_rules.py` 10/10, `check_e4_repro.py` 14/14, `check_e5_batch.py` 10/10, `check_e5b_severity.py` 5/5 ok: (a) missing evidence, SHALL, `change_id` null → Minor, Approval; (b) `change_id` D2 → Major, Conditional Approval; (c) D9 ohne Veränderung D9 → ungültig; (d) design violation ohne `change_id` → gültig mit Warnung, Major; (e) alte Ausgabe ohne `change_id` → Major wie bisher, Spalte «–». Serienlauf E5b Runde 2 im Speicher neu ausgewertet (ohne Dateien zu schreiben): 12 von 12 auswertbar, neue Spalte «–». Prompt-Grösse: Labelregel 4'705 → 4'974 Zeichen (+269), Ausgabeschema 2'629 → 3'044 (+415), zusammen ca. +170 Token; Gesamtprompt text_svg 59'212–59'291, text_mermaid 57'380–57'459 geschätzte Input-Token. Kostenschätzung `e5_v1_diagramme.yaml` (Prompts gebaut, Frage mit «n» beantwortet, kein Aufruf): 12 Aufrufe, Output 45'000 → **ca. 5.10 USD** (Standardpreis 1.50 / 7.50 USD pro 1M Token).
**Offen:** (1) Ebene A der Auswertung: Eine Guardrail mit nur einem fehlenden Nachweis ohne Bezug hat den Zustand «violated» mit Schweregrad Minor und zählt weiterhin als gemeldet (TP oder FP), wie ein SHOULD-Minor. Der Fehlalarm-Wert sinkt durch Runde 3 also nicht automatisch, nur das Label ändert sich. Entscheid des Verfassers, ob «gemeldet» auf Ebene A nur Major/Blocker umfassen soll. (2) Ob `change_id` zutreffend gesetzt ist, entscheidet das Modell; der Code prüft nur, dass die ID existiert. Ein Modell, das bei echten Lücken null setzt, senkt den Recall – im nächsten Lauf die Zahl «ohne Bezug» bei den eingebauten Verstössen prüfen. (3) Offener Punkt aus Runde 1 zum Feld `type` («derived») weiterhin offen. (4) Commit durch den Verfasser, danach Serienlauf `e5_v1_diagramme.yaml` nach Freigabe: `uv run python -m mas_assess.run_batch --config config/runs/e5_v1_diagramme.yaml`

## 2026-12-30 21:40 – E5b Runde 3 – Zusatzhinweise auf Ebene A und offene Fragen
**Etappe:** E5 (E5b, Runde 3)
**Was:**
- `src/mas_assess/rules.py`: neue Funktion `additional_note` (SHALL verletzt, «missing evidence», `change_id` null).
- `src/mas_assess/evaluate.py`: Ebene A – als gemeldet zählt eine Guardrail mit mindestens einem relevanten Befund (bekannte IDs), der kein Zusatzhinweis ist, also Regel-Schweregrad Blocker oder Major oder Minor aus einem SHOULD-Constraint. Zusatzhinweise (relevante Befunde) neu als Liste `additional_notes` (Constraint-IDs); sie zählen weder als Treffer noch als Fehlalarm. Konstante `REPORTED_STATES` entfällt; die Berechnung geht direkt über die Befunde statt über `guardrail_states` (bei Ausgaben ohne Zusatzhinweise gleiches Ergebnis wie bisher).
- `src/mas_assess/evaluate_batch.py`: je Fall × Format × Wiederholung `additional_notes` (Zahl) und `additional_note_constraints` (Liste) in CSV und JSON; Summe je Format; Spalte «Zusatzhinweise» («n: Liste») in `evaluation_batch.md`, Erläuterung im Kopf angepasst. «Eingebaute Guardrail gefunden» nutzt dieselbe Menge der gemeldeten Guardrails, folgt also derselben Regel. Ohne `change_id` überall «–».
- `src/mas_assess/evaluate_run.py`: Zusatzhinweise in der Bildschirmausgabe.
- `tests/check_e5b_severity.py`: neue Prüfung (f); (e) an die neue letzte Spalte angepasst.
**Warum:** Offene Frage 1 aus «E5b Runde 3 – Schweregrad bei fehlendem Nachweis»: Ein fehlender Nachweis ohne Bezug zur Veränderung soll auf Ebene A weder Treffer noch Fehlalarm sein.
**Entscheide:**
- Verfasser, 30.12.2026, zu den offenen Fragen: (1) Auf Ebene A zählen als gemeldet Major und Blocker sowie Minor nur bei SHOULD-Constraints; Minor aus fehlendem Nachweis ohne `change_id` wird je Fall × Format getrennt als «Zusatzhinweise» ausgewiesen (Zahl und Liste), gleiche Regel für «eingebaute Guardrail gefunden». (2) Ob `change_id` zutreffend gesetzt ist, prüft der Verfasser nach dem Lauf. (3) Ein erfülltes Constraint mit `change_id` ungleich null wird nicht geprüft. (4) Feld `type` («derived») bleibt offen.
- Als Zusatzhinweis zählen nur relevante Befunde («newly violated», «persisting and touched»), gleich wie für Treffer und Fehlalarme. Die Zählung «fehlende Nachweise ohne Bezug» aus dem vorigen Eintrag umfasst dagegen alle verletzten Befunde; beide Werte stehen getrennt.
- Ebene B (Teiltreffer) unverändert: Zusatzhinweise geben dort weiterhin Teilpunkte (nicht Teil des Entscheids).
- Regel-Label, Guardrail- und Principle-Zustände in `rules_result.json` unverändert (Abschnitt 7 der Labelregel: Guardrail verletzt, sobald ein SHALL-Constraint verletzt ist).
**Ergebnis / Test:** Ohne LLM-Aufruf. `check_e1.py` 18/18, `check_e2_validate.py` 26/26, `check_e3_rules.py` 10/10, `check_e4_repro.py` 14/14, `check_e5_batch.py` 10/10, `check_e5b_severity.py` 6/6 ok. Prüfung (f): fehlender Nachweis ohne `change_id` auf der eingebauten Guardrail → TP 0, FP 0, FN 1, eingebaute Guardrail nicht gefunden, 1 Zusatzhinweis in der Spalte; mit `change_id` → TP 1; ohne eingebauten Fehler → FP 0, 1 Zusatzhinweis; SHOULD-Minor ohne `change_id` → FP 1. Serienlauf E5b Runde 2 im Speicher neu ausgewertet: 12 von 12 auswertbar, Zusatzhinweise «–» (keine `change_id`, Werte für Ebene A unverändert).
**Offen:** (1) Kriterien v1.5, Abschnitt 6.3 (Ebene A: «eine Guardrail ist verletzt, sobald ein SHALL-Constraint verletzt ist») im Projekt-Chat um die Zusatzhinweise ergänzen; der Code weicht seit heute davon ab (Entscheid Verfasser). (2) Ob Ebene B die Zusatzhinweise ebenfalls ausschliessen soll. (3) Commit durch den Verfasser, danach Serienlauf `e5_v1_diagramme.yaml` nach Freigabe.

## 2026-12-30 21:48 – E5b Runde 3 – Zusatzhinweise auf Ebene B
**Etappe:** E5 (E5b, Runde 3)
**Was:**
- `src/mas_assess/evaluate.py`: Ebene B (Teiltreffer) berücksichtigt nur noch relevante Befunde, die kein Zusatzhinweis sind; Docstring nachgeführt.
- `src/mas_assess/rules.py`: Docstring von `additional_note` (Ebenen A und B).
- `tests/check_e5b_severity.py`: neue Prüfung (g).
**Warum:** Offener Punkt 2 aus «E5b Runde 3 – Zusatzhinweise auf Ebene A und offene Fragen»: Für Ebene B soll dieselbe Regel gelten wie für Ebene A.
**Entscheide:**
- Verfasser, 30.12.2026: Auf Ebene B gilt dieselbe Regel; Zusatzhinweise (fehlender Nachweis auf SHALL ohne `change_id`) geben keine Teilpunkte.
- Verfasser, 30.12.2026: Kriterien (Abschnitt 6.3) zu den Zusatzhinweisen im Projekt-Chat nachgeführt; offener Punkt 1 des vorigen Eintrags erledigt.
**Ergebnis / Test:** Ohne LLM-Aufruf. `check_e1.py` 18/18, `check_e2_validate.py` 26/26, `check_e3_rules.py` 10/10, `check_e4_repro.py` 14/14, `check_e5_batch.py` 10/10, `check_e5b_severity.py` 7/7 ok. Prüfung (g), Guardrail mit zwei SHALL-Constraints aus dem Katalog: Zusatzhinweis auf dem erwarteten Constraint → Teilpunkte 0.0 (mit `change_id` 1.0); Zusatzhinweis auf einem anderen Constraint derselben Guardrail → 0.0 (mit `change_id` 0.5). Serienlauf E5b Runde 2 im Speicher neu ausgewertet: 12 von 12 auswertbar, unverändert (keine `change_id`).
**Offen:** (1) Feld `type` («derived») weiterhin offen. (2) Nach dem Lauf: Verfasser prüft, ob `change_id` zutreffend gesetzt ist. (3) Commit durch den Verfasser, danach Serienlauf `e5_v1_diagramme.yaml` nach Freigabe.

## 2026-12-30 22:42 – E5 Schlussprüfung: Konfiguration
**Etappe:** E5
**Was:** Neue Lauf-Konfiguration `config/runs/e5_v1_schluss.yaml`, Kopie von `e5_v1_diagramme.yaml` mit `formats: [text_only, text_svg, text_mermaid]`, `repetitions: 3`, angepasstem Kopfkommentar und Startbefehl.
**Warum:** Schlussprüfung von V1 mit dem Prompt-Stand nach E5b Runde 3: 6 Mockups × 3 Formate × 3 Wiederholungen = 54 Aufrufe.
**Entscheide:** Verfasser, 30.12.2026: Startbefehl im Kommentar (Zeile 2) zeigt auf die neue Datei. Übrige Einstellungen unverändert wie in `e5_v1_diagramme.yaml`.
**Ergebnis / Test:** `diff` gegen `e5_v1_diagramme.yaml`: nur Zeilen 1, 2, 7 und 20 verschieden. Kein Lauf.
**Offen:** Commit durch den Verfasser; danach Lauf nach Freigabe (rund 4,5-fache Kosten gegenüber dem Lauf mit 12 Aufrufen).

## 2026-12-31 10:23 – E6 Vorbereitung Pilotstudie
**Etappe:** E6
**Was:**
- `src/mas_assess/run_v1.py`: neuer Konfigurationsschlüssel `seeds` (Liste, ein Seed je Wiederholung; Wiederholung n nutzt `seeds[n-1]`). `seed` bleibt erlaubt (gleicher Seed für alle). Beide zugleich, Länge ≠ `repetitions` oder keine ganzen Zahlen → `ConfigError` vor dem Start. Neue Hilfsfunktionen `repetition_seeds`, `seeds_text`; `chat_options(config, repetition)`. Seed je Wiederholung in `run_info.yaml` (`seed`, `sent_options.seed`), in `summary.json` (`seeds`, je Zeile `seed`) und in der Bildschirmanzeige.
- `src/mas_assess/run_v1.py`: Antwort mit gültigem JSON, aber Schemafehlern → Fehlerart `response_error` («Schemafehler (n): …»), Neuversuch mit `other_waits_s`. Je solcher Versuch `attempt_<n>_raw_response.txt` und `attempt_<n>_validation.txt`; im Versuchsprotokoll neu `schema_errors` (Zahl, sonst null). Status `invalid`, wenn auch der letzte Versuch schemawidrig ist (dann wie bisher `raw_response.txt` und `validation.txt` des letzten Versuchs). Neu `schema_error_attempts` in `run_info.yaml`, je Zeile und gesamt in `summary.json`, dazu `invalid_repetitions`.
- `src/mas_assess/run_batch.py`: Startanzeige mit Seeds; `batch_summary.json` mit `seeds` (und `seed` null bei Liste), je Kombination und je Wiederholung `seed` und `schema_error_attempts`.
- `config/prices.yaml`: gemini-3.8-flash `cache_read: 0.15` (Standardpreis ab 01.01.2027; Einführung 0.075), Quelle und `as_of: 2026-12-31` nachgeführt.
- Neu `config/runs/e6_pilot_v1_gruppe_B.yaml`: wie `e5_v1_schluss.yaml`, aber `case_group: B`, 23 Mockups, 3 Formate, `repetitions: 3`, `seeds: [42, 43, 44]` (kein `seed`).
- `data/input/B/` (nicht versioniert): 23 Mockups der Gruppe B, je fünf Dateien (Beschreibung, Baseline/Target als Mermaid und SVG), aus den im Auftrag genannten Quellordnern; Hilfsdateien nicht kopiert.
- Tests: `check_e4_repro.py` neue Prüfungen 15–19 (a–e), Prüfung 10 angepasst; `check_e5_batch.py` (g)/(h) Ersatz-Client mit drei Antworten.
- Prompts (`prompts/`) nicht geändert.
**Warum:** Etappe E6, Pilotstudie V1 auf Gruppe B. Entscheide Verfasser 30./31.12.2026: Stabilität mit je einem anderen Seed pro Wiederholung (gleicher Seed lieferte in E5 weitgehend identische Antworten), Neuversuch bei Schemafehlern, Modell gemini-3.8-flash.
**Entscheide:**
- Abweichung von E4: Schemafehler wurden bisher bewusst nicht neu versucht («ob das Modell das Schema einhält, ist Teil der Messung»). Neu entscheidet der Verfasser für den Neuversuch; die Messgrösse bleibt über `schema_error_attempts` und die gespeicherten Versuchsdateien erhalten.
- Status einer Wiederholung nach dem letzten Versuch: letzter Versuch schemawidrig → `invalid`; letzter Versuch anders gescheitert (z. B. ungültiges JSON, Zeitüberschreitung) → `failed`, auch wenn ein früherer Versuch schemawidrig war.
- Schemafehler und ungültiges JSON teilen sich die Liste `other_waits_s` (mit Zeitüberschreitung und sonstigen API-Fehlern): höchstens 3 Versuche je Wiederholung für diese Fehlerarten zusammen.
- Bei `seeds` wird kein Standard-`seed` eingesetzt; die protokollierte Konfiguration enthält dann nur `seeds`.
- Prüfung 10 nutzt neu gemini-3.6-flash (Cache-Preis weiterhin unbekannt) und prüft zusätzlich die Rechnung mit 0.15 für gemini-3.8-flash.
**Ergebnis / Test:** Ohne LLM-Aufruf. `check_e1.py` 18/18, `check_e2_validate.py` 26/26, `check_e3_rules.py` 10/10, `check_e4_repro.py` 19/19, `check_e5_batch.py` 10/10, `check_e5b_severity.py` 7/7 ok. Neu: (a) `seeds` [42, 43, 44] → in `run_info.yaml`, gesendeten Optionen und `summary.json` 42, 43, 44; (b) `seed` und `seeds` → Fehler; (c) 2 Seeds bei 3 Wiederholungen → Fehler; (d) erst schemawidrig, dann gültig → 2 Versuche, valid, Versuch 1 mit Rohantwort und Validierungsbericht, Wartezeit 5 s; (e) dreimal schemawidrig → invalid, 3 Versuche mit Dateien. Gruppe B: 115 von 115 Dateien byte-identisch mit der Quelle, keine Zusatzdateien. Ladeprüfung: alle 69 Kombinationen (23 × 3) gebaut, Eingabedateien vollständig, Diagrammzahl je Format richtig. Kostenschätzung des Programms: 207 Aufrufe, Input ca. 55'700–63'200 Token je Aufruf, Output angenommen 45'000 → **ca. 88 USD** (Standardpreis, ohne Cache, ohne Neuversuche).
**Offen:** (1) Die Schätzung ist eine Obergrenze; mit den Mittelwerten der Schlussprüfung E5 (Output inkl. Denk-Token, Cache-Anteil) sind eher 70–80 USD zu erwarten. (2) Laufzeit nach E5 ca. 3,6 min je Aufruf inkl. Pausen → ca. 12–13 h. (3) Ob unterschiedliche Seeds den impliziten Prompt-Cache beeinflussen, nach dem Lauf an `tokens.cached` prüfen. (4) Commit durch den Verfasser, danach Start nach Freigabe: `uv run python -m mas_assess.run_batch --config config/runs/e6_pilot_v1_gruppe_B.yaml`
