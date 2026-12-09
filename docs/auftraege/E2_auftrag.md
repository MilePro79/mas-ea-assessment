Auftrag: Etappe E2 «V1 Grundgerüst» (Model Development Guide, Abschnitt 8)

Ziel: EIN Fall → EIN Aufruf an Gemini → Antwort als JSON prüfen → alles in einem
Lauf-Ordner speichern. Arbeite Schritt für Schritt, erkläre jeden Schritt kurz und
frage mich vor jedem Paket, das du hinzufügen willst.

Grundlage (vorhanden, nicht verändern ausser wie unten beschrieben):
- src/mas_assess/loader.py, prompt_builder.py (Etappe E1)
- prompts/common/01–04 und prompts/v1/task.md: seit 09.12. mit echtem Inhalt
- .env: GOOGLE_API_KEY, GOOGLE_MODEL (gemini-3.5-flash). Das Projekt ist seit
  09.12. im bezahlten Tarif. Jeder Aufruf kostet Geld (ca. 0.13 USD).
- hello_llm.py zeigt, wie der Aufruf über Agent + GeminiChatClient funktioniert.

Schritt 1 – Selbstprüfung nach dem Ersetzen der Platzhalter
- uv run python tests/check_e1.py ausführen. Wenn ein Suchwort der Prüfung jetzt in
  den Prompt-Texten selbst vorkommt (z. B. «construction»), melde mir das, statt die
  Prüfung still anzupassen.

Schritt 2 – Loader: Titel des Falls und Transition State
- Titel des Falls: Die Kopfzeile «Title:» der Description wird heute entfernt. Neu
  den Titel in ALLEN drei Formaten als erste Zeile des Fall-Teils mitgeben
  («Title: <Titel>»). Die übrigen Kopfzeilen (ArtefactID, Has transition state)
  bleiben entfernt. Danach check_e1.py erneut ausführen.
- Transition State (optional): Manche echten Fälle haben zusätzlich Dateien
  <fall>-transition.md (Mermaid in Markdown) und <fall>-transition.svg. Die Namen
  sind eine Annahme, noch nicht bestätigt.
  Wenn diese Dateien vorhanden sind: je nach format mitladen (text_svg → .svg,
  text_mermaid → .md), bereinigt wie die übrigen Diagramme, mit eigener Überschrift
  «Transition state diagram». In der Description zusätzlich den Abschnitt
  «## Transition State Description» in die Whitelist aufnehmen, falls vorhanden.
  Wenn sie fehlen: nichts tun, kein Fehler. Die Mockups haben keinen Transition State.

Schritt 3 – Konfiguration config/runs/e2_v1_single.yaml
  wie e1_load_test.yaml, zusätzlich:
  variant: v1
  reasoning_effort: medium   # bewusst gesetzt und protokolliert (Vorgabe Betreuer)
  temperature: null          # null = Standard des Modells; wird protokolliert
  timeout_seconds: 300
- Prüfe, wie das installierte Paket agent-framework-gemini Reasoning Effort
  (Denkaufwand) und strukturierte JSON-Ausgabe einstellt. Wenn es eine Option nicht
  gibt, sag es mir, statt etwas zu erfinden.

Schritt 4 – Preistabelle config/prices.yaml
  gemini-3.5-flash: input 1.50, output 9.00 (inkl. Denk-Token), cache_read 0.15
  (USD je 1 Mio. Token), Quelle «ai.google.dev/gemini-api/docs/pricing»,
  Stand 2026-12-09.

Schritt 5 – src/mas_assess/run_v1.py
- Prompt mit prompt_builder erzeugen (gleiche Reihenfolge, nichts ändern).
- VOR dem Aufruf: geschätzte Kosten anzeigen (Token-Schätzung × Preis, Output
  angenommen 5'000 Token) und mich mit j/n bestätigen lassen.
- Aufruf über Agent + GeminiChatClient, Timeout aus der Konfiguration. Fehler
  lesbar ausgeben, nicht abstürzen. Keine automatische Wiederholung (kommt in E4).
- Speichern in results/<laufid>/: prompt.txt, raw_response.txt (unverändert),
  output.json (nur wenn gültig), validation.txt, run_info.yaml mit: Konfiguration,
  Git-Commit, Modell und Modellversion laut API-Antwort, Dauer, Token laut API
  (Input, Output, Reasoning, Cache) und tatsächliche Kosten nach prices.yaml.
- Start: uv run python -m mas_assess.run_v1 --config config/runs/e2_v1_single.yaml

Schritt 6 – Prüfung der Antwort (src/mas_assess/validate.py)
- JSON-Schema nach prompts/common/04_output_schema.md als Datei
  schemas/v1_output.schema.json: Pflichtfelder, erlaubte Werte, null-Regeln.
- Ergebnis in validation.txt: gültig / ungültig mit Liste der Fehler. Eine
  ungültige Antwort wird trotzdem als raw_response.txt gespeichert.
- Die Prüfung der Guardrail- und Constraint-IDs gegen das Regelwerk gehört
  NICHT hierher (kommt in E3).

Schritt 7 – Erster Lauf
- Ein Lauf: m-a1-base, format text_only. Zeig mir danach: gültig ja/nein, Anzahl
  Änderungen, Befunde (erfüllt/verletzt), Label, Token und Kosten.

Schritt 8 – Abschluss
- Eintrag in docs/entwicklungsjournal.md (Format CLAUDE.md, Abschnitt 4).
- Commit erst nach meiner Bestätigung; Nachricht auf Deutsch.
