# Lernnotiz 1: Factory und Ist-Spezifikation

## Was CI hier tut

Bei jedem Pull Request installiert GitHub die festgelegten Versionen aus `uv.lock` auf einer frischen Maschine und führt vier Prüfungen aus. Ruff findet Fehler im Quelltext, mypy prüft Typen, pytest das Verhalten und `tools/trace.py` den Bezug zwischen Anforderungen und Tests. Erst die Schutzregel für `main` macht daraus eine Schranke. Ohne sie ist CI nur ein Hinweis.

## Warum die Spec aus dem Code kommt

VIDX hatte keine Anforderungen. Die Ist-Spec beschreibt deshalb, was der Code tut, nicht was er tun sollte. Verhalten, das vermutlich niemand will, steht getrennt als `DEV-…`. So wird ein Fehler nicht versehentlich zur Anforderung.

## Spec, Architektur, Design

- **Spec:** Was ist von außen beobachtbar? Beispiel: „Zwischen 117 und 137 bewegt sich nichts.“
- **Architektur:** Welche Prozesse und Geräte gibt es, und wie hängen sie zusammen?
- **Design:** Welches Modul ist wofür zuständig, und wie sprechen die Module miteinander?

Testfrage: Kannst du den Code komplett neu schreiben, ohne den Satz zu ändern? Dann gehört er in die Spec.

## Übung

Lies `specs/001-baseline.md` und suche ein Verhalten, das fehlt. Tipp: Was passiert, wenn ein Knopf-Ereignis mit dem Wert 2 ankommt, wie Linux es bei gehaltenen Tasten senden kann?
