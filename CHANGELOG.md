# Changelog

## 1.4.1 — 2026-12-16

Everyday source expansion, clean index, and search polish.

### Sources & content

- Added **27 everyday sites** (768 documents) and refreshed the **Reddit Communities** source (368 posts), bringing the index to **176 sources / 19,475 documents** (12,929 text pages, 2,119 videos): The Independent, Euronews, France 24, Deutsche Welle, ABC News, Los Angeles Times, Politico, TNW, Slashdot, New Scientist, Smithsonian Magazine, Phys.org, Literary Hub, Minimalist Baker, Half Baked Harvest, RecipeTin Eats, Smitten Kitchen, ESPN, SB Nation, Runner’s World, Deadline, TheWrap, NME, Consequence, Car and Driver, Jalopnik, and The Drive.
- Added **6 curated video sources** (287 films and clips) from ethical studios and platforms, bringing the index to **182 sources / 19,762 documents** (12,929 text pages, 2,406 videos); ordinary searches remain filtered.

### Search polish

- `run_server()` now warms the spelling vocabulary and related-search caches in a background thread so typo corrections and related-search chips appear quickly after startup.
- Related searches and spelling corrections now cover the new sources and remain available in encrypted private search.
- Rebuilt **Lemph Browser 1.4.1** for Linux, Windows, and Android (`versionCode` 7 / `versionName` 1.4.1) and refreshed setup artifacts.
- Removed unused search URL parameters from the desktop and Android private-mode routing.

## 1.4.0 — 2026-12-16

Private browsing, encrypted search, more sources/images/videos, and faster search.

### Private browsing & encrypted search

- Added a **private browsing button** to Lemph Browser desktop and Android toolbars. Private mode turns the whole browser dark, opens a private new tab, forces HTTPS-only + ad/tracker blocking, uses a separate/cleared private session, skips history/session/download-list writes, and restores the normal session when turned off.
- Added the private new-tab panel with **Private browsing mode**, **All data encrypted**, **Suggested ad blocker**, and **Encrypted search** cards. **No proxy suggestions or third-party proxy list are bundled.**
- Added **client-side encrypted private search**: private browsers navigate to a query fragment that `static/app.js` reads, strips, and encrypts with the server's RSA-OAEP SHA-256 public key via WebCrypto; requests go to `/api/search/private` (GET `?p=` or POST) and query text never appears in request URLs or server logs. Server keys live in `private_search_key.pem` (`0600`) and the private endpoint is redacted from request logs. Suggestions/weather lookups are paused for encrypted private results.
- Added private-mode URL routing in Rust (`normalize_private_input`, `private_search_url`, `private_search_from_url`, `toggle_private`) and Android (`privateSearchUrl`, `normalizePrivateInput`, `privateSearchFromUrl`, private toolbar button), with a dedicated WebKit context for desktop private tabs.
- Search filters restricted sources from ordinary totals, facets, and results.
- Added **Related searches** chips to Lemph results (data-driven from official sitelinks, title/tag keyphrases, and topic co-occurrence, validated against the FTS index).
- Added **spelling correction**: unknown words are matched against an index vocabulary; typo queries such as `yotube` → `youtube` automatically show corrected results with a “Showing results for …” notice.
- Search queries use `docs_fts CROSS JOIN docs` to force FTS-first evaluation and keep searches in milliseconds.

### Search expansion

- Added **21 sources**, bringing the index to **149 sources / 18,676 documents** (12,622 text pages, **2,119 videos**).
- **OpenAlex**: 1,664 recent open scholarly works with reconstructed abstracts and citations.
- **Wikimedia Commons** (359 images) and **Openverse** (399 images): freely licensed images with thumbnails, attribution, and licenses for the Images tab.
- **18 new feeds**: TechRadar, BleepingComputer, Krebs on Security, Neowin, Windows Central, PhoneArena, GSMArena, Rock Paper Shotgun, Destructoid, Nintendo Everything, Push Square, IndieWire, /Film, Cookie and Kate, Pinch of Yum, ELLE Decor, Veranda, and Domino.
- Expanded YouTube from 88 to **108 search topics** and 1,893 to **2,119 videos** across 25 channels.

### Lemph Browser 1.4.0

- Rebuilt Linux, Windows, Android (`versionCode` 6 / `versionName` 1.4.0), and setup artifacts; `/api/app/update` now reports 1.4.0 so 1.3.0 installations show an update notice.
- Added new model/API tests for private input routing, forced private privacy config, encrypted search key/decrypt round-trip, and GET/POST private search (40 Python tests + 15 Rust tests).

### Gallery and docs

- Added private browsing panel screenshot to the hidden `/screenshots` gallery, and updated docs/changelog/counts.

## 1.3.0 — 2026-12-16

- Expanded the live index to **128 sources / 15,463 documents** (10,242 text pages, 1,893 videos).
- Rebuilt Linux, Windows, Android (`versionCode` 5 / `versionName` 1.3.0), and setup artifacts with 1.3.0 release metadata.
- `/api/app/update` reports 1.3.0 so 1.2.0 installations show an update notice.
- Added API tests covering search, suggestions, previews, images, official cards, and source filtering (39 Python tests total).
- Updated README, browser README, public version labels, and changelog.

## 1.2.0 — 2026-12-16

Everyday search expansion and daily utility features.

### Search

- Added **56 new daily-use websites**, expanding the public index from 71 to **127 sources** and from 12,660 to **15,126 documents** (10,242 text pages, 1,893 videos).
- **News & money**: Fox News, The Washington Post, Axios, Newsweek, TIME, Bloomberg, The Economist, The Hill, CNBC, MarketWatch, NerdWallet, Fortune, Forbes, The Motley Fool, and Business Insider.
- **Tech & how-to**: Gizmodo, Mashable, ZDNET, MakeUseOf, Digital Trends, Tom’s Hardware, Android Authority, and The Register.
- **Health**: Prevention, Women’s Health, STAT News, Medical Xpress, and ScienceDaily Health.
- **Food & recipes**: BBC Good Food, Delish, Epicurious, Budget Bytes, Skinnytaste, Love and Lemons, Spend With Pennies, and The Pioneer Woman.
- **Reviews, sports, entertainment, travel & home**: Wirecutter, Sports Illustrated, Sky Sports, Yahoo Sports, MLB.com, Variety, The Hollywood Reporter, Rolling Stone, Billboard, IGN, GameSpot, Eurogamer, Condé Nast Traveler, The Points Guy, Skift, Architectural Digest, Country Living, House Beautiful, Good Housekeeping, and Family Handyman.
- Expanded **Stack Exchange** from 6 to **18 communities** and 150 to **450 Q&As**, adding Cooking, Home Improvement, Gardening, Travel, Personal Finance & Money, Parenting, Fitness, Motor Vehicles, Outdoors, Pets, Lifehacks, and Coffee.
- Updated official site cards to **165** (with sitelinks for every new source), added source accent colors in light and dark themes, and raised relevance boosts for practical sources such as Wirecutter, NerdWallet, The Points Guy, and recipe sites.

### Daily instant answers

- **Weather card**: queries like `weather London`, `forecast Tokyo`, or `London weather` show current conditions (temperature in °C/°F, feels-like, humidity, wind), a three-day high/low/rain forecast, and Open-Meteo attribution. Backed by a new cached `/api/weather` endpoint.
- **Calculator**: safe recursive-descent arithmetic parser (no `eval`) for expressions and percentages such as `2+2*3`, `15% of 80`, `20% off 120`, and `(10+5)/3`; date and phone-like inputs are ignored.
- **Unit conversion**: length, weight, volume, temperature, and time conversions such as `10 km to miles`, `72 F to C`, and `2 cups to ml`.
- Added daily examples (`weather London`, `15% of 80`, `10 km to miles`) to Lemph and Lemph Browser start pages, plus responsive card styling matching the classic light/dark interface.
- Added `/api/weather` validation/cache/error tests (38 Python tests total).

### Lemph Browser 1.2.0

- Rebuilt desktop Linux, Windows, Android (`versionCode` 4 / `versionName` 1.2.0), and setup artifacts with the 1.2.0 release metadata and updated start-page examples.
- `/api/app/update` now reports 1.2.0, so 1.1.1 installations show an update notice.

### Gallery and docs

- Added a live Weather card screenshot to the hidden `/screenshots` gallery (40 screenshots total) and updated gallery copy for 127 sources and instant answers.
- Updated README, browser README, and public pages.

## 1.1.1 — 2026-12-15

Feature, privacy, and search-coverage update for Lemph and Lemph Browser.

### Search

- Expanded the public index from 51 to **71 sources** and from 11,940 to **12,660 documents**.
- Added **f34rless.dev** with every page from its sitemap (home, about, accessibility, art and all eight Yuna artwork pages, colophon, contact, credits, lab, languages, links, privacy, all five projects, services, and support), including artwork/project images for the Images tab.
- Added Wikibooks textbooks plus 18 news, tech, gaming, entertainment, food, health, and travel sources: MacRumors, 9to5Mac, 9to5Google, Android Police, Android Central, Sky News, The Atlantic, BBC Sport, GamesRadar+, Nintendo Life, Collider, Den of Geek, Bon Appétit, Healthline, Taste of Home, Nomadic Matt, XDA Developers, and How-To Geek.
- Added 20 official site cards for the new sources (109 total) and source accent colors in light and dark themes.

### Lemph Browser 1.1.1

- **Passwords page** (`lemph://passwords`) with a local AES-256-GCM encrypted vault (`ring` on desktop, JCA on Android), password generator with strength meter, show/hide/copy/edit/delete, and search.
- **Login autofill**: login pages get an **Autofill password** button. Matches require the exact saved scheme, host, and port, and filling always asks for confirmation in a native dialog (GTK / Win32) or Android AlertDialog.
- **In-app update checks**: new `/api/app/update` endpoint plus toolbar **Update** button, Settings **Check for updates** status/button, and a new-tab update pill; each links to the matching platform download page.
- Version bumped to **1.1.1** for Linux, Windows, and Android (`versionCode` 3); rebuilt setup files and `lemph-browser-android-1.1.1.apk`.
- Android app now embeds the Passwords page, encrypted vault, vault bridge commands, and confirmation dialog alongside the shared UI.
- Added 15th Rust unit test covering vault roundtrip, tamper fail-closed behavior, and origin+scheme matching; added server tests for `/api/app/update` semver comparison and CORS.

### Gallery and docs

- Added a Passwords page screenshot to the hidden mobile-friendly `/screenshots` gallery (39 screenshots total) and refreshed its feature list and source counts.
- Updated README, browser README, and public pages for 1.1.1, 71 sources, encrypted passwords, and update checks.

## 1.1.0 — 2026-12-15

First stable release of Lemph Browser and the matching Lemph search engine.

### Search

- Expanded the public index to **40 sources**: added NPR, TechCrunch, WIRED, Al Jazeera, The Guardian, Space.com, CBS Sports, NASA Image Library, Wikivoyage, TheMealDB, Art Institute of Chicago, Steam, Stack Exchange, and TVmaze.
- Expanded YouTube coverage to 68 topics and 13 channels, with watch-page metadata for the top 300 videos.
- Added a **Watch on YouTube** fallback under embedded videos and in the preview actions.
- Added 14 official site cards for the new sources, bringing the total to 64.
- Added quick links for **Recipes** and **Travel** to the Lemph Browser new-tab page and the site footer version label.

### Browser and downloads

- **Lemph Browser 1.1.0** for Linux, Windows, and Android; Android `versionCode` 2.
- Windows and Linux setup files install into standard system locations by default (`C:\Program Files\Lemph Browser` and `/opt/lemph-browser`) with settings kept in per-user profile folders, system launchers, and an uninstaller.
- Updated Android APK filename to `lemph-browser-android-1.1.0.apk`.

### Security, privacy, and extension store

- Added built-in ad blocking and tracker blocking with local blocklists, hidden ad slots, and a toolbar shield showing blocked requests per page.
- Added HTTPS-only mode (HTTP to HTTPS upgrades, mixed content blocking on Android, secure-connection lock state) and privacy toggles in Settings.
- Restricted external pages to only URL, favicon, shortcut, and privacy IPC messages.
- Added the public extension store at `/extensions` and `/api/extensions`, with four checked bundles: Lemph Page Tools, YouTube Focus, Reading Comfort, and JSON Formatter.
- Added extension checks (fields, file paths, size limits, risky script patterns, manifest consistency, SHA-256 checksum) plus one-click store install in desktop and Android apps.
- Expanded YouTube to 86 topics, 25 channels, 1,893 videos, and top comments for 85 videos; added comments to the preview dialog.
- Added 11 more sources (The New York Times, NBC News, CBS News, CNET, Engadget, PC Gamer, Polygon, Pitchfork, Slickdeals, Cleveland Museum of Art, Open Food Facts) and 25 more official cards, bringing the index to 51 sources and 11,940 documents.

### Cleanup

- Updated the screenshot gallery with refreshed desktop, search, video, image, setup, and downloads-page screenshots.
- Removed the last stale About references from docs and refreshed the README files.
