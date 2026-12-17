# Lemph

**Search the web for results, images, videos, news, shopping, books, and more.** Lemph is a small, fast, self-hosted search engine over a hand-crawled index, with a classic Google- and DuckDuckGo-style interface: a clean home page, a search bar, All / Images / Videos result tabs, blue links, green URLs, and bold matched terms. Internally the project and archive metadata use the name “Lemph Engine”; the public product is **Lemph**.

- Public site (live): **<https://lemph.stary.lol>**
- Shelf snapshot (2026-12-17 02:47 UTC, v1.4.1): **20,097 documents across 190 sources** (12,983 text pages, 2,741 videos; 768 new documents across 27 everyday sites, 368 Reddit community posts, and 622 additional video clips) — **2,119 YouTube videos** across 108 search topics and 25 channels, 1,664 OpenAlex scholarly works, 790 TheMealDB recipes, 485 TVmaze shows, 450 Stack Exchange Q&As across 18 communities, 399 Openverse images, 360 NASA images, 359 Wikimedia Commons images, 301 Guardian stories, 300 Economist stories, plus world news, science, books, food, sports, entertainment, automotive, tech, gaming, travel, home, and reference reporting across the full 190-source shelf, ~17.5 MB compressed + manifests

No third-party Python packages are required — the app uses only the Python 3.14 standard library.

> [!tip] Lemph Browser (desktop)
> `browser/` is **Lemph Browser** — a native **Rust desktop browser for Linux and Windows** plus a native **Android app**, built around the Lemph search engine: vertical tab sidebar with tab names/favicons and drag-to-reorder, omnibox with Lemph search, a Lemph Search new-tab page with recent pages, daily weather/calculator/unit instant answers, related searches with spelling fixes, a private browsing mode with encrypted search and dark UI, an encrypted password vault with generator and login autofill, in-app update checks, built-in ad and tracker blocking, HTTPS-only mode, bookmarks, downloads UI, lightweight local extensions (content scripts/styles), history, settings (search URL, theme, sidebar, session restore, custom new tab), and dark/light/system themes. See [`browser/README.md`](browser/README.md) for build instructions and the mobile-friendly screenshot gallery at **`/screenshots`**. It is a separate app and does not affect the web service.

---

## What it does

- **190 crawled sources** across everyday news, money, tech, health, recipes, shopping, travel, home, entertainment, sports, knowledge, AI docs, platforms, code, packages, communities, games, books, scholarly works, and free image archives — including 27 new everyday sites in 1.4.1 across world news, science, books, food, sports, entertainment, and automotive coverage, plus additional community and video sources.
- **Hybrid ranking**: SQLite FTS5 BM25 (title, summary, text, tags) blended with title coverage, phrase presence, and a mild source-authority prior.
- **Query features**: prefix terms, quoted phrases, multi-word AND with automatic relaxed OR fallback when nothing matches every word, source facets, filter by source, sort by relevance or recency, and pagination.
- **Classic search interface (v1.1)**: white/charcoal Google- and DuckDuckGo-style layout with system fonts — centered **Lemph** logo, pill search bar, “Lemph Search” and “I’m Feeling Curious” buttons, and plain text example links on the home page. No hero marketing, gradients, custom display fonts, or card shelves. The search area, suggestion menu, and pages follow light/dark mode (including live OS theme changes and the Lemph Browser theme setting).
- **Familiar results page**: sticky header with logo + search box, tabs (**All, Images, Videos**), `About N results (0.03 seconds)` count, sort selector, classic result entries (blue title, green breadcrumb URL, favicon, bold matched terms, meta line, `Read page` preview), numbered pagination, and a clean empty-results page. The Sources filter panel and extra tab groups were removed to keep the page close to Google/DuckDuckGo.
- **Daily instant answers**: typed queries get practical cards above the results — `weather London` or `forecast Tokyo` shows current conditions and a three-day forecast (server-side `/api/weather`, Open-Meteo, 10-minute cache), arithmetic and percentages like `2+2*3`, `15% of 80`, or `20% off 120` use a safe client-side parser, and unit conversions like `10 km to miles`, `72 F to C`, or `2 cups to ml` cover length, weight, volume, temperature, and time. Dates, phone numbers, and non-math queries are ignored.
- **Private browsing mode (Lemph Browser)**: a toolbar mask button switches the whole browser to dark mode and opens a fresh private tab whose start panel shows **Private browsing mode**, **All data encrypted**, **Suggested ad blocker**, and **Encrypted search** (no proxies are bundled). Private tabs use a separate WebKit data directory, skip history/session/download-list persistence, force HTTPS-only and ad/tracker blocking, restore the normal session when toggled off, and clear private WebView data on exit. Search queries from private tabs are carried only in a URL fragment that is read and stripped client-side, then **RSA-OAEP encrypted** in WebCrypto and sent to `/api/search/private`; query text is never placed in a request URL or access log, suggestions/weather network lookups are paused in private results, and the server log redacts the private endpoint. Android has the same toolbar button, dark private session, start-page panel, encrypted search routing, and private data clearing.
- **Related searches and spelling fixes**: results pages show a **Related searches** section of clickable query chips derived from official sitelinks, indexed title/tag keyphrases, and source-diverse topic co-occurrence, validated against the live index. Misspelled words are corrected against an index vocabulary and official names (`yotube` → `youtube`, `gogle` → `google`, `pythn` → `python`); when a typo has no results, Lemph automatically runs the corrected query and shows “Showing results for youtube.” with a link to the corrected search.
- **Image results**: the Images tab shows a responsive image grid pulled from crawled thumbnails, licensed media, and cover art — f34rless.dev artwork, Wikimedia Commons, Openverse, NASA, Open Library, Apple Store/iTunes, recipes, and news images. Clicking an image opens the in-place Lemph preview with the image and `Open original page`.
- **Official site results for navigational queries**: 214 official cards cover every crawled site and brand plus major shopping and destination sites (Costco, Home Depot, Lowe’s, IKEA, Nike, Etsy, Wayfair, GameStop, Sephora, Walgreens, CVS, Whole Foods, Trader Joe’s) (`youtube`, `github`, `reddit`, `wikipedia`, `f34rless`, `wikibooks`, `npr`, `the guardian`, `space.com`, `steam`, `wikivoyage`, `stack exchange`, `amazon`, `walmart`, `netflix`, `spotify`, `google`, `microsoft`, `instagram`, `tiktok`, and more), showing the official homepage first with sitelinks followed by organic results.
- **Read pages in place**: `Read page` opens a centered modal with the actual crawled page content — articles, docs, READMEs, package guides, discussions, and video descriptions — plus an **Open original page** action.
- **Playable YouTube**: Video results cover 108 topics and 25 channels (2,119 indexed videos; watch-page metadata for the top 300; top comments on 85 videos) with thumbnails, duration badges, channel, views, and date; `Play` opens the embedded YouTube player (`youtube-nocookie.com`) with top comments, a `Watch on YouTube` fallback below the player, and the action row.
- **Actual linked articles**: Hacker News and Reddit link posts fetch the linked public page and index its readable text and Open Graph image, so deep article content is searchable and readable in the preview.
- **Search suggestions**: browser-style autocomplete dropdown with keyboard navigation.
- **Dark/light theme**, no custom web fonts, responsive mobile layout (tabs and source filters scroll horizontally), OS theme default, `localStorage` persistence.
- **Browser search engine support**: `<link rel="search">` in the page head plus `/opensearch.xml` (ShortName `Lemph`, 16/32px PNG icons, `moz:SearchForm`, suggestions URL) so browsers can add Lemph. `/browser` is a plain setup page with a copyable search URL (`https://lemph.stary.lol/search?q=%s`) and steps for Firefox, Chrome/Brave/Edge/Opera, and Safari. OpenSearch Suggestions 1.1 autocomplete is served at `/api/suggest/opensearch?q=`, so Firefox can show Lemph suggestions in the address bar.
- **Remote archive + metadata** (internal): every source is published as a gzipped JSONL shard and a manifest (record count, bytes, SHA-256, crawl time, endpoints, notes); one catalog rolls them up; startup restores an empty local index from the archive.
- **Public-safe stats**: `/index` redirects to `/`; `/api/stats` and `/api/health` return only public fields (version, counts, sources, update time). The screenshot gallery lives at `/screenshots` with `noindex` headers and is no longer linked from the main website. Storage layout, paths, host details, manifest notes, database sizes, and service names are **not** exposed on any public page or API response.
- **Extension store**: `/extensions` lists checked browser extensions from `extensions/catalog.json`, with `/api/extensions` and `/api/extensions/<id>` returning metadata and bundles (`Access-Control-Allow-Origin: *` for the browser’s internal install flow). Packages are checked for fields, paths, sizes, risky script patterns, manifest consistency, and SHA-256 checksums.

---

## Sources

| Slug | Source | Category | What is crawled |
| --- | --- | --- | --- |
| `wikipedia` | Wikipedia | Knowledge | Full plain-text extracts for ~66 computing/science/culture seeds |
| `linux` | Linux Docs | Knowledge | Arch Wiki pages, kernel.org docs, man7 pages |
| `mdn` | MDN Web Docs | Knowledge | Structured `index.json` docs from MDN search seeds |
| `arxiv` | arXiv | Knowledge | Recent cs.AI/LG/CL/SE/CR/RO/DC papers via the export API |
| `openai` | OpenAI / ChatGPT | AI | Markdown guides, API reference, cookbook, Codex/ChatGPT docs |
| `anthropic` | Claude / Anthropic | AI | Claude developer docs from `docs.anthropic.com/llms.txt` |
| `huggingface` | Hugging Face | AI | Most-downloaded models + top 70 model cards |
| `vercel` | Vercel | Platforms | Vercel Markdown docs + Next.js App Router docs |
| `cloudflare` | Cloudflare Docs | Platforms | Product docs from Cloudflare `llms.txt` indexes |
| `github` | GitHub | Code | High-star repositories across AI, web, Linux, CLI, data, security + top 200 READMEs |
| `stackoverflow` | Stack Overflow | Code | High-voted questions by tag via the Stack Exchange API |
| `npm` | npm | Packages | Popular packages from registry search + top 130 jsDelivr READMEs |
| `pypi` | PyPI | Packages | Top packages by downloads + curated AI/web packages, full descriptions |
| `docker` | Docker Hub | Packages | Official and popular community images with pull counts and descriptions |
| `crates` | crates.io | Packages | Most-downloaded Rust crates + detail metadata |
| `hackernews` | Hacker News | Community | Top/recent stories, Ask/Show HN, + readable text of the top 140 linked articles |
| `reddit` | Reddit | Community | Recent top posts (Arctic Shift archive, PullPush fallback) + text of top 55 linked articles |
| `youtube` | YouTube | Community | 86 search queries + 25 channel feeds + actual watch pages for the top 300 videos (full descriptions, exact dates, keywords, playability) + top comments via the public web next endpoint; every video gets a thumbnail and embed URL |
| `devto` | DEV Community | Community | Top articles of the last year with Markdown bodies + cover images |
| `gitlab` | GitLab | Code | Most-starred public GitLab projects with topics and stats |
| `medium` | Medium | Community | Popular tag RSS feeds (programming, AI, web, design, etc.) with article text + images |
| `bbc` | BBC News | News | Top stories, technology, business, science, and world RSS feeds + thumbnails |
| `theverge` | The Verge | News | Tech and top Atom feeds with article text + images |
| `arstechnica` | Ars Technica | News | Tech, science, and policy RSS feeds with full text + images |
| `itunes` | Apple Store & iTunes | Media | Books, apps, music, movies, podcasts via the iTunes Search API with artwork and prices |
| `openlibrary` | Open Library | Books | Book records and cover art from the Open Library search API |
| `npr` | NPR | News | News, technology, business, and world RSS feeds + article text where available |
| `techcrunch` | TechCrunch | News | Top, AI, startups, security, and apps RSS feeds + article pages |
| `wired` | WIRED | News | Top, security, business, science, and culture RSS feeds + article pages |
| `aljazeera` | Al Jazeera | News | Breaking world news RSS feed + article pages |
| `guardian` | The Guardian | News | World, technology, science, business, food, travel, sport, and culture RSS feeds |
| `spacecom` | Space.com | News | Spaceflight, astronomy, and science RSS feed with full article bodies |
| `cbssports` | CBS Sports | Sports | Sports headlines RSS feed + article pages |
| `nasa` | NASA | Knowledge | NASA Image Library photos, descriptions, credits, and keywords |
| `wikivoyage` | Wikivoyage | Lifestyle | Full travel guide extracts and images for world destinations |
| `themealdb` | TheMealDB | Lifestyle | 790 recipes with ingredients, instructions, and photos |
| `artic` | Art Institute of Chicago | Lifestyle | Artwork metadata, descriptions, and IIIF images |
| `steam` | Steam | Games | PC games with descriptions, genres, prices, Metacritic scores, and artwork |
| `stackexchange` | Stack Exchange | Code | Practical Q&As across 18 communities: Super User, Ask Ubuntu, Server Fault, Unix & Linux, Security, Web Apps, Cooking, Home Improvement, Gardening, Travel, Personal Finance & Money, Parenting, Fitness, Motor Vehicle Maintenance & Repair, Outdoors, Pets, Lifehacks, and Coffee |
| `tvmaze` | TVmaze | Media | TV show summaries, genres, ratings, posters, and metadata |
| `nytimes` | The New York Times | News | Top, world, tech, science, business, and sports RSS feeds |
| `nbcnews` | NBC News | News | Top stories RSS feed + article pages |
| `cbsnews` | CBS News | News | Top and technology RSS feeds + article pages |
| `cnet` | CNET | News | Tech news RSS feed + article pages |
| `engadget` | Engadget | News | Consumer tech RSS feed + article pages |
| `pcgamer` | PC Gamer | Games | PC gaming RSS feed with full article bodies |
| `polygon` | Polygon | Games | Gaming Atom feed + article pages |
| `pitchfork` | Pitchfork | Media | Music news RSS feed + article pages |
| `slickdeals` | Slickdeals | Shopping | Frontpage deals RSS feed with prices and images |
| `clevelandart` | Cleveland Museum of Art | Lifestyle | Open-access artwork metadata and images |
| `openfoodfacts` | Open Food Facts | Shopping | Packaged food products with ingredients and photos |
| `f34rless` | f34rless.dev | Community | Every page from the f34rless.dev sitemap (home, about, projects, art, lab, services, links, colophon, privacy, accessibility, contact, support, credits) with artwork and project images |
| `wikibooks` | Wikibooks | Knowledge | Open textbooks and study guides from the English Wikibooks API |
| `macrumors` | MacRumors | News | Apple news, rumors, and reviews RSS feed + article pages |
| `ninetofivemac` | 9to5Mac | News | Apple news, leaks, reviews, and how-tos RSS feed |
| `ninetofivegoogle` | 9to5Google | News | Google, Android, Chrome, and Pixel news RSS feed |
| `androidpolice` | Android Police | News | Android news, app coverage, and tips RSS feed |
| `androidcentral` | Android Central | News | Android news, phone reviews, and accessories RSS feed |
| `skynews` | Sky News | News | Breaking UK and world news RSS feed |
| `theatlantic` | The Atlantic | News | Culture, politics, science, and world affairs RSS feed |
| `bbcsport` | BBC Sport | Sports | Football, tennis, F1, cricket, rugby, and sports news RSS feed |
| `gamesradar` | GamesRadar+ | Games | Gaming news, reviews, guides, and entertainment RSS feed |
| `nintendolife` | Nintendo Life | Games | Nintendo news, reviews, and retro coverage RSS feed |
| `collider` | Collider | Media | Film and television news, reviews, and interviews RSS feed |
| `denofgeek` | Den of Geek | Media | TV, film, and genre entertainment news RSS feed |
| `bonappetit` | Bon Appétit | Lifestyle | Recipes, cooking guides, and food culture RSS feed |
| `healthline` | Healthline | Lifestyle | Health news, wellness research, and condition guides RSS feed |
| `tasteofhome` | Taste of Home | Lifestyle | Recipes, cooking tips, and food ideas RSS feed |
| `nomadicmatt` | Nomadic Matt | Lifestyle | Budget travel tips, destination guides, and travel advice RSS feed |
| `xda` | XDA Developers | News | Android, technology, and developer news RSS feed |
| `howtogeek` | How-To Geek | News | Technology explainers, tips, and product guides RSS feed |
| `foxnews` | Fox News | News | Breaking news, politics, business, health, and sports coverage from Fox News (RSS/Atom feed + article pages) |
| `washingtonpost` | The Washington Post | News | National, world, politics, business, technology, and health reporting from The Washington Post (RSS/Atom feed + article pages) |
| `axios` | Axios | News | Concise, smart news coverage of politics, business, technology, health, and the world from Axios (RSS/Atom feed + article pages) |
| `newsweek` | Newsweek | News | World, politics, technology, health, and culture reporting from Newsweek (RSS/Atom feed + article pages) |
| `time` | TIME | News | World news, politics, business, health, science, and entertainment from TIME (RSS/Atom feed + article pages) |
| `bloomberg` | Bloomberg | News | Markets, business, technology, politics, and global finance news from Bloomberg (RSS/Atom feed + article pages) |
| `economist` | The Economist | News | Global affairs, business, finance, science, and culture analysis from The Economist (RSS/Atom feed + article pages) |
| `thehill` | The Hill | News | Congress, campaigns, policy, business, and health news from The Hill (RSS/Atom feed + article pages) |
| `cnbc` | CNBC | News | Markets, investing, technology, personal finance, and economy news from CNBC (RSS/Atom feed + article pages) |
| `marketwatch` | MarketWatch | News | Stock market, investing, personal finance, and economic news from MarketWatch (RSS/Atom feed + article pages) |
| `nerdwallet` | NerdWallet | News | Credit cards, loans, mortgages, insurance, investing, and money advice from NerdWallet (RSS/Atom feed + article pages) |
| `fortune` | Fortune | News | Business, finance, technology, leadership, and global economy coverage from Fortune (RSS/Atom feed + article pages) |
| `forbes` | Forbes | News | Business, technology, money, leadership, and entrepreneurship coverage from Forbes (RSS/Atom feed + article pages) |
| `motleyfool` | The Motley Fool | News | Investing ideas, stock market analysis, personal finance, and retirement guidance from The Motley Fool (RSS/Atom feed + article pages) |
| `businessinsider` | Business Insider | News | Business, finance, tech, markets, retail, and lifestyle news from Business Insider (RSS/Atom feed + article pages) |
| `gizmodo` | Gizmodo | News | Technology, science, AI, gadgets, and culture news from Gizmodo (RSS/Atom feed + article pages) |
| `mashable` | Mashable | News | Digital culture, technology, entertainment, science, and trending news from Mashable (RSS/Atom feed + article pages) |
| `zdnet` | ZDNET | News | Technology news, product reviews, business IT, and practical advice from ZDNET (RSS/Atom feed + article pages) |
| `makeuseof` | MakeUseOf | News | Practical tech guides, how-tos, app recommendations, and explainers from MakeUseOf (RSS/Atom feed + article pages) |
| `digitaltrends` | Digital Trends | News | Technology, mobile, computing, gaming, entertainment, and product reviews from Digital Trends (RSS/Atom feed + article pages) |
| `tomshardware` | Tom's Hardware | News | PC hardware, CPUs, GPUs, reviews, builds, and technology news from Tom’s Hardware (RSS/Atom feed + article pages) |
| `androidauthority` | Android Authority | News | Android news, phone reviews, tips, and deals from Android Authority (RSS/Atom feed + article pages) |
| `theregister` | The Register | News | Enterprise tech, security, AI, software, systems, and offbeat IT news from The Register (RSS/Atom feed + article pages) |
| `prevention` | Prevention | Lifestyle | Practical health, fitness, nutrition, beauty, and wellness advice from Prevention (RSS/Atom feed + article pages) |
| `womenshealth` | Women's Health | Lifestyle | Fitness, health, nutrition, beauty, and wellness advice from Women’s Health (RSS/Atom feed + article pages) |
| `statnews` | STAT News | Lifestyle | Biotech, pharma, public health, and medical research reporting from STAT News (RSS/Atom feed + article pages) |
| `medicalxpress` | Medical Xpress | Lifestyle | Medical research news, condition summaries, treatments, and health science from Medical Xpress (RSS/Atom feed + article pages) |
| `sciencedaily` | ScienceDaily Health | Lifestyle | Health and medical science news, research summaries, and wellness studies from ScienceDaily (RSS/Atom feed + article pages) |
| `bbcgoodfood` | BBC Good Food | Lifestyle | Tested recipes, cooking guides, meal ideas, and food advice from BBC Good Food (RSS/Atom feed + article pages) |
| `delish` | Delish | Lifestyle | Easy recipes, party food, holiday dishes, and kitchen ideas from Delish (RSS/Atom feed + article pages) |
| `epicurious` | Epicurious | Lifestyle | Recipes, cooking techniques, ingredients, and kitchen advice from Epicurious (RSS/Atom feed + article pages) |
| `budgetbytes` | Budget Bytes | Lifestyle | Affordable, easy recipes with step-by-step photos and meal plans from Budget Bytes (RSS/Atom feed + article pages) |
| `skinnytaste` | Skinnytaste | Lifestyle | Healthy, lightened-up recipes, meal plans, and cooking ideas from Skinnytaste (RSS/Atom feed + article pages) |
| `loveandlemons` | Love and Lemons | Lifestyle | Seasonal vegetarian recipes, dinner ideas, and cooking guides from Love and Lemons (RSS/Atom feed + article pages) |
| `spendwithpennies` | Spend With Pennies | Lifestyle | Easy, budget-friendly dinner recipes, slow cooker meals, and comfort food from Spend With Pennies (RSS/Atom feed + article pages) |
| `thepioneerwoman` | The Pioneer Woman | Lifestyle | Home cooking recipes, country living, home ideas, and family lifestyle from The Pioneer Woman (RSS/Atom feed + article pages) |
| `wirecutter` | Wirecutter | Shopping | Independent product reviews, buying guides, and daily deals from Wirecutter (RSS/Atom feed + article pages) |
| `sportsillustrated` | Sports Illustrated | Sports | NFL, NBA, MLB, college, and soccer news, analysis, and features from Sports Illustrated (RSS/Atom feed + article pages) |
| `skysports` | Sky Sports | Sports | Football, F1, cricket, rugby, tennis, golf, and sports news from Sky Sports (RSS/Atom feed + article pages) |
| `yahoosports` | Yahoo Sports | Sports | NFL, NBA, MLB, college sports, fantasy advice, and sports news from Yahoo Sports (RSS/Atom feed + article pages) |
| `mlb` | MLB.com | Sports | Major League Baseball news, scores, standings, stats, and schedules from MLB.com (RSS/Atom feed + article pages) |
| `variety` | Variety | Media | Film, TV, music, awards, and entertainment business news from Variety (RSS/Atom feed + article pages) |
| `hollywoodreporter` | The Hollywood Reporter | Media | Film, TV, music, awards, and entertainment business news from The Hollywood Reporter (RSS/Atom feed + article pages) |
| `rollingstone` | Rolling Stone | Media | Music, TV and movies, culture, politics, and entertainment news from Rolling Stone (RSS/Atom feed + article pages) |
| `billboard` | Billboard | Media | Music news, charts, album and song releases, and music business coverage from Billboard (RSS/Atom feed + article pages) |
| `ign` | IGN | Games | Video game news, reviews, guides, movies, and TV coverage from IGN (RSS/Atom feed + article pages) |
| `gamespot` | GameSpot | Games | Video game news, reviews, guides, videos, and deals from GameSpot (RSS/Atom feed + article pages) |
| `eurogamer` | Eurogamer | Games | Video game news, reviews, features, guides, and videos from Eurogamer (RSS/Atom feed + article pages) |
| `cntraveler` | Condé Nast Traveler | Lifestyle | Destination guides, hotel reviews, travel tips, and style from Condé Nast Traveler (RSS/Atom feed + article pages) |
| `thepointsguy` | The Points Guy | Lifestyle | Travel credit cards, points and miles, flight deals, and trip planning advice from The Points Guy (RSS/Atom feed + article pages) |
| `skift` | Skift | Lifestyle | Travel industry news, airline and hotel trends, tourism, and travel business intelligence from Skift (RSS/Atom feed + article pages) |
| `architecturaldigest` | Architectural Digest | Lifestyle | Interior design, architecture, decorating ideas, celebrity homes, and shopping from Architectural Digest (RSS/Atom feed + article pages) |
| `countryliving` | Country Living | Lifestyle | Country home decorating, gardening, recipes, crafts, and rural lifestyle ideas from Country Living (RSS/Atom feed + article pages) |
| `housebeautiful` | House Beautiful | Lifestyle | Interior design inspiration, decorating ideas, room makeovers, and home shopping from House Beautiful (RSS/Atom feed + article pages) |
| `goodhousekeeping` | Good Housekeeping | Lifestyle | Home advice, recipes, health, product reviews, and everyday life tips from Good Housekeeping (RSS/Atom feed + article pages) |
| `familyhandyman` | Family Handyman | Lifestyle | DIY projects, home improvement guides, repairs, tools, and gardening tips from Family Handyman (RSS/Atom feed + article pages) |
| `openalex` | OpenAlex | Knowledge | Recent open scholarly works, citations, and abstracts across science, health, AI, and the humanities |
| `wikimedia` | Wikimedia Commons | Media | Freely licensed photos, diagrams, and artwork from Wikimedia Commons |
| `openverse` | Openverse | Media | Openly licensed images, photos, and illustrations from the Openverse search index |
| `techradar` | TechRadar | News | Technology news, product reviews, buying guides, and how-tos from TechRadar |
| `bleepingcomputer` | BleepingComputer | News | Cybersecurity news, malware alerts, vulnerability coverage, and technology security analysis from BleepingComputer |
| `krebs` | Krebs on Security | News | Investigative cybersecurity reporting, breach analysis, and fraud coverage from Brian Krebs |
| `neowin` | Neowin | News | Microsoft, Windows, software, gaming, and technology news from Neowin |
| `windowscentral` | Windows Central | News | Windows 11, PC hardware, Xbox, and Microsoft news, reviews, and guides from Windows Central |
| `phonearena` | PhoneArena | News | Smartphone news, reviews, comparisons, specs, and deals from PhoneArena |
| `gsmarena` | GSMArena | News | Phone reviews, specifications, rumors, and mobile industry news from GSMArena |
| `rockpapershotgun` | Rock Paper Shotgun | Games | PC gaming news, reviews, guides, features, and hardware coverage from Rock Paper Shotgun |
| `destructoid` | Destructoid | Games | Video game news, reviews, features, guides, and entertainment coverage from Destructoid |
| `nintendoeverything` | Nintendo Everything | Games | Nintendo Switch news, reviews, guides, release dates, and rumors from Nintendo Everything |
| `pushsquare` | Push Square | Games | PlayStation news, PS5 reviews, guides, features, and game releases from Push Square |
| `indiewire` | IndieWire | Media | Film, TV, streaming, awards, reviews, and entertainment industry news from IndieWire |
| `slashfilm` | /Film | Media | Movie and TV news, reviews, trailers, features, and genre entertainment from /Film |
| `cookieandkate` | Cookie and Kate | Lifestyle | Vegetarian recipes, seasonal cooking, and easy meal ideas from Cookie and Kate |
| `pinchofyum` | Pinch of Yum | Lifestyle | Easy recipes, dinner ideas, and cooking guides from Pinch of Yum |
| `elledecor` | ELLE Decor | Lifestyle | Interior design, decorating ideas, architecture, trends, and shopping from ELLE Decor |
| `veranda` | Veranda | Lifestyle | Interior design, decorating, travel, food, and lifestyle ideas from Veranda |
| `domino` | Domino | Lifestyle | Home design, decorating ideas, shopping, renovations, and lifestyle inspiration from Domino |
| `redditplus` | Reddit Communities | Community | Additional Reddit community posts from Reddit |
| `independent` | The Independent | News | News, politics, world affairs, business, and lifestyle reporting from The Independent |
| `euronews` | Euronews | News | European and world news, business, technology, science, and culture from Euronews |
| `france24` | France 24 | News | International news, analysis, and world affairs from France 24 |
| `dw` | Deutsche Welle | News | German and international news, politics, business, science, and culture from Deutsche Welle |
| `abcnews` | ABC News | News | Top stories, U.S. news, world news, politics, business, and technology from ABC News |
| `latimes` | Los Angeles Times | News | California, U.S., and world news, business, entertainment, and culture from the Los Angeles Times |
| `politico` | Politico | News | Politics, policy, Congress, campaigns, and government news from Politico |
| `thenextweb` | TNW | News | Technology, startups, programming, and digital culture news from TNW |
| `slashdot` | Slashdot | News | Technology news, Linux, science, programming, and IT discussion from Slashdot |
| `newscientist` | New Scientist | News | Science news, discoveries, space, health, technology, and environment reporting from New Scientist |
| `smithsonianmag` | Smithsonian Magazine | Knowledge | History, science, nature, archaeology, art, and culture stories from Smithsonian Magazine |
| `physorg` | Phys.org | Knowledge | Physics, space, earth science, technology, and research news from Phys.org |
| `lithub` | Literary Hub | Books | Book news, fiction, poetry, criticism, interviews, and literary culture from Literary Hub |
| `minimalistbaker` | Minimalist Baker | Lifestyle | Simple plant-based recipes, easy meals, and cooking tips from Minimalist Baker |
| `halfbakedharvest` | Half Baked Harvest | Lifestyle | Seasonal recipes, cozy dinners, holiday meals, and baking ideas from Half Baked Harvest |
| `recipetineats` | RecipeTin Eats | Lifestyle | Easy dinner recipes, family meals, and reliable home cooking from RecipeTin Eats |
| `smittenkitchen` | Smitten Kitchen | Lifestyle | Approachable recipes, baking projects, and home-cooking favorites from Smitten Kitchen |
| `espn` | ESPN | Sports | Sports news, scores, analysis, and highlights from ESPN |
| `sbnation` | SB Nation | Sports | Sports news, team communities, analysis, and commentary from SB Nation |
| `runnersworld` | Runner's World | Sports | Running advice, training plans, shoe reviews, race coverage, and fitness guidance from Runner’s World |
| `deadline` | Deadline | Media | Entertainment industry news, film, TV, box office, awards, and Hollywood business from Deadline |
| `thewrap` | TheWrap | Media | Entertainment, film, TV, streaming, and media business news from TheWrap |
| `nme` | NME | Media | Music news, album reviews, artist interviews, live gigs, and entertainment from NME |
| `consequence` | Consequence | Media | Music, film, TV news, reviews, interviews, and entertainment coverage from Consequence |
| `caranddriver` | Car and Driver | News | Car reviews, buying guides, automotive news, road tests, and features from Car and Driver |
| `jalopnik` | Jalopnik | News | Car news, reviews, automotive culture, tips, and features from Jalopnik |
| `thedrive` | The Drive | News | Automotive news, car reviews, features, culture, and buying advice from The Drive |

The index also includes additional video sources that follow the same server-side query filtering as the rest of the shelf. Wikipedia seeds and YouTube queries also cover mainstream companies, shopping, news, health, and entertainment topics. Connectors are deliberately polite: small parallel pools, bounded page sizes, SSRF-checked public page fetching, deduplication by `(source, external_id)`, and partial-failure notes in each manifest (for example, one npm README 404 or one slow Reddit shard never blocks the rest).

---

## Architecture

```
 190 public sources
        │  parallel connectors (4 workers) · normalize → one record schema
        ▼
 staged records.jsonl.gz ──► verify size ──► FTPS /lemph/sources/<source>/
        │                                         records.jsonl.gz + manifest.json
        │
        ├──► local SQLite FTS5 index (data_dir/lemph.db)
        │
        └──► catalog.json + index/lemph-index.json + metadata/schema.json + README.md
                                                   │
                         empty local index?  ──────┘
                         restore at startup from remote manifests + shards
```

### Remote archive layout

```
/lemph/
├── README.md                     how the shelf is organized and restored
├── catalog.json                  global metadata: sources, counts, bytes, timestamps
├── metadata/schema.json          record + manifest schema description
├── index/lemph-index.json        metadata about the last local index build
└── sources/<source>/
    ├── manifest.json             identity, runId, crawledAt, recordCount, bytes,
    │                             uncompressedBytes, sha256, endpoints, errors, partial
    └── records.jsonl.gz          normalized crawled records (one JSON object per line)
```

- The remote archive is the **copy of record**. Local reads use SQLite; the stage directory is temporary.
- A source is published only after its gzipped shard uploads and passes a size check; the manifest is uploaded afterward.
- Uploads write to `<name>.uploading`, verify remote size, then replace the target.
- Manifests and the catalog contain no credentials or internal hostnames.
- `python3 -m lemph restore --force` downloads the catalog, verifies each shard's SHA-256, and rebuilds the local index. `LemphApp` does this automatically in a background thread when the local index is empty at startup; the UI polls `/api/stats` and updates when ready.

### Record schema (`lemph.record.v1`)

```json
{
  "source": "anthropic",
  "external_id": "docs/tool-use",
  "url": "https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview",
  "title": "Tool use with Claude",
  "summary": "Connect Claude to external tools and APIs.",
  "text": "extracted plain text, capped at 32000 characters",
  "author": "Anthropic",
  "published_at": "2026-12-01T00:00:00Z",
  "updated_at": "",
  "tags": ["claude", "tool-use", "docs"],
  "metrics": {},
  "meta": {"section": "Tool use"},
  "crawled_at": "2026-12-14T20:00:00Z"
}
```

`(source, external_id)` is unique. Summaries are capped at 520 characters; metadata is bounded and stripped of control characters. HTML is stripped before indexing; snippets are re-escaped on the server and only `<mark>` tags are introduced around matched terms.

---

## Project layout

```
.
├── lemph/
│   ├── config.py          env-file + Settings (secrets are repr=False, never logged)
│   ├── util.py            text/HTML/Markdown/date/number helpers
│   ├── http.py            stdlib HTTP client with retries, timeouts, gzip
│   ├── normalize.py       record schema + validation + dedupe
│   ├── storage.py         persistent remote archive client (FTPS)
│   ├── pagefetch.py       SSRF-guarded linked-page fetcher + readable HTML extraction
│   ├── official.py        navigational official-site entries (title, URL, aliases, sitelinks)
│   ├── index.py           SQLite FTS5 index, query parser, hybrid rerank, facets, video payload
│   ├── pipeline.py        crawl orchestration, archive publish, catalog, restore
│   ├── connectors/        190 source connectors + RSS/feed helpers + registry
│   ├── weather.py         Open-Meteo geocoding + forecast cache for daily weather cards
│   ├── privsearch.py      RSA-OAEP private-search key + decryption (key stored 0600 in data dir)
│   ├── releases.py        app release metadata for `/api/app/update`
│   ├── app.py             ThreadingHTTPServer app + JSON API
│   └── cli.py             `python3 -m lemph` commands
├── static/
│   ├── index.html         single HTML shell (home, results, browser setup, preview modal)
│   ├── app.css            classic light/dark search-engine styles (system fonts)
│   ├── app.js             vanilla JS SPA: tabs, facets, sort, pagination, suggestions, modal
│   ├── theme.js           pre-paint light/dark theme selection
│   ├── screenshots/       screenshot gallery images
│   └── favicon.svg        blue magnifier mark
├── browser/               Lemph Browser (Rust desktop + Android app), see browser/README.md
├── extensions/            Extension store catalog + source bundles
├── installer/             Windows and Linux setup scripts
├── tests/test_lemph.py    offline unittest suite
├── CHANGELOG.md
├── LICENSE
├── .env.example
└── README.md
```

---

## CLI

Run from the repository root:

```bash
python3 -m lemph sources                 # list configured sources
python3 -m lemph status                  # local index + manifest summary
python3 -m lemph status --remote         # compare local manifests to remote catalog
python3 -m lemph init-remote             # create /lemph layout (README, schema, catalog)

# Crawl everything, upload shards + manifests, publish catalog
python3 -m lemph crawl

# Just a few sources; useful while developing
python3 -m lemph crawl cloudflare anthropic vercel --quick

# Local-only crawl (no remote access)
python3 -m lemph crawl --quick --no-upload

# Rebuild the local index from the remote archive
python3 -m lemph restore --force

# Terminal search
python3 -m lemph search "prompt caching" --limit 5
python3 -m lemph search "cloudflare workers" --source cloudflare --json

# Run the web app directly (for production, run it under a service manager)
python3 -m lemph serve
```

Global flags go before the subcommand: `python3 -m lemph --data-dir /tmp/lemph-test crawl ...` or `--env-file /path/to/lemph.env`.

- `crawl` fetches/stages up to `LEMPH_CRAWL_WORKERS` (default 4) sources in parallel, then uploads and commits each source as it finishes on the main thread (one archive connection, one SQLite writer).
- A failed source is recorded in the report and leaves its previous remote snapshot and local docs untouched.
- `--limit N` bounds records per source; `--quick` uses smaller seed sets (great for smoke tests).
- Default config comes from `~/.config/lemph/lemph.env` if present (or `LEMPH_ENV_FILE`); process environment variables take precedence.

---

## Web API

All API responses are JSON with `Cache-Control: no-store`; errors are `{"error": "..."}`.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | `{ok, engine: "Lemph", version, documents, restoring}` |
| `GET /api/stats` | Public-safe counts and source list: `documents`, `pagesWithText`, `videos`, `sourcesIndexed`, `sources`, `updatedAt`, `examples`, `restoring`. No storage backend, paths, manifests, notes, or host details |
| `GET /api/weather?q=` | Daily weather card data from Open-Meteo: location, current temperature/feels-like/humidity/wind/condition, and a three-day forecast (validated city query, 10-minute in-memory cache) |
| `GET /api/app/update?version=&platform=` | Latest app release metadata for in-app update checks: `latestVersion`, `releasedAt`, `updateAvailable`, platform `downloadUrl`, release `notes` (CORS `*`) |
| `GET /api/extensions`, `GET /api/extensions/<id>` | Public extension store catalog and checked bundles (CORS `*`) |
| `GET /api/private/key` | RSA public JWK (`RSA-OAEP-256`, `n`/`e` only) for client-side encrypted private search |
| `GET /api/search/private?p=` / `POST /api/search/private` | Decrypts an RSA-OAEP search payload (`q`, `tab`, `source`, `sort`, `page`, `limit`) and returns the same search JSON as `/api/search`; POST accepts `{"payload":"base64"}`. Query text is never in the request URL/logs |
| `GET /api/search?q=&tab=&source=&sort=&page=&limit=` | Search. `tab=all\|images\|videos` selects the result view (`all` default; `images` filters to records with thumbnails and exposes an `image` object); `source` narrows to one site; `sort=relevance\|recent`; `page` 0–500; `limit` 1–20. Empty `q` with `source` browses that source. Returns `results`, `facets` (within the tab group), `tab`, `total`, `totalPages`, `relaxed`, `tookMs`, `didYouMean`, `correctedQuery`, `showingCorrected`, `relatedSearches`. Navigational brand queries return `official: true` + `sitelinks` on the first result (counted in totals/facets/pagination and filtered by tab/source). YouTube results include a `video` object (`videoId`, `thumbnail`, `duration`, `playable`, `pageFetched`) |
| `GET /api/suggest?q=` | Up to 7 title suggestions with source names |
| `GET /api/suggest/opensearch?q=` | OpenSearch Suggestions 1.1 payload (`[query, titles, descriptions, urls]`, `application/x-suggestions+json`) for browser address-bar autocomplete |
| `GET /api/doc/<id>` | Full text + metadata + source info for the preview drawer |

Pages: `/`, `/search`, `/browser`, `/downloads`, `/extensions`, `/screenshots` (unlisted, noindex), `/robots.txt`, `/opensearch.xml`, `/static/*`. `/index` redirects to `/`.

Security & deployment notes:
- Binds to loopback by default; put it behind a reverse proxy (with TLS) for public access.
- Strict CSP (`default-src 'self'`, images from self/data/https, frames only from `youtube-nocookie.com`/`youtube.com`), `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`; HTML is `no-cache`, asset URLs are content/mtime-fingerprinted (`?v=1.4.1-<hash>`) so browser/CDN caches refresh after changes.
- Public responses expose no credentials, IP addresses, filesystem paths, database sizes, manifest notes, or internal service names.
- Per-client API rate limit (300 requests/60 s; proxy-forwarded client IP headers are only honored for loopback peers).
- Gzip for HTML/CSS/JS/JSON/SVG when the client accepts it.
- Static paths are resolved inside `static/` only; source files are never served.
- No admin/crawl endpoint is exposed publicly; crawling is a local CLI/service job.

---

## Deployment

For a self-hosted deployment, run a single app instance bound to loopback behind a TLS-terminating reverse proxy, with a persistent data directory (`LEMPH_DATA_DIR`) and configuration from `.env.example` (or an env file passed with `--env-file`). Schedule periodic crawls with a service manager or cron if you want the index to refresh automatically; `crawl` can run with `--no-upload` for local-only archives or upload shards to a configured FTPS archive.

To rebuild the local index entirely from the remote archive:

```bash
python3 -m lemph restore --force
python3 -m lemph status --remote
curl -fsS http://127.0.0.1:8110/api/health
```

On an empty `lemph.db`, the app restores automatically in the background at startup; the UI polls `/api/stats` while the index loads and search starts returning results as soon as the first source shards are committed.

---

## Development & tests

```bash
python3 -m compileall -q lemph
python3 -m unittest discover -s tests -v     # offline tests, no network needed
node --check static/app.js
```

The test suite covers record normalization, HTML/Markdown cleanup, query parsing and FTS injection safety, ranking/facets/relaxed fallback/pagination, snippet XSS escaping, index replacement and FTS trigger consistency, mocked crawl + catalog generation, failure isolation, env parsing, and the HTTP API/static/security surface.

Local UI smoke test without touching production:

```bash
LEMPH_DATA_DIR=/tmp/lemph-dev LEMPH_NO_AUTO_RESTORE=1 python3 -m lemph crawl wikipedia arxiv vercel --quick --no-upload
LEMPH_PORT=8198 LEMPH_DATA_DIR=/tmp/lemph-dev python3 -m lemph serve
# open http://127.0.0.1:8198
```

---

## Notes & gotchas

- **Whole-article Wikipedia extracts allow only one page per request** (`exlimit` is lowered to 1 for full extracts). The connector searches for titles first, then fetches extracts in a small pool.
- **Arch Wiki does not expose TextExtracts**; it parses rendered HTML via `action=parse` instead.
- **Reddit blocks anonymous JSON/RSS**; Lemph uses the PullPush archive API, which is slow and occasionally times out. A partial manifest is normal; crawl refreshes replace the shard when it succeeds.
- **YouTube search result tags were removed on purpose.** Indexing the discovery query as a tag made every video for that query look like a perfect keyword match. The query is metadata only.
- **FTPS folders already exist on every crawl.** `_mkdirs` must not use `cwd()` to test existence: changing the session directory makes later relative `STOR`/`RETR` paths resolve from the wrong folder.
- **Port 8110 is Lemph's default loopback port.** Override it with `LEMPH_PORT` when needed.
- **PyPI metadata can exceed 5 MB.** Worst-case JSON for packages like boto3/botocore was truncated by the original 5 MB response cap, producing JSON decode errors; the connector now allows 30 MB.
- **Stage large crawls on a disk with enough free space.** Lemph stages gzipped shards under `<data_dir>/stage` and deletes them after commit; set `LEMPH_DATA_DIR` accordingly.
- **Run crawls as the same user that owns the data directory** so SQLite WAL/SHM files stay writable by the app.
- **Restarting the service while restoring** simply restarts the bootstrap restore from an empty (or partial) index.
- **Static asset URLs are fingerprint-versioned.** Asset URLs carry a fingerprint (`app.js?v=1.4.1-<sha1-of-mtimes>` computed at app startup); after editing CSS/JS, restart the service so the URL changes and caches refresh. Never reuse an old asset query string for changed files.
- **Keep the mobile header search bar shrinkable.** `.searchbox` needs `min-width: 0`; without it the flex item kept its content width and pushed the theme button off-screen at 390px.
- **Classic search UI is deliberate.** The public interface is intentionally plain (system fonts, white/dark palette, blue titles, green URLs, no marketing hero/gradients/cards). Tabs are server-side source groups (`TAB_SOURCES` in `app.py`); keep facets inside the active tab group. The user-facing brand is **Lemph**; “Lemph Engine” remains only as the internal project/archive name.
- **Browser search engines can’t be installed by a website itself.** Browsers require a user action (Firefox OpenSearch add; Chromium “Add site search” with `https://lemph.stary.lol/search?q=%s`). The `/browser` page explains the steps. Firefox recommendations need PNG OpenSearch `<Image>` icons (SVG is unreliable) and the suggestions endpoint must return `application/x-suggestions+json`; both are generated/served by `app.py`.
- **Official results are injected in `app.search_payload`, not stored as docs.** `lemph/official.py` maps normalized brand queries to a homepage + sitelinks tied to a source slug. The injected result counts as one slot in totals/facets/pagination: page 0 fetches `limit-1` organic results and prepends the official entry; later pages offset organic paging by `-1` (`SearchIndex.search(offset=...)`). It is suppressed when the active tab/source excludes its source slug. Official results have `id: null` and no Read/Play action.
- **Sitelinks must be live HTTP-tested.** `tests/test_lemph.py` checks entry shapes, unique URLs, and coverage of all 190 crawled sources (plus extra brand-only official cards); when editing URLs, also run a quick HTTP check (a few earlier links — PyPI `/about/`, Docker `/sign-in` — were 404 and were replaced).
- **Arctic Shift intermittently returns HTTP 422 ("Timeout. Maybe slow down a bit").** Reddit retries each subreddit up to 3–4 times with growing pauses and keeps PullPush as a last-resort fallback; occasional subreddit notes are normal.
- **YouTube embeds need CSP and cleanup.** `frame-src` allows only `youtube-nocookie.com` / `youtube.com`, thumbnails only `i.ytimg.com`; the dialog removes the iframe `src` on close so playback stops.
- **Public stats are deliberately narrow.** `/api/stats` returns counts, sources, and update time only. Do not add storage paths, manifest notes, DB sizes, hostnames, or backend names back into it — the test suite scans public pages/APIs for these terms.
- **Password autofill requires a native confirmation and exact origin+scheme match.** External pages can ask for autofill through the shared content IPC bridge, so the desktop app shows a native confirm dialog (GTK / Win32) and Android shows an AlertDialog before any credential is filled; `origin_key` includes the scheme so an HTTPS-saved login never autofills an HTTP page.
- **Spell correction and related searches are index-driven.** `SearchIndex.spell_correct()` builds a cached vocabulary from document titles/tags, source names, and official aliases/sitelinks, then picks the closest term by bounded Damerau-Levenshtein distance (1 edit for words up to 6 letters, 2 for longer words). `SearchIndex.related_searches()` builds official sitelinks first, then validates title/tag keyphrases and grammar variants against FTS counts, filtering generic source tags and requiring multi-source support for topic tags. `App.search_payload()` auto-runs the corrected query when the original query has zero hits and adds `didYouMean`, `correctedQuery`, `showingCorrected`, and `relatedSearches` to the JSON. `run_server()` warms the vocabulary and related-search caches in a background thread at startup; `static/app.js` mirrors the same presentation logic.
- **Private browsing is a separate session, not just a theme.** `browser/src/main.rs` uses a second `WebContext` under `webview/private`, clears private WebView browsing data on exit, drops private downloads from persistence, skips history/session writes while private, and restores the normal tab/download backup. The toolbar button sends `toggle_private`; the start page receives `lemphSetPrivate(true)` and displays the private panel. Never add third-party/free proxy lists to this panel — the product intentionally ships no bundled proxies.
- **Encrypted private search.** In private mode, Rust/Android route Lemph searches to `https://lemph.stary.lol/search#q=...&private=1` (and Lemph home to `/#private=1`). The fragment is never sent in HTTP requests; `static/app.js` reads it, strips it with `replaceState`, encrypts a JSON request with the server JWK using WebCrypto RSA-OAEP SHA-256, and calls `/api/search/private?p=<ciphertext>` over HTTPS. `lemph/privsearch.py` generates/loads a 2048-bit RSA key at `data_dir/private_search_key.pem` (0600), decrypts, and the server log redacts the endpoint. Private results pause `/api/suggest` and weather lookups so plaintext queries cannot leak sideways.
- **SQLite FTS query plan gotcha.** Joining `docs_fts` to `docs` can make SQLite choose a secondary index first when filters are added, turning millisecond searches into multi-second scans. Queries use `FROM docs_fts CROSS JOIN docs d ON d.id = docs_fts.rowid` to force the FTS index outer loop; keep that join order when editing search SQL.
- **Scale path.** OpenAlex and the licensed image APIs are intentionally bounded per crawl (20 topics × 200 works, Commons/Openverse query batches). Scaling to millions of documents requires multi-page/multi-day bulk crawls, bigger local/remote storage, and API rate-budget planning; the current shelf is ~20.1k documents across 190 sources and the connectors are structured to add pages/topics without schema changes.
- **Weather uses Open-Meteo without an API key.** `lemph/weather.py` validates city input, caches successful responses for 10 minutes (256-entry cap), maps WMO weather codes to readable conditions, and returns friendly 400/404/502 JSON errors. The browser card is purely a same-origin fetch to `/api/weather`.
- **Daily instant answers are client-rendered and safe.** `static/app.js` computes arithmetic and unit conversions with a small recursive-descent parser (no `eval`), skips date/phone-like inputs, and prepends an `.instant-card` above results; weather uses a request token so stale responses cannot overwrite a newer search.
- **Feed connectors use `_feeds.fetch_feeds`.** Most new sites are one-feed RSS/Atom connectors with category tags and article-page enrichment; Wirecutter passes `ua=http.BROWSER_UA` because its feed rejects bot-style user agents. Stack Exchange now spans 18 communities (25 questions each) under the same per-site request budget.
- **Update checks read `/api/app/update`.** Release metadata lives in `lemph/releases.py` (`LATEST_VERSION`, notes, per-platform download paths); bump that version and the app version strings together when shipping a release.
- **Fonts** are local latin subsets of Bricolage Grotesque, Manrope, and JetBrains Mono (SIL Open Font License).
