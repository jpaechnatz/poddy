# Poddy warten – Handbuch für Menschen und Agents

Dieses Dokument enthält alles, was zum Weiterpflegen von Poddy nötig ist:
Regeln, Aufbau des Forks, Upstream-Updates, Deploy, Rücksprung und bekannte
Stolperfallen. Es richtet sich auch an KI-Agents (Claude Code, OpenClaw,
Cursor …), die das Repo ohne Vorwissen übernehmen.

Zuerst lesen, in dieser Reihenfolge:

1. [`AGENTS.md`](../AGENTS.md) – verbindliche Projektregeln (vom Originalprojekt).
2. Dieses Dokument – alles, was nur den Fork betrifft.
3. [`docs/raspberry_pi.md`](raspberry_pi.md) – Installation und Betrieb.
4. [`.env.local.example`](../.env.local.example) – jede Einstellung mit Erklärung.
5. [`docs/contributors.md`](contributors.md) – lokale Entwicklung.

## 1. Grundregeln

- **Öffentliches Repo.** Nie ins Repo: API-Keys, Passwörter, `.env.local`,
  `.env`, Inhalte von `src/instance/`, Feed-URLs mit Zugangstoken (z. B.
  Patreon), öffentliche Hostnamen, Benutzernamen oder Pfade des
  Produktivservers. Was davon nötig ist, steht in Abschnitt 7.
- **Interne Namen bleiben „podly“.** Python-Paket `app`, Umgebungsvariablen
  `PODLY_*`, Container `podly-pure-podcasts`, Image
  `podly-pure-podcasts:pi-lite`. Nur sichtbare Texte in der Oberfläche heißen
  „Poddy“. Nach jedem Upstream-Merge neue UI-Texte mit „Podly“ anpassen,
  aber keine Bezeichner.
- **Fork-Optionen sind pro Feed und standardmäßig aus.** Neue Funktionen
  verhalten sich ohne Einstellung wie das Original.
- **Upstream-Dateien möglichst wenig ändern.** Neuer Fork-Code kommt in eigene
  Dateien (siehe Abschnitt 2); jede Zeile in Upstream-Dateien ist ein
  möglicher Merge-Konflikt. `AGENTS.md` ist mit Upstream identisch und bekommt
  deshalb nur einen Verweis auf dieses Dokument.
- **Datenbank-Migrationen** nur nach Rückfrage beim Betreiber (Regel aus
  `AGENTS.md`). Das gilt auch für Merge-Revisionen bei Upstream-Updates.
- **Tests und Lint** nur über `./scripts/ci.sh`; das Skript formatiert Dateien
  um, danach `git status` prüfen. Datenbank-Schreibzugriffe nur über den
  Writer (`writer_client.action()`), nie `db.session.commit()` direkt.
- **Verhalten geändert → Test dazu.** Jede vom Fork angelegte Testdatei
  beginnt mit einem Docstring, der sagt, was sie absichert; neue Testdateien
  ebenso. Einzelne Tests bekommen einen Kommentar, wenn ihr Name nicht
  erklärt, warum es sie gibt (z. B. ein Vorfall oder eine Eigenheit einer App).
- **Abhängigkeiten** immer in beiden Lockfiles aktualisieren: `uv.lock` (volles
  Image) und `uv.lite.lock` (lite-Image, das in Produktion läuft).
  `src/tests/test_lockfiles.py` schlägt fehl, wenn die lite-Datei hinterherhinkt.
- **Commits** im Format Conventional Commits (`feat:`, `fix:`, `chore:`,
  `docs:` …), sonst wird der CI-Check `conventional-commit` rot. PRs gehen gegen
  `main` (die PR-Vorlage nennt `Preview`, das gilt nur für Upstream).

## 2. Was der Fork hinzufügt

Die Funktionen für Nutzer stehen in der [`README.md`](../README.md). Hier
die Zuordnung zu Code und Tests. Code-Pfade ohne Präfix liegen unter `src/`,
Tests unter `src/tests/`; `compose.pi.yml` und `Dockerfile` liegen im Wurzelverzeichnis.

| Funktion | Code (Fork-eigen fett) | Tests |
|---|---|---|
| Kapitel bleiben nach Schnitten korrekt, Cover/ID3 bleiben | `podcast_processor/chapter_writer.py`, `podcast_processor/chapter_reader.py`, **`podcast_processor/id3_metadata.py`** | `test_chapter_retention.py`, `test_chapter_writer.py`, `test_id3_metadata.py` |
| Kapitel als JSON (`podcast:chapters`) | **`app/chapters_json.py`**, `app/routes/post_routes.py` | `test_chapters_json.py` |
| Transkripte im Feed (WebVTT/SRT, an Schnitte angepasst) | **`app/transcript_vtt.py`**, `app/feeds.py` | `test_transcript_vtt.py`, `test_episode_extras.py` |
| KI-Zusammenfassung in der Beschreibung | **`podcast_processor/episode_extras.py`**, `podcast_processor/podcast_processor.py` | `test_episode_extras.py`, `test_provider_cost.py` |
| Pausen kürzen, Lautheit −16 LUFS | **`podcast_processor/audio_polish.py`** | `test_audio_polish.py` |
| Titel-Filter (Folgen ausschließen) | `app/episode_filters.py`, `app/writer/actions/feeds.py` | `test_episode_filter.py` |
| Eigenwerbung wie Werbung schneiden | `podcast_processor/prompt.py`, `podcast_processor/ad_classifier.py` | `test_cut_self_promo.py` |
| Kapitel-Modus mit Rückfall auf KI | `podcast_processor/podcast_processor.py` | `test_chapter_strategy_fallback.py` |
| Schnitte in untranskribierte Lücken erweitern, Grenzen nicht zu knapp | `podcast_processor/audio_processor.py`, `podcast_processor/ad_classifier.py` | `test_refinement_cut_window.py` |
| Downloads über einen Proxy (z. B. Heimanschluss) | `podcast_processor/podcast_downloader.py` | `test_download_proxy.py` |
| Signierte Download-Links (Patreon) bleiben aktuell | `app/feeds.py`, `app/writer/actions/feeds.py` | `test_signed_download_url.py` |
| Feed-Cache: kein 304 nach fertiger Verarbeitung, Formatversion | `app/routes/feed_routes.py` (`FEED_RENDER_VERSION`), `app/feeds.py` | `test_feed_etag_processing.py`, `test_feed_render_version.py` |
| Feed-Abruf mit Timeout | `app/feeds.py` | `test_feed_fetch_timeout.py` |
| „Alle aktualisieren“ im Hintergrund | `app/routes/feed_routes.py` | `test_refresh_all_endpoint.py` |
| Rückstand als gesehen markieren, Archiv-Folgen bei neuen Feeds | `app/writer/actions/feeds.py`, `app/feeds.py` | `test_mark_backlog_seen.py`, `test_archive_episode_count.py` |
| OpenRouter mit einem Key, Kosten vom Anbieter | `app/config_store.py`, `podcast_processor/llm_model_call_utils.py` | `test_openrouter_preset.py`, `test_provider_cost.py` |
| Transkription: Sprache „auto“, Wiederholung abgelehnter Stücke | `podcast_processor/transcribe.py` | `test_transcribe_language.py`, `test_transcribe_retry.py` |
| Hinter mehreren Proxys (`PODLY_TRUSTED_PROXY=*`) | `main.py` | `test_main_proxy_scheme.py` |
| Logzeilen zur Fehlersuche | verteilt | `test_diagnostic_logging.py`, `test_robustness.py` |
| Lite-Image, Raspberry Pi, zweite Bind-Adresse | **`compose.pi.yml`**, `Dockerfile` | `test_lockfiles.py` |
| Migrationen (siehe Abschnitt 3) | `migrations/versions/`, **`scripts/check_migrations.py`** (Wurzelverzeichnis) | `test_migrations.py`, **`test_migrations_upgrade.py`** |

Die vollständige Liste der Fork-Änderungen liefert jederzeit:

```bash
git diff --stat upstream/main main      # geänderte Dateien
git diff --diff-filter=A --name-only upstream/main main   # nur Fork-eigene Dateien
```

## 3. Datenbank-Migrationen

Poddy führt beim Start des Containers `flask db upgrade` aus. Zwei Alembic-Köpfe
(„heads“) oder eine Migration, die an vorhandenen Daten scheitert, bedeuten:
Der Container startet nicht und hängt in einer Neustart-Schleife.

Revisionen, die der Fork hinzufügt oder verändert (alle anderen stammen
unverändert von Upstream), in der Reihenfolge ihrer Entstehung:

| Revision | Vorgänger | Inhalt |
|---|---|---|
| `22ee5a64f8c1` | `9f14d34e725a` | Fork: Feed-Extras, `post.audio_edits`, Spalte für den Titel-Filter |
| `3f2c3d2fb950` | `22ee5a64f8c1` | Fork: `feed.cut_self_promo` |
| `9dff1f50ee31` | `3f2c3d2fb950` | Fork: Index auf `post.guid` |
| `b0387578cbcd` | `9dff1f50ee31`, `c3d8e1f0a271` | Merge mit Upstreams `call_type`; markiert KI-Zusammenfassungen als `summary` |
| `00ba830c76e4` | `c3d8e1f0a271` | Upstream-Revision für die Titel-Filter-Spalte, im Fork **absichtlich leer** (die Spalte kommt aus `22ee5a64f8c1`) |
| `96c3bd5b6d8b` | `00ba830c76e4`, `b0387578cbcd` | Merge, leer |
| `bc74ba7ec9a4` | `7584d606c13b`, `96c3bd5b6d8b` | Merge mit Upstreams Log-Rotation (2.12.0), leer – **aktueller Kopf** |

Prüfen (läuft auch in `./scripts/ci.sh` über `test_migrations_upgrade.py`):

```bash
uv run python scripts/check_migrations.py
```

Das Skript upgradet eine leere Datenbank und vergleicht sie mit den Modellen.
Außerdem upgradet es für jeden Vorgänger des Kopfs eine Datenbank mit
je einer Zeile pro Tabelle. Ändert sich das Datenmodell, erzeugt der Betreiber
die Migration mit `./scripts/create_migration.sh "<beschreibung>"` (Regel aus
`AGENTS.md`).

## 4. Upstream-Update (wiederkehrende Aufgabe)

Upstream: <https://github.com/podly-pure-podcasts/podly_pure_podcasts>, Branch
`main`, Versionen als Tags `vX.Y.Z`. Experimentier-Branches (`cursor/…`,
`copilot/…`) nicht übernehmen.

```bash
# 1. Remote einrichten (fehlt in jedem frischen Clone)
git remote add upstream https://github.com/podly-pure-podcasts/podly_pure_podcasts.git
git fetch origin main && git fetch upstream main --tags
git log --oneline origin/main..upstream/main   # leer = nichts zu tun

# 2. Merge auf einem Arbeits-Branch, ohne automatischen Commit
git checkout -B <arbeits-branch> origin/main
git merge --no-commit --no-ff upstream/main
uv sync --extra dev
```

3. **Konflikte lösen.** Fork-Verhalten erhalten, Upstream-Neuerungen übernehmen.
4. **Auf Doppelungen prüfen**, auch ohne Konflikt. Gits Auto-Merge hat schon
   Spalten, TypeScript-Felder, JSON-Keys und UI-Felder doppelt eingefügt
   (Upstream 2.11.0). Für jedes neue Feld zählen, ob es so oft vorkommt
   wie bei Upstream: `git grep -c <feldname>` (Arbeitsverzeichnis, also das
   Merge-Ergebnis; `HEAD` ist vor dem Commit noch der alte Stand) mit
   `git grep -c <feldname> upstream/main` vergleichen.
5. **Alembic-Köpfe prüfen:** `uv run python scripts/check_migrations.py`
   meldet `expected one alembic head, found [...]`, wenn Upstream eine eigene
   Migration mitbringt. Dann braucht es eine **leere Merge-Revision**, nur mit OK des
   Betreibers. Erzeugen:
   ```bash
   uv run python -c "from alembic.config import Config; from alembic import command; c=Config('src/migrations/alembic.ini'); c.set_main_option('script_location','src/migrations'); command.merge(c, 'heads', message='merge upstream <thema> with fork migrations')"
   ```
   Danach die neue Datei aufräumen (unbenutzte Imports entfernen) und
   `uv run python scripts/check_migrations.py` laufen lassen. Fügt Upstream eine
   Spalte hinzu, die der Fork schon hat, die Upstream-Revision leer machen und
   kommentieren (Vorbild: `00ba830c76e4`).
6. **„Podly“ in neuen UI-Texten** durch „Poddy“ ersetzen (nur sichtbarer Text).
7. **Fork-Doku anpassen**, wenn Upstream Betrieb oder Konfiguration ändert
   (z. B. 2.12.0: Log-Rotation → `docs/raspberry_pi.md`).
8. **Prüfen:** `./scripts/ci.sh` (danach `git status`), im Ordner `frontend/`:
   `npm ci`, `npx eslint .` (0 Fehler), `npx tsc -b`, `npm run build`.
   Upstream-Tests, die Fork-Parameter nicht kennen (z. B. Mocks ohne
   `has_transcript`), mit `**_kwargs` anpassen, nicht löschen.
9. **Commit und PR:** `chore: merge upstream X.Y.Z (<thema>)`, PR gegen `main`
   nach der Vorlage `.github/pull_request_template.md`. Abschnitt „Notes“:
   Migrationen und nötige Schritte auf dem Server.
10. **CI abwarten:** `lint-format-test`, `lint-build`, `conventional-commit`,
    `changes` und `build-amd64-pr-lite` müssen grün sein (`build-amd64`,
    `build-arm64` und `manifest` werden bei PRs übersprungen). Gemergt wird
    vom Betreiber.

## 5. Deploy auf den Produktivserver

Produktion: ein Linux-Server mit Docker. Poddy läuft dort als lite-Image aus
`compose.pi.yml`, das auf dem Server selbst gebaut wird (keine Registry). Von
außen erreichbar ist es über einen Reverse Proxy, der den Container per VPN
(NetBird) erreicht. Einige Feeds laden über einen HTTP-Proxy auf einem Rechner
im Heimnetz (siehe `DOWNLOAD_PROXY` in `.env.local.example`).

Voraussetzungen: SSH-Zugang zum Server und der vorhandene Checkout dort, mit
den Dateien aus Abschnitt 7. Alle Befehle im Checkout auf dem Server:

```bash
git status --short          # muss leer sein; Server-Einstellungen gehören in .env, nicht in compose.pi.yml
git stash list              # muss leer sein; sonst erst klären, was dort liegt
git fetch origin main
git diff --name-only HEAD origin/main -- src/migrations   # nicht leer = Migrationen dabei

# Backup – Pflicht, wenn Migrationen dabei sind, sonst empfohlen
docker compose -f compose.pi.yml stop
sudo tar czf ~/poddy-instance-$(date +%F).tgz src/instance

git pull
git log -1 --oneline        # muss der erwartete Merge-Commit sein
docker compose -f compose.pi.yml up -d --build --force-recreate
```

Prüfen:

```bash
docker compose -f compose.pi.yml ps
# IMAGE: podly-pure-podcasts:pi-lite (kein "sha256:…"), CREATED: "… seconds ago",
# STATUS nach etwa einer Minute "(healthy)"
docker compose -f compose.pi.yml logs --tail 300 | grep -E "Running upgrade|Error|Traceback"
# bei Migrationen eine Zeile "Running upgrade <alt> -> <neu>" je Revision, kein Traceback
```

Zurück auf den alten Stand:

```bash
docker compose -f compose.pi.yml stop
git checkout <vorheriger-commit>            # aus "git log" bzw. "git reflog"
# nur wenn Migrationen gelaufen sind: Datenbank aus dem Backup zurückholen
sudo mv src/instance src/instance.defekt-$(date +%F)
sudo tar xzf ~/poddy-instance-<datum>.tgz
docker compose -f compose.pi.yml up -d --build --force-recreate
# später zurück auf main: git checkout main && git pull
```

Ein Agent deployt nur, wenn der Betreiber es ausdrücklich verlangt, und
meldet danach die Ausgabe von `ps` und der Log-Prüfung.

## 6. Bekannte Stolperfallen

- **`ps` zeigt `sha256:…` statt des Image-Namens:** Der Container läuft mit
  einem älteren Image. Lösung: `up -d --build --force-recreate`.
- **Build nach `git pull` nur wenige Sekunden:** Es kam kein neuer Code
  (PR noch nicht gemergt oder `pull` fehlgeschlagen). `git log -1` prüfen.
- **Neustart-Schleife mit `Permission denied` auf `/app/src/main.py`:** Der
  Checkout entstand unter `umask 0077`. Das `Dockerfile` macht die Dateien
  seit PR #38 lesbar (`chmod -R a+rX`); den Schritt nicht entfernen.
- **`git pull` scheitert an einer lokalen Änderung von `compose.pi.yml`:**
  Server-Werte (`PODDY_BIND_ADDRESS`, `PODDY_BIND_ADDRESS_2`) gehören in die
  Datei `.env` neben `compose.pi.yml`.
- **Zweite Bind-Adresse (VPN-IP) beim Start nicht vorhanden:** Der Container
  startet nicht, solange das VPN nicht verbunden ist.
- **Kein logrotate auf dem Host:** Seit 2.12.0 rotiert Poddy `app.log` selbst;
  `/etc/logrotate.d/poddy` würde dieselbe Datei rotieren.
- **Tailscale und NetBird auf einem Server:** Beide nutzen sonst denselben
  Adressbereich; NetBird braucht einen eigenen (siehe `docs/raspberry_pi.md`).
- **Podcast-App lädt eine neu verarbeitete Folge nicht neu** (z. B. iCatcher;
  GUID und URL bleiben gleich): Download in der App löschen und neu laden.
- **Dynamische Werbung** (z. B. heise): Jeder Download enthält andere Werbung.
  Zeitangaben eines Hörers gelten nur für dessen Download.
- **Einzelne Feeds melden `IncompleteRead`:** Problem des Feed-Servers; nur
  handeln, wenn es dauerhaft auftritt.
- **Frischer Clone:** Das Remote `upstream` fehlt (Abschnitt 4, Schritt 1).

## 7. Was bewusst nicht im Repo liegt

| Was | Wo | Inhalt |
|---|---|---|
| `.env.local` | Server, neben `compose.pi.yml` | API-Keys, Login, Proxy-Einstellungen (Vorlage: `.env.local.example`) |
| `.env` | Server, neben `compose.pi.yml` | `PODDY_BIND_ADDRESS`, `PODDY_BIND_ADDRESS_2` (Compose liest sie automatisch) |
| `src/instance/` | Server | Datenbank, Audio, Logs, Konfiguration aus der Oberfläche |
| Backups | Server, z. B. `~/poddy-instance-<datum>.tgz` | Kopien von `src/instance/` |
| Reverse Proxy, VPN (NetBird), ggf. Tailscale Funnel | deren Verwaltung bzw. der Server | öffentliche Adresse, Weiterleitung auf Port 5001 |
| HTTP-Proxy für Downloads (tinyproxy) | Rechner im Heimnetz | erlaubt nur die VPN-IP des Servers (`Allow`) |
| Server-Zugang | beim Betreiber bzw. in der privaten Konfiguration des Agents | Hostname, Benutzer, SSH-Schlüssel, Pfad des Checkouts |
| Feed-URLs mit Token | Poddy-Datenbank und Podcast-App | nie in Repo, Issues, PRs oder Logs kopieren |

Ein Agent, der deployen soll, braucht also zusätzlich zum Repo: SSH-Zugang zum
Server und den Pfad des Checkouts dort. `.env.local`, `.env` und
`src/instance/` liegen dort bereits und werden nicht angefasst. Für einen
neuen Server müssen sie vom Betreiber kommen (Installation:
`docs/raspberry_pi.md`, Backup zurückspielen wie in Abschnitt 5).
