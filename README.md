# Monitoring Cornwall

![Monitoring Cornwall: the map of Cornwall with its river gauges, rain gauges, storm overflows, bathing waters, buoys and power cuts, the header's drought and flood warning pills, the layers legend open, and the Seven Stones lightvessel's popup charting a week of wave height](docs/screenshot.webp)

Monitoring Cornwall shows which of the county's rivers are high and rising, which storm overflows are spilling, how clean the water is at each beach, where the power is off, what warnings are in force, and what the rain, the rivers and the sea are doing now and are forecast to do next. It brings the Environment Agency's gauges, flood warnings and bathing waters, the Met Office's weather warnings, National Grid Electricity Distribution's power cuts, South West Water's storm overflow monitors, the Regional Coastal Monitoring Programme's wave buoys and coastal weather stations, the Met Office's observations at sea, and Open-Meteo's forecasts together on one map of Cornwall, drawn from [OpenStreetMap](https://www.openstreetmap.org/). It runs at [cornwall.watch](https://cornwall.watch), a companion to [Floodwatch](https://github.com/aallan/floodwatch), which monitors the River Taw catchment in Devon at [tawriver.watch](https://tawriver.watch).

The site is a single page with no framework and no build step. The server, the poller and the map data pipeline use only the Python standard library, with readings kept in SQLite.

- [What the map shows](#what-the-map-shows): warnings, drought, power cuts, rivers and rain, storm overflows, the coast, and the background layers
- [Data sources](#data-sources)
- [Running it](#running-it): locally, and on a server
- [How it works](#how-it-works): how each feed is collected, how the forecasts are made, and how the map is built
- [Tests](#tests), [project layout](#project-layout), [contributing](#contributing) and [licence](#licence)

## What the map shows

### Warnings

Flood warnings and alerts come from the Environment Agency, which issues flood warnings (severe, and ordinary) for specific places, and flood alerts for wider areas. When any are in force in Cornwall, a banner under the header says how many of each; opening it lists them with the Agency's message, and "Show on map" zooms to the area. Each area in force is drawn on the map, red for a severe flood warning, amber for a flood warning and yellow for a flood alert, and clicking it shows the same message. When none are in force, a green pill in the header says so, and opens to say when the feed was last checked, with a link to the Agency's [Check for flooding](https://check-for-flooding.service.gov.uk/) service.

Weather warnings come from the Met Office, which issues yellow, amber and red warnings of rain, wind, snow, ice, fog, thunderstorms and extreme heat. While any that name Cornwall or the Isles of Scilly are in force or due, a second banner, in the colour of the most severe, gives the warning's title, or how many there are; opening it shows each warning's level, when it's in force, the Met Office's description and a link to the warning on the [Met Office site](https://weather.metoffice.gov.uk/warnings-and-advice/uk-warnings). The warnings aren't drawn on the map: the feed names the local authorities each covers but has no outline.

### Drought

Drought status comes from the Environment Agency's weekly [Dry weather and drought in England](https://www.gov.uk/government/publications/dry-weather-and-drought-in-england-2026-summary-reports) report, which puts each of its Areas at a stage of drought response: prolonged dry weather, drought, severe drought or recovery. Cornwall is part of the Devon, Cornwall and Isles of Scilly Area, which can be at two stages at once; in late October 2026 the parts supplied by Stithians and Drift reservoirs were in severe drought and the rest in drought. A pill in the header gives the most severe stage Cornwall is at, "in parts" when the county is split. Opening it shows each stage as the report words it, South West Water's hosepipe ban, and a link to the report. When no part of the county is at any stage and there's no ban, the pill is green and reads "No drought", and opens to say so. Both pills in the header work like menus: one opens at a time, and a click elsewhere or Escape closes it. A drought lasts months, so it's a pill rather than a banner, and stays out of the map's way.

### Power cuts

Power cuts come from National Grid Electricity Distribution (NGED), which runs Cornwall's electricity network. Each power cut with customers confirmed off is a dark disc with a yellow bolt, larger the more customers are off, named after the nearest town or village. Its popup gives the customers off and back on, the kind of fault, when it started, when power is expected back on, and the postcodes affected, with the 105 number for reporting a power cut and a link to NGED's own power cut map. There's no banner, because Cornwall nearly always has a power cut or two in force; the legend gives the count.

### Rivers and rain

Live readings come from the Environment Agency's [real-time flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference). Stations take a reading every 15 minutes, which the Environment Agency usually publishes within about half an hour, and the server checks for new ones every 5 minutes.

| Layer | Marker | Notes |
|---|---|---|
| River levels | Circle | Green within the station's typical range, red above it, pale blue below it, and grey where no range is published |
| Tidal levels | Amber diamond | Height in metres above Ordnance Datum where the station reports it |
| Rain gauges | Drop | Filled when rain fell in the last hour. Gauges are named after the nearest village |

River and tidal markers carry a small arrow when the level is rising or falling, from a straight line fitted to the last hour's readings; a change of less than 1 cm an hour counts as steady. A marker turns hollow when its station has sent nothing for three hours. Clicking one opens its latest reading and a chart of the last 24 hours, 7 days or 28 days. A river level's chart starts at zero and runs to 1.25 times the top of its typical range, or higher if the river has been higher in the last 28 days, with a dashed line at the top of the typical range and a dotted one at the record high when that fits. The axis stays the same across all three periods, so they compare by eye. Tidal charts fit the tides recorded, and rain is drawn as totals per 15 minutes, hour or day.

Rain gauges add the next 48 hours of forecast rain, hour by hour, from [Open-Meteo](https://open-meteo.com/). The level gauges at Gunnislake on the Tamar, Pillaton on the Lynher, Restormel on the Fowey and Sladesbridge on the Camel add a river flow chart: daily flow for the past week and a forecast for the next fortnight, with the spread of the forecast ensemble, against the river's normal and high flows. On the Tamar, Lynher and Fowey the chart also shows the flow measured at the river's gauging station every 15 minutes over the past week, and the forecast is scaled to start from it; the Camel's gauging station at Denby isn't measuring flow at present.

### Storm overflows

Storm overflows come from South West Water's [storm overflow activity feed](https://www.arcgis.com/home/item.html?id=cabfce76b72a4a278a33d737c0708d42), which reports whether each overflow's Event Duration Monitor shows it spilling. There are 387 in the county, so the map shows them in tiers, in one purple shaded by state:

| Marker | Meaning | Shown |
|---|---|---|
| Saturated, pulsing | Spilling now | At every zoom |
| Medium | Spilled in the last 48 hours | At every zoom, once switched on |
| Pale | Quiet: no spill in the last 48 hours | From zoom 11, once switched on |
| Hollow grey | Monitor offline | From zoom 11, once switched on |

Only the overflows spilling now are shown when the page opens; the other tiers are switched on from the legend.

Overflows at sewage treatment works, the inlet overflows and storm tanks, are drawn as diamonds, and those on the sewer network or at pumping stations as circles. In the 2025 annual returns an overflow at a works spilled for 747 hours on average, against 173 hours for the others. The type of each overflow comes from those returns.

An overflow's popup shows its spills over the last 30 days as a timeline, and its spill hours and spill count for each year from the regulatory [annual returns](https://www.arcgis.com/home/item.html?id=66fef44a4aab438991d7ce08fbc1de64).

### The coast

The map shows the Environment Agency's 90 designated bathing waters in Cornwall; the Isles of Scilly have none. Each is a square coloured by its latest annual classification, which rests on four years of samples: Excellent, Good, Sufficient or Poor. During the bathing season, May to September, the Agency forecasts each morning whether the day's pollution risk is raised, usually after heavy rain, and a square carries an amber badge when it is. A bathing water's popup shows its latest sample and charts its last 25, for E. coli and intestinal enterococci in turn, on a log scale against the Excellent standard for coastal waters: 250 and 100 per 100 ml. Bars above that standard are amber, and above the Sufficient standard (500 and 185) red. The popup links to the Agency's profile of the bathing water.

Wave buoys and weather stations report the sea and the weather around the coast. The Regional Coastal Monitoring Programme's buoys at Looe Bay, Penzance, Perranporth, Porthleven, Port Isaac and St Mary's Sound measure wave height, period and direction and the sea temperature every half hour, and its weather stations at Bude, Looe Bay, Perranporth and Port Isaac measure wind, air temperature and pressure; a site with both is one station on the map. Offshore, the Met Office's Seven Stones lightvessel, between Land's End and the Isles of Scilly, measures waves, and its E1 buoy, about 35 km south of Looe, measures wind, each hour. Every station's popup charts the last week of whatever it measures. Port Isaac's also lists the next four high and low waters, from the predictions the Regional Coastal Monitoring Programme publishes for its gauge there; tide times for the rest of the coast are discussed in [#1](https://github.com/aallan/monitoring-cornwall/issues/1).

### Background layers

The rest of the map comes from OpenStreetMap.

| Layer | OpenStreetMap source | Notes |
|---|---|---|
| County boundary | Relations [57537](https://www.openstreetmap.org/relation/57537) (Cornwall) and [158039](https://www.openstreetmap.org/relation/158039) (Isles of Scilly) | Everything outside the county is dimmed |
| Rivers | `waterway=river` and `waterway=canal` | One line per named river, with flow arrows from zoom 12. Each river ends where it meets the dimmed water outside the county. The two canals that still hold water, the Bude Canal and the Par Canal, are included |
| Streams | `waterway=stream` | Shown from zoom 12 |
| Passenger lines | `railway=rail` | The Cornish Main Line and the Atlantic Coast, Maritime, Looe Valley, Tamar Valley and St Ives Bay lines |
| Freight branches | `railway=rail` with `usage=industrial` or `freight` | The china clay lines around Par and St Blazey |
| Stations | `railway=station` and `railway=halt` | National Rail stations, each with its CRS code |
| Major roads | `highway=trunk`, `primary` or `motorway` with a one- or two-digit A-road `ref` | The A30, A38 and A39, labelled with their numbers. Slip roads are left out |

### Using the map

Every layer is on when the page opens, apart from the storm overflows that aren't spilling now. Markers grow as the map zooms in. Hovering over a river, line, road or station shows its name. Each row in the legend switches its layer on and off, and each section heading (Flood warnings, Power cuts, Live readings, Storm overflows, Waterways, Coast, Railways, Roads) switches the whole section. A layer that's off is dimmed and struck through. The page follows the system's light or dark setting, with a toggle to override it.

## Data sources

| Data | Source | Read | Licence |
|---|---|---|---|
| Flood warnings and alerts, and their areas | Environment Agency [real-time flood-monitoring API](https://environment.data.gov.uk/flood-monitoring/doc/reference) | Every 5 minutes | [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) |
| Weather warnings | Met Office [weather warnings](https://weather.metoffice.gov.uk/warnings-and-advice/uk-warnings) RSS feed for South West England | Every 5 minutes | [Met Office terms](https://www.metoffice.gov.uk/policies/tandc) |
| Drought status and hosepipe bans | Environment Agency's weekly [Dry weather and drought in England](https://www.gov.uk/government/publications/dry-weather-and-drought-in-england-2026-summary-reports) report, through the [GOV.UK Content API](https://content-api.publishing.service.gov.uk/) | Every 6 hours | Open Government Licence |
| Power cuts | NGED's [live power cuts](https://connecteddata.nationalgrid.co.uk/dataset/live-power-cuts) on its Connected Data portal | Every 5 minutes | [NGED Open Data Licence](https://www.nationalgrid.co.uk/open-data-licence) |
| River, tidal and rain gauges | Environment Agency real-time flood-monitoring API | Every 5 minutes | Open Government Licence |
| Storm overflows | South West Water's [storm overflow activity feed](https://www.arcgis.com/home/item.html?id=cabfce76b72a4a278a33d737c0708d42) | Every 5 minutes | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Storm overflow yearly totals, names and types | Event Duration Monitoring [annual returns](https://www.arcgis.com/home/item.html?id=66fef44a4aab438991d7ce08fbc1de64) | Daily | Open Government Licence |
| Bathing waters | Environment Agency [bathing water quality data](https://environment.data.gov.uk/bwq/profiles/) | Hourly, and samples when a popup opens | Open Government Licence |
| Wave buoys and coastal weather stations | Regional Coastal Monitoring Programme, through the Channel Coastal Observatory's [API](https://coastalmonitoring.org/ccoresources/api/) | Every 30 minutes | Open Government Licence |
| Offshore weather stations | Met Office observations from Seven Stones and E1, republished by NOAA's [National Data Buoy Center](https://www.ndbc.noaa.gov/) | Every 30 minutes | [NOAA terms](https://www.weather.gov/disclaimer) |
| Rain forecast | [Open-Meteo](https://open-meteo.com/) weather forecast API | When a popup opens, kept 15 minutes | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| River flow forecast | GloFAS, from the Copernicus Emergency Management Service, through Open-Meteo's [flood API](https://open-meteo.com/en/docs/flood-api) | When a popup opens, kept an hour | CC BY 4.0 |
| Measured river flow | Environment Agency [Hydrology API](https://environment.data.gov.uk/hydrology/doc/reference) | When a popup opens, kept 15 minutes | Open Government Licence |
| Mean river flows | UK [National River Flow Archive](https://nrfa.ceh.ac.uk/) | When needed, kept a week | [NRFA terms](https://nrfa.ceh.ac.uk/help/costs-terms-and-conditions) |
| Boundary, rivers, streams, railways, stations, roads, and the place names that rain gauges and power cuts are named after | [OpenStreetMap](https://www.openstreetmap.org/), through the Overpass API | Weekly | [ODbL](https://www.openstreetmap.org/copyright) |
| Basemap | Esri World Light Gray and Dark Gray Canvas | Loaded by the page | [Esri terms](https://www.esri.com/en-us/legal/terms/full-master-agreement) |

## Running it

### Locally

You'll need Python 3.10 or later, `make`, `curl` and `shasum`, and Node 22 or later for the JavaScript tests.

```bash
git clone https://github.com/aallan/monitoring-cornwall.git
cd monitoring-cornwall
make libs     # download Leaflet into site/lib and check it against libs.sha256
make data     # build the overlays in site/data
make serve    # serve the site at http://localhost:8090, polling for readings
```

The server's first poll lists the stations and writes their latest readings, so the gauges appear within a minute or two, then reads the overflows, flood warnings, weather warnings, power cuts, drought report, bathing waters and sea stations. Last, it fetches 28 days of history for every gauge, four at a time, which takes a few minutes more. Later polls take a few seconds. Once the stations are listed, a restart refreshes the list at the end of its first poll, after every feed has been read. The coastal stations need an API key; see [Settings](#settings).

`make data` takes a few minutes on a first run, most of it waiting on the public [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API) servers. Raw responses are cached in `.cache/overpass/` for a day, so a second run within that window takes seconds. Two flags change that behaviour:

```bash
python3 scripts/fetch_geodata.py --refresh   # ignore the cache and download everything again
python3 scripts/fetch_geodata.py --cached    # rebuild from the cache, however old
```

The other targets:

```bash
make poll     # run one poll of every feed, without the server
make test     # run the Python and JavaScript tests
make og       # redraw the link preview card (needs Google Chrome and make data)
make clean    # remove Leaflet, the overlays and the download cache; the readings database stays
```

### The server

Monitoring Cornwall runs as one self-contained process on a single server, and its data lives there with it. Nothing generated is committed to this repository: Leaflet and the map overlays are built on the machine that serves the site, by `make libs` and `make data`, and readings collect in `data/monitor.db`.

`serve.py` is a small threaded HTTP server. It serves `site/`, answers `/api/stations/<id>/readings?days=N`, `/api/overflows/<id>` and `/api/marine/<id>?days=N` from the database, `/api/forecast/rain/<id>` and `/api/forecast/flow/<id>` from Open-Meteo, the National River Flow Archive and the Environment Agency's Hydrology API, and `/api/bathing/<id>` from the Environment Agency, and runs the poller in a background thread; `--no-poll` turns the poller off where something else runs `python3 -m monitor.poll`. It binds to `localhost` on port 8090 by default; `--bind` and a port argument change both. Every response includes a Content Security Policy that allows scripts, styles and data from the site's own origin, plus basemap tiles from `server.arcgisonline.com`, and nothing else.

`/api/health` says whether the site is doing its job, for status pages. It answers from the files in `site/data/` and the database, never from the network, so it's quick and always returns 200. Each check is ok, warn, bad or unknown: the poller is bad if it hasn't finished a cycle in 30 minutes, every outside source is warn at most when it's late, and a check that was within its limit when the server restarted is unknown rather than a fault until it's due again. One that was already overdue stays a fault, so a server that keeps restarting can't hide one. Its warn and bad limits are in the answer. The endpoint is public, so it reports only ages, counts and states the site already shows, with no error text, versions or server details, and it isn't written to the request log.

Readings are kept indefinitely. 28 days of readings from all the county's stations take about 34 MB, so a year takes roughly 450 MB. The overflow spill log, and the sea stations' observations beyond the week the APIs keep, are built up by polling and can't be fetched again, so the database is worth backing up.

### On a server

The public site runs on an Ubuntu 24.04 server, with [Caddy](https://caddyserver.com/) in front for HTTPS. `deploy/` holds the configuration:

```
deploy/monitoring-cornwall.service       the web server and poller, as a systemd service
deploy/monitoring-cornwall-data.service  rebuilds the map overlays from OpenStreetMap
deploy/monitoring-cornwall-data.timer    runs that rebuild every Sunday morning
deploy/Caddyfile                         HTTPS for cornwall.watch, and redirects from the other names
```

The server needs about 40 MB of memory and the overlay rebuild about 160 MB, so the smallest server is enough. Point the domain's DNS at the server first, A and AAAA records for the bare name and `www`, so Caddy can get its certificates when it starts. Then, as root:

```bash
apt update && apt install -y git make curl gnupg python3 debian-keyring debian-archive-keyring apt-transport-https
curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
apt update && apt install -y caddy

useradd --system --no-create-home --home-dir /srv/monitoring-cornwall --shell /usr/sbin/nologin monitor
install -d -o monitor -g monitor /srv/monitoring-cornwall
cd /srv/monitoring-cornwall
runuser -u monitor -- git clone https://github.com/aallan/monitoring-cornwall.git .
runuser -u monitor -- make libs
runuser -u monitor -- make data

cp deploy/*.service deploy/*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now monitoring-cornwall monitoring-cornwall-data.timer
cp deploy/Caddyfile /etc/caddy/Caddyfile
systemctl reload caddy

ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443 && ufw --force enable
```

The first `make data` can take half an hour or more when the public Overpass servers are busy. Each finished query is cached, so if it gives up, running it again carries on from there. To skip the download, copy the cache from a machine that has already run `make data`, and build from it on the server:

```bash
rsync -a .cache/overpass/ root@your-server:/srv/monitoring-cornwall/.cache/overpass/
```

```bash
cd /srv/monitoring-cornwall && chown -R monitor:monitor .cache
runuser -u monitor -- python3 scripts/fetch_geodata.py --cached
```

### Settings

The service runs as the unprivileged `monitor` user and can write only to `data/`, `site/data/` and `.cache/`. Settings that don't belong in the repository go in `/etc/monitoring-cornwall.env`, readable only by root, which the service reads at start. The one it uses is `CCO_API_KEY`, the Channel Coastal Observatory's API key for the coastal stations:

```bash
install -m 600 -o root -g root /dev/null /etc/monitoring-cornwall.env
echo 'CCO_API_KEY=…' >> /etc/monitoring-cornwall.env
systemctl restart monitoring-cornwall
```

### Logs and updates

The service's log is in the journal:

```bash
journalctl -u monitoring-cornwall -f
```

To update, pull and restart. The first poll after a restart reads every feed straight away, whatever its schedule, so a change shows within a minute or two:

```bash
cd /srv/monitoring-cornwall && runuser -u monitor -- git pull && systemctl restart monitoring-cornwall
```

## How it works

`monitor/` holds the server-side code. The poller runs every 5 minutes, reading each feed in turn: the gauges, the storm overflows, the flood warnings, the weather warnings, the power cuts, the drought report, the bathing waters and the sea stations, then filling any gaps in the gauges' history. The feeds are independent, so a failure in one doesn't stop the others, and every request the poller makes gives up after two minutes, however slowly an answer arrives, so one stalled feed can't hold up the rest.

### Live readings

Once a day the poller lists the Environment Agency's level and rainfall stations within 110 km of the county, keeps those inside the county boundary or within 1.5 km of it (so the gauges on both banks of the Tamar are included), and reads each river station's published typical range. That takes one request per river station, so the refresh comes at the end of a poll, after the feeds. A range that doesn't arrive in one attempt, or once the refresh has spent 5 minutes on them, keeps the one already stored, so a slow API can't hold up the next poll or clear the colours from the map. Stations that have reported nothing in 28 days are left off the map. Some stations list an old series beside the one that replaced it, and the poller uses whichever has a reading in the last week.

Every 5 minutes it makes one request per kind of reading for the latest value from every station in England, keeps Cornwall's, and writes `site/data/live.json`, about 25 KB with every station's latest reading and state, which is everything the map needs to draw its markers. At the end of each poll, after the other feeds, it fills gaps. A station whose newest reading is more than 15 minutes ahead of what was stored has missed readings, because the server was down or because the station uploads in batches, so its history is fetched from its last stored reading, four stations at a time. `live.json` is written again once the gaps are filled. A station's history is fetched from `/api/` only when its popup opens.

### Flood warnings

Once a day the poller lists the Environment Agency's flood areas within 110 km of the county and keeps those whose county list includes Cornwall or the Isles of Scilly. Areas shared with Devon, such as the Tamar's, are listed as 'Cornwall, Devon', and the API's own county filter misses them, which is why the list is built this way; it has 84 areas. Every 5 minutes the poller reads the warnings in force across England, keeps those in Cornwall's areas, and writes them to `site/data/warnings.json`. An area's outline is fetched the first time it has a warning, simplified to about 25 m, and kept: alert areas can run to well over a megabyte as published. The Agency gives warning times without a timezone; they're read as UK clock time.

### Weather warnings

Every 5 minutes the poller reads the Met Office's RSS feed of warnings for South West England, a few hundred bytes, which covers everywhere from Gloucestershire to the Isles of Scilly. Each item's description lists the local authorities it covers, separated by commas, and when it's in force, as in 'valid from 0300 Thu 22 Feb to 1400 Thu 22 Feb'. The poller keeps the warnings that name Cornwall or the Isles of Scilly and haven't ended, reads their times as UK clock time in the year the item was published, allowing for a warning that runs over the new year, and writes them to `site/data/weather.json`. The Met Office's terms allow the feed to be used for any purpose with attribution, provided its content and links are shown as supplied, so the page shows each title and description word for word.

### Drought

Every six hours the poller finds the Environment Agency's latest weekly drought report through GOV.UK's search and content APIs, which serve it as JSON. Each year's reports are a separate series with the year in its address, so the series is found by searching for its title, and the latest report in it by the dates in the reports' titles. The report's third section has a heading for each stage of drought response, with the Areas at that stage listed beneath it, and its second lists the water companies with a temporary use ban, the formal name for a hosepipe ban. The poller keeps, word for word, the entries that name Cornwall or the Isles of Scilly and South West Water's ban, and writes them with the report's title and link to `site/data/drought.json`. A report with no stage headings at all has changed its layout, so the poller keeps the last good status rather than reporting no drought.

### Power cuts

Every 5 minutes the poller reads NGED's Live Power Cuts file, a CSV of a few kilobytes listing every unplanned power cut across NGED's four licence areas, each with a position, the postcodes affected, the customers confirmed off, predicted off and restored, and the start and estimated restoration times. NGED refreshes the file every 5 minutes. The portal's `robots.txt` asks crawlers to keep off its API but not its downloads, so the poller reads the file rather than the API. It keeps the power cuts that pass the same test as the storm overflows, inside the county or within 3 km of it and nearer to it than to Devon; postcodes alone won't do, because PL covers Plymouth and west Devon as well as east Cornwall. Like NGED's own map, it leaves out power cuts with nobody yet confirmed off, which are reports still being looked into. The file's postcode lists repeat some postcodes, which the poller keeps once each, and its times have no timezone and are read as UK clock time. The power cuts in Cornwall go to `site/data/powercuts.json`.

### Storm overflows

The overflow feed reports each overflow's current state and only its most recent spill, so the spill history is built up by polling. Every 5 minutes the poller reads all of South West Water's overflows in one request, about 380 KB, and for each of Cornwall's compares the latest spill with the last one stored. A new start time is a new spill, and the same start time with the overflow now quiet closes the open one. A spill that starts and ends entirely between two polls is still caught, because the feed keeps it as the latest event until the next one, but if two spills happen between polls the earlier is missed. The log starts when the server first runs, so the 30-day panel fills in over its first month. After each poll the server writes `site/data/overflows.json`, about 60 KB, for the markers; an overflow's log and yearly totals come from `/api/overflows/<id>` when its popup opens.

An overflow counts as Cornish if it's inside the county boundary. Outfalls often sit offshore, beyond the low-water line, so one outside the boundary still counts if it's within 3 km of it and nearer to Cornwall than to Devon or Plymouth. That takes in the outfalls in Cawsand Bay and on the Cornish side of the Tamar, and leaves out Plymouth's. Once a day the poller refreshes the list, and reads names, asset types and yearly totals from the annual returns, matching rows to overflows by permit ID.

### Bathing waters and sea stations

Every hour the poller reads all of Cornwall's bathing waters from the Environment Agency's bathing water quality API in one request, with each one's sampling point, latest classification, pollution risk forecast and sample, and writes `site/data/bathing.json`. A forecast is shown until it expires, so outside the season none is. A bathing water's last 25 samples come from `/api/bathing/<id>`, which the server fetches from the Agency when a popup asks and keeps for six hours.

Every 30 minutes it reads the offshore stations' observation files from NOAA's National Data Buoy Center, which republishes the Met Office's hourly reports, and the coastal stations from the Channel Coastal Observatory's API. The API needs a key issued for the site's domain, which the server reads from the `CCO_API_KEY` environment variable and sends with the domain as the `Referer`; without a key the coastal stations are skipped. The poller lists the API's sensors within 3 km of the county and nearer to Cornwall than to Devon that have reported in the last month, the same test the overflows use, takes each one's position from the API, and fetches up to a week of history the first time it sees a sensor and only what's missing after that. Where a Cornish site publishes tide predictions, which today means Port Isaac, the poller reads the next 48 hours of them and keeps the high and low waters, asking again once fewer than 36 hours are held. `site/data/marine.json` holds each station's latest value of everything it measures, and `/api/marine/<id>` returns up to 28 days for the popup charts.

### Forecasts

Forecasts are fetched by the server when a popup asks for one, so visitors' browsers only ever talk to the site itself. Rain forecasts are kept for 15 minutes and flow forecasts for an hour, and if Open-Meteo can't be reached the last good answer is served.

Flow forecasts come from [GloFAS](https://global-flood.emergency.copernicus.eu/), the Copernicus global flood model, through Open-Meteo's flood API. GloFAS routes rivers on a grid of cells about 5 km across, and at that scale a Cornish river often runs through the cell next to its gauge rather than the one under it. `scripts/calibrate_flow.py` reads the model's 2015–2024 flows in the 25 cells around a National River Flow Archive gauging station and lists those whose mean flow is closest to the gauged mean; the chosen cell for each river is in `monitor/forecast.py`. The model's flows in that cell are scaled so their long-run mean matches the gauged mean, which the server reads from the NRFA and keeps for a week. The normal flow line is that mean, and the high flow line is the flow the scaled model exceeds one day in ten. GloFAS smooths peaks, so its own one-in-ten flow is a fairer mark for its forecasts than the gauged one.

In the Tamar's cell the model has about half the river's gauged flow, so its flows are doubled; after scaling, the model's low and high flows match the gauged record to within 7%. The Fal was tried and left out, because the forecast for its cell runs far below anything in the model's own history there.

### Measured flow and the scaled forecast

The flow measured at the same gauging stations comes from the Environment Agency's Hydrology API, a reading every 15 minutes, and is kept for 15 minutes. The API gives its times in UTC without saying so: the Fowey's flow at Restormel and its level on the flood-monitoring API, which does mark its times as UTC, peak at the same minute. Recent readings are provisional, and any the Agency has marked as suspect are left out. Set beside the measured flow, the model can be well short of the river. In the last week of October 2026, as the rivers fell after heavy rain, the Tamar's measured flow was about six times the model's, the Lynher's two to three times, and the Fowey's about one and a half.

So where the flow is measured, the forecast is scaled by the ratio of the measured to the modelled flow on the most recent full day with at least half a day of readings, looking back no more than two days, and runs on from the latest measured flow. The model's error lies mostly in the river's falling flow between storms: after scaling to the long-run mean it gets the rivers' high flows about right, and over that last week of October the Tamar's ratio held between 5.3 and 8.6 while the river fell from 51 to 12 m³/s. So for each day ahead, the lowest flow the forecast has reached so far is multiplied by the ratio, and anything above that lowest point, a rise from rain, is added at the model's own size; the top and bottom of the ensemble's range are treated the same way. On the Tamar, with a ratio of 6.4, this turns a forecast of 1.4 m³/s tomorrow into 9.1, and keeps the wettest of the ensemble's forecasts for 13 November at 19 m³/s rather than 88. A ratio below 0.1 or above 20 points to a fault on one side or the other and isn't used. The chart's caption gives the ratio, and the model's own flow for the past week stays on the chart, fainter, so the gap between the two shows.

### Loading the map

The map opens on mainland Cornwall and the Isles of Scilly at the closest zoom that shows both. The legend can sit over open sea and over a small corner of the mainland, usually the Rame peninsula, but not over Scilly or the rest of the county. Where both won't fit at zoom 9 or closer, on a phone or in a smaller window, it opens on the mainland alone, at the closest zoom that shows it. Each layer of the map draws as soon as its file arrives, without waiting for the others. Streams, the largest overlay, load the first time the map is zoomed in far enough to show them.

### Building the overlays

`scripts/fetch_geodata.py` queries Overpass for the county boundary, coastline, waterways, railways, stations, major roads and place names, and writes simplified GeoJSON to `site/data/`, along with a `meta.json` that records when the data was downloaded. It also writes `data/places.json`, the towns, villages and hamlets that rain gauges and power cuts are named after, and `data/neighbours.geojson`, the outlines of Devon and Plymouth that the poller uses to tell Cornish overflows, power cuts and sea stations from theirs.

Queries select Cornwall by relation ID. The UK county is tagged `Kernow / Cornwall`, and a query on the name `Cornwall` returns Cornwall, Ontario.

OpenStreetMap draws river centrelines down the middle of each estuary to the open sea, which on a map reads as a river flowing across open water. The county boundary follows the low-water line, so it runs up the lower reaches of most estuaries, and the map dims everything outside it. Each river is trimmed where it leaves the boundary, which ends it where it meets that dimmed water. The Fal, for example, ends just above King Harry Ferry rather than running down Carrick Roads to Falmouth Bay.

The Tamar works differently, because its centreline is the boundary. The area query misses most of it, so the script fetches it by name along its whole valley. It never leaves the boundary, so it ends at its tidal limit instead: its `tidal=yes` ways are dropped, and it is cut where it crosses `natural=coastline` at Gunnislake weir.

Railway ways are classified by line name, then by `usage` tag. Heritage and tourist railways are left off the map, as are yards, sidings and crossovers.

## Tests

`make test` runs both test suites, which use only Python's `unittest` and Node's built-in test runner, so there's nothing to install beyond Python 3.10 or later and Node 22 or later. The Python tests cover the poller and its order, the time limit on requests, the spill log, flood warnings, weather warnings, drought status, power cuts, forecasts, measured flow and the forecast's scaling ratio, bathing waters, the sea stations, geometry, the health report with healthy, late, stopped and broken data, and the server's endpoints and headers; each runs against a temporary database, with the Environment Agency, GOV.UK, the Met Office, NGED, South West Water, Open-Meteo, NRFA, NOAA and the Channel Coastal Observatory replaced by fixed responses, several of them trimmed copies of real ones in `tests/fixtures/`, so they need no network. The JavaScript tests load the page's scripts into a sandbox and check the chart arithmetic, the scaling of the flow forecast, the escaping, the tooltip text, the wording of power cut popups and the drought pill. GitHub Actions runs `make test` on every push to `main` and every pull request, on Python 3.10 and 3.13.

## Project layout

```
serve.py                  HTTP server for site/ and /api/, and the poller thread
monitor/poll.py           the 5-minute poll cycle
monitor/ea.py             Environment Agency client: stations, latest readings, history
monitor/live.py           writes site/data/live.json
monitor/health.py         /api/health: whether each feed is up to date, from local data
monitor/floods.py         Environment Agency flood warnings and alerts, and their areas
monitor/weather.py        Met Office weather warnings for Cornwall
monitor/drought.py        Environment Agency drought status and hosepipe bans for Cornwall
monitor/powercuts.py      NGED's live power cuts in Cornwall
monitor/overflows.py      South West Water storm overflows: list, spill log, annual totals
monitor/bathing.py        Environment Agency bathing waters: classifications, forecasts, samples
monitor/marine.py         offshore and coastal stations: Met Office reports via the NDBC, and the CCO's buoys
monitor/forecast.py       rain and river flow forecasts, measured flow and the forecast's scaling ratio
monitor/net.py            HTTP requests with a time limit on the whole answer
monitor/cache.py          fetching popup data on demand, with an in-memory cache
monitor/db.py             SQLite schema and connection
monitor/geo.py            boundary geometry shared with the overlay builder
scripts/fetch_geodata.py  OpenStreetMap to site/data/*.geojson, data/places.json and data/neighbours.geojson
scripts/calibrate_flow.py finds the GloFAS cell that carries a river past an NRFA gauge
scripts/og_image.py       draws site/img/og-image.png, the link preview card, with headless Chrome
libs.sha256               checksums for the downloaded Leaflet files
site/index.html           the page
site/css/style.css        layout and theme, light and dark
site/js/map.js            basemap, boundary mask, overlays, markers, legend and the opening view
site/js/stations.js       gauge, overflow, bathing water and sea station popups and their charts
site/js/floods.js         the flood warning banner and header indicator
site/js/weather.js        the Met Office weather warning banner
site/js/drought.js        the drought pill in the header and its panel
site/js/powercuts.js      power cut tooltips and popups
site/js/app.js            tab routing and the status line
site/js/utils.js          escaping, formatting and the theme toggle
site/img/                 the favicon and the link preview card
tests/                    Python tests (unittest), one file per module, and fixtures/
tests/js/                 JavaScript tests (node --test)
deploy/                   systemd units and Caddy configuration for a server
docs/                     the screenshot at the top of this file
```

## Contributing

Bug reports, corrections and pull requests are welcome; [CONTRIBUTING.md](CONTRIBUTING.md) covers setup and conventions. Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).

## Licence

The code is released under the [MIT licence](LICENSE).

The map data is © OpenStreetMap contributors, available under the [Open Database Licence](https://www.openstreetmap.org/copyright). This uses Environment Agency flood and river level data from the real-time data API (Beta), available under the [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Storm overflow activity is © South West Water, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and the overflow annual returns are © Environment Agency copyright and/or database right, under the Open Government Licence. Weather and river flow forecasts are from [Open-Meteo](https://open-meteo.com/), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with river flows generated using Copernicus Emergency Management Service information. Mean river flows are data from the UK National River Flow Archive. Measured river flows are Environment Agency data from the Hydrology API, under the Open Government Licence. Bathing water data are © Environment Agency, under the Open Government Licence. Power cut data is from National Grid Electricity Distribution, under the [NGED Open Data Licence](https://www.nationalgrid.co.uk/open-data-licence): Supported by NGED Open Data. Drought status is from the Environment Agency's weekly reports on GOV.UK, Crown copyright, under the Open Government Licence. Weather warnings are the Met Office's, and contain public sector information licensed under the Open Government Licence v3.0. Offshore observations are the Met Office's, as republished by NOAA's National Data Buoy Center. Real time data from the wave buoys and coastal weather stations are from the Regional Coastal Monitoring Programme, made freely available under the terms of the Open Government Licence; they are real-time data and are not quality-controlled. Basemap tiles are © [Esri](https://www.esri.com/). [Leaflet](https://leafletjs.com/) is released under the BSD 2-Clause licence.
