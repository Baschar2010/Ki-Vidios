# Ki Vidios

**Ki Vidios** ist eine kostenlose (0€) KI-Video-App (lokaler Prototyp + Web-UI) zum Erstellen echter KI-Videoclips aus Text.

## Was funktioniert (getestet)

- **Ki Vidios UI + Backend** (lokal): Prompt eingeben, Format (9:16 / 16:9 / 1:1), Länge wählen, Job starten, Fortschritt sehen, Video in der App ansehen, MP4 herunterladen.
- **Echte KI-Videogenerierung (sichtbare Bewegung)** über kostenlosen Hugging-Face-Space: **LTX Video Distilled (Lightricks, ZeroGPU)**.
  - Kein API-Key, keine Kreditkarte, kein Abo durch die App.
  - Echt getesteter Clip: `output/test_ltx_real.mp4` (320x512, 1.9s, 57 Frames, h264).
  - Echt getesteter E2E-Export: `output/kividios_e2e_test.mp4` (1080x1920, 1.9s, 30fps, 57 Frames, H.264 yuv420p).
- **Fehlerbehandlung**: verständliche Fehlermeldung bei HF-Limit/Queue/Fehler, Jobstatus wird gespeichert (`projects/`), Retry möglich. Keine kostenpflichtigen Alternativen.
- **Audio-Vorbereitung (lokal, kostenlos)**: Piper-TTS-Stimmen (DE/AR) eingebunden; optionaler Dialogtext kann als Audio + SRT erzeugt werden (Vorbereitung für Dialog/Untertitel-Flow).
- **0€-Prinzip**: keine kostenpflichtigen APIs, keine Abos, keine Kreditkartenpflicht.

## Was noch nicht vollständig ist (ehrlich)

- **Lange, konsistente Multi-Szenen-Storys** mit gleichen Figuren sind noch nicht zuverlässig automatisch.
- **Lippensynchronisation** (Mund passend zur Sprache) ist nicht als funktionierender 0€-End-to-End-Pfad nachgewiesen (LatentSync-ZeroGPU-Limit im Test).
- **Image-to-Video / Dialog-Regie / automatische Szenenplanung** nur teilweise vorbereitet.
- **Android-APK** konnte auf diesem Entwicklungsrechner **nicht gebaut** werden, weil kein Android SDK / Java / Gradle installiert ist (geprüft). Ein Android-WebView-Skeleton kann ergänzt werden, aber Build benötigt Android-Toolchain.

## Kosten / Limits

- Nutzung kostenlos (0€). Externe kostenlose Spaces können Queue/Quota/Limits haben; das wird in der App angezeigt.
- Keine bezahlten Dienste werden automatisch gestartet.

## Start (Windows)

Voraussetzungen: Python 3.12 + vorhandenes venv im Workspace (`..\.venv_video`) mit Projektabhängigkeiten, FFmpeg im PATH.

```powershell
cd "Ki Vidios"
..\.venv_video\Scripts\python.exe backend\server.py
```

Oder `start_kividios.bat` doppelklicken.

Dann öffnen: http://localhost:8787

## Projektstruktur

- `frontend/` – Ki Vidios UI (mobilfreundlich)
- `backend/` – lokaler Server + Job-API
- `backend/video_engine.py` – modulare Video-Engine (LTX + Piper + FFmpeg)
- `output/` – erzeugte MP4/SRT/Audio
- `projects/` – gespeicherte Job-Status
- `work/` – temporäre Dateien

## Sicherheit / Datenschutz

- Keine API-Schlüssel/Passwörter im Repo.
- Keine privaten Dateien veröffentlichen.
- `.gitignore` schließt temporäre/lokale Dateien aus.

## Lizenz

MIT (siehe `LICENSE`). Modell-/Dienst-Lizenzen und Nutzungsbedingungen der jeweiligen kostenlosen Anbieter separat beachten.
