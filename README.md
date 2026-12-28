# Stellenkompass mobil

Scrollbarer Stellen-Feed fürs Handy. GitHub holt die Stellen dreimal am Tag und veröffentlicht sie als Webseite.

## Einrichten

1. Auf GitHub ein neues **öffentliches** Repository anlegen, z. B. `stellenkompass-mobil`, mit dem Branch `main`.
2. Unter **Settings → Pages → Source** die Option **GitHub Actions** wählen.
3. In diesem Ordner ein Terminal öffnen und hochladen (DEINNAME ersetzen):

       git init -b main
       git add .
       git commit -m "Stellenkompass mobil"
       git remote add origin https://github.com/DEINNAME/stellenkompass-mobil.git
       git push -u origin main

4. Im Reiter **Actions** warten, bis der Lauf grün ist. Die Seite liegt dann unter
   `https://DEINNAME.github.io/stellenkompass-mobil/`.
5. Auf dem Handy öffnen und über das Browser-Menü „Zum Home-Bildschirm“ hinzufügen.

## Anpassen

Ort, Umkreis, Konzerne und Suchbegriffe stehen in `konfig.json`, die Bewertungsregeln in `scoring.json`. Nach jeder Änderung baut GitHub die Seite neu.
Sofort aktualisieren: **Actions → Stellen aktualisieren → Run workflow**.

## Gut zu wissen

- Repository und Webseite sind öffentlich. Hier gehören keine Bewerbungen, Lebensläufe, Namen oder Zugangsdaten hinein.
- Stellen unter 50 Punkten sind zunächst ausgeblendet. Das lässt sich im Filter ändern.
- Gemerkte Stellen, „Beworben“ speichert nur der Browser auf dem Handy. Werden die
  Browserdaten gelöscht, sind sie weg. Mit der PC-Version werden sie nicht abgeglichen.
- Nach 60 Tagen ohne Änderung im Repository pausiert GitHub den Zeitplan. Im Reiter Actions lässt er sich wieder einschalten.
