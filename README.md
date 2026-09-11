# Regen voor Juvita Weather

De Nederlandse V1 gebruikt KNMI `radar_forecast/2.0`. De server haalt elke vijf minuten hoogstens één nieuw landelijk bestand op en leest het eenmaal. Alle locatieaanvragen delen die run. De telefoon ontvangt alleen 25 kleine intervallen. Er staat geen KNMI-sleutel in de app.

## Lokaal uitvoeren

Python 3.10+ aanbevolen (de huidige ontwikkeltest werkt ook met 3.9).

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
# Zet KNMI_API_KEY via de shellomgeving of de secret manager van de host.
# .env.example is documentatie; de dienst laadt .env niet automatisch.
.venv/bin/uvicorn service:app --host 127.0.0.1 --port 8787 --workers 1 --no-access-log
```

Endpoints:

- `GET /health`: actualiteit, bron, laatste fout; `ready` moet waar zijn.
- `GET /v1/rain?lat=52.3676&lon=4.9041`: puntverwachting voor Amsterdam.
- `503`: geen actuele run. `422`: geen ondersteunde dekking. `429`: aanvraaglimiet.

In een Debug-simulator is `JUVITA_RAIN_API_URL=http://127.0.0.1:8787` toegestaan. Voor een toestel/productie configureer je `JuvitaRainAPIURL` in de app-Info.plist met de HTTPS-basis-URL van de eigen dienst. De app voegt `/v1/rain` toe. Zonder URL blijft de app eerlijk bij beschikbare uurwaarden of een niet-beschikbaarmelding.

## Online draaien

Er is in deze opdracht geen bestaande Weather-server aangetroffen. Een publiek HTTPS-adres is dus nog niet ingesteld. De Dockerfile is een uitvoerbare verpakking; deployment en de werkelijke capaciteit op Oracle Always Free zijn nog niet getest.

Gebruik één proces/worker, een persistent `/data`-volume, een geregistreerde gratis KNMI-sleutel als servergeheim en een HTTPS-reverse-proxy. Alleen de proxy mag de interne poort bereiken. Configureer vertrouwde proxy-IP's expliciet, schakel request-logs met coördinaten uit, en zet in de proxy een limiet op aanvragen en gelijktijdige verbindingen. De server begrenst zelf op 30 verzoeken per minuut per client. Bij meerdere processen/replica's moeten zowel ingestie als quota en requestlimieten eerst centraal gedeeld worden.

De KNMI-teller gebruikt SQLite, telt mislukte pogingen mee en stopt bij 900 API-aanvragen per uur. De normale ingestie vraagt ongeveer 24 API-aanvragen per uur. Een 429 respecteert Retry-After; zonder bruikbaar getal wacht de dienst één uur. Er worden geen betaalde providers geactiveerd. Infoplaza blijft uit tot toegang, commerciële voorwaarden, kwaliteit en kredietkosten zijn bevestigd.

## Gegevenscontrole

- Verwachtingsbestand: image1 tot image25; 700 × 765 raster.
- Projectie en hoeken uit het bestand, controle van alle vier hoeken. Geen zelfbedachte affine coëfficiënten.
- `ACCUMULATION_[MM]` in de historische test; `PRECIP_[MM]` in de live run van 11 september 2026. Beide zijn voor deze dataset accumulaties over vijf minuten.
- Kalibratie uit image1 of de eigen image: `0.01 * pixelwaarde`, nul offset. Onbekende kalibratie wordt afgewezen.
- 65534/65535 worden `null`. Ze worden nooit droog weer.
- Tijdstempel is het einde van het vijfminuteninterval. De +0-stap eindigt op de uitgiftetijd; +120 eindigt twee uur later. Er wordt geen extra vijf minuten toegevoegd.
- Hoeveelheid × 12 = mm/uur. Geen interpolatie naar nieuwe minuutmetingen. De grafiek verbindt bronwaarden met een monotone curve, zoals gevraagd in het Buienalarm-voorbeeld. Berekeningen en selectie blijven de oorspronkelijke intervallen gebruiken; droge intervallen en ontbrekende segmenten worden behouden.
- V1-regio is begrensd rond Nederland en controleert daarna de cel en echte gegevens. Dit is geen exacte landenpolygon en pretendeert geen wereldwijde dekking.
- Een run ouder dan twintig minuten wordt niet als actueel geserveerd. Bij fouten blijft de laatst geldige run bewaard.

## Testen

Download één KNMI-bestand en geef het expliciet als testbron mee:

```sh
KNMI_TEST_FILE=/absolute/path/run.h5 PYTHONPATH=. .venv/bin/pytest -q tests
```

Swift-logica, vanuit de projectmap:

```sh
swiftc Models/Weather/RainForecast.swift Models/Weather/RainChartSeries.swift Tests/Rain/main.swift -o /tmp/juvita-rain-tests
/tmp/juvita-rain-tests
```

De Debug-launchargument `--rain-chart-gallery` opent uitsluitend voor visuele controle gemarkeerde testgegevens: twee buien, lichte neerslag, ontbrekende waarden, droog, uurwaarden en verouderd. Deze ingang en gegevens bestaan niet in Release. Normaal opstarten toont uitsluitend brongegevens.

## Wat nog externe aansluiting of vervolgwerk vraagt

- Productiehosting, HTTPS, geregistreerde KNMI-sleutel en de app-URL.
- Regenpush: APNs-sleutel, toestelregistratie, beveiligde abonnementen voor opgeslagen plaatsen, centrale buiencontrole, stille uren, ontdubbeling en echte gesloten-app-test. Dit is nog niet gebouwd/actief. Oude lokale minutenaankondigingen uit uurmodellen zijn daarom uitgeschakeld; andere weermeldingen blijven bestaan.
- Duitsland/Noordse regio volgen volgens het onderzoek pas na Nederlandse validatie. De app gebruikt bestaande Apple-uurwaarden of expliciete uurhoeveelheden van de reeds aanwezige Open-Meteo-terugval als herkenbare grovere terugval; deze worden nooit als radar of als percentages weergegeven.
- Natte/droge dagen in het veld, start-/eindtijdafwijkingen, nauwkeurigheid bij kust/dekkingsranden en foutpositieve waarschuwingen zijn nog geen gevalideerde meteorologische prestatieclaims.

## Bronnen

- [KNMI-dataset](https://dataplatform.knmi.nl/dataset/radar-forecast-2-0)
- [KNMI API, limieten en sortering](https://developer.dataplatform.knmi.nl/open-data-api)
- [KNMI projectiebeschrijving, appendix A](https://cdn.knmi.nl/knmi/pdf/bibliotheek/knmipubIR/IR2005-03.pdf)
- [Historisch echt voorbeeldbestand en projectievoorbeeld](https://github.com/sogelink-research/knmi-precipitation-forecast), commit d208e9096cd3cc129884d10887184d2b13d5f562. Alleen als technische vergelijking gebruikt; geen code overgenomen.
- [Buienalarm presentatie](https://www.buienalarm.nl/nederland/amsterdam/5575)
- [Buienradar](https://www.buienradar.nl/weer/amsterdam/nl/2759794): pagina bekeken, verdere interactie afgebroken bij een betaal-/voorwaardenkeuze.
- [Swift Charts](https://developer.apple.com/documentation/charts) en [Apple grafiekselectie](https://developer.apple.com/videos/play/wwdc2023/10037/).
- [KNMI CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): bron, licentie en verwerking worden getoond. Geen claim van KNMI-goedkeuring.

## 2, 6 en 24 uur

De regentab kiest maximaal twee uur compacte radar en toont voor zes en 24 uur native uurwaarden. Als KNMI tijdelijk geen verse radar kan leveren, gebruikt de server Open-Meteo's 15-minutenneerslag als expliciete modelterugval; die blijft een echte tijdreeks met pieken en dalen en wordt als model gelabeld. De periodekeuze verandert alleen de zichtbare horizon, nooit de brontijden. Pull-to-refresh vernieuwt radar/model en het bestaande uurweer parallel. Heropenen vraagt opnieuw de compacte API op; geldige cache blijft zichtbaar. In een Debug-simulator is localhost beschikbaar na opnieuw openen, zonder launch-argument. Die standaard bestaat niet op een toestel of in Release.

Zie [GRATIS-HOSTING.md](GRATIS-HOSTING.md) voor de voorbereide gratis aansluiting en de nog openstaande accountstappen.
