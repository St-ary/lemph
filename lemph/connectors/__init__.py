"""Source registry: names, categories, presentation metadata, and fetch entrypoint."""

from __future__ import annotations

import importlib
from dataclasses import dataclass

from .base import ConnectorResult


@dataclass(frozen=True)
class SourceInfo:
    slug: str
    name: str
    category: str
    description: str
    homepage: str
    docs_url: str
    icon: str
    accent: str
    nsfw: bool = False


CATEGORY_ORDER = ["Knowledge", "AI", "Platforms", "Code", "Packages", "Community", "News", "Media", "Books", "Lifestyle", "Sports", "Games", "Shopping"]

SOURCE_LIST: list[SourceInfo] = [
    SourceInfo(
        "wikipedia", "Wikipedia", "Knowledge",
        "Encyclopedia articles across computing, science, and internet culture.",
        "https://en.wikipedia.org", "https://en.wikipedia.org/wiki/Main_Page", "book", "#3B6FE0",
    ),
    SourceInfo(
        "linux", "Linux Docs", "Knowledge",
        "Arch Wiki, kernel documentation, and man pages for the Linux toolbox.",
        "https://docs.kernel.org", "https://wiki.archlinux.org", "terminal", "#A16207",
    ),
    SourceInfo(
        "mdn", "MDN Web Docs", "Knowledge",
        "Reference guides for HTML, CSS, JavaScript, and web APIs.",
        "https://developer.mozilla.org", "https://developer.mozilla.org/en-US/docs/Web", "book", "#374151",
    ),
    SourceInfo(
        "arxiv", "arXiv", "Knowledge",
        "Recent computer science and AI research papers from arXiv.",
        "https://arxiv.org", "https://arxiv.org/list/cs.AI/recent", "paper", "#B91C1C",
    ),
    SourceInfo(
        "openai", "OpenAI / ChatGPT", "AI",
        "OpenAI API guides, Codex, and ChatGPT developer documentation.",
        "https://platform.openai.com", "https://developers.openai.com", "spark", "#0F9D76",
    ),
    SourceInfo(
        "anthropic", "Claude / Anthropic", "AI",
        "Claude API docs, tool use, MCP, agents, and developer guides.",
        "https://www.anthropic.com", "https://platform.claude.com/docs", "spark", "#C96442",
    ),
    SourceInfo(
        "huggingface", "Hugging Face", "AI",
        "Open models, libraries, and model cards from the Hugging Face hub.",
        "https://huggingface.co", "https://huggingface.co/models", "spark", "#A16207",
    ),
    SourceInfo(
        "vercel", "Vercel", "Platforms",
        "Vercel platform, framework, deployment, and Next.js documentation.",
        "https://vercel.com", "https://vercel.com/docs", "triangle", "#111827",
    ),
    SourceInfo(
        "cloudflare", "Cloudflare Docs", "Platforms",
        "Workers, storage, networking, security, and AI platform docs.",
        "https://www.cloudflare.com", "https://developers.cloudflare.com", "cloud", "#D9620B",
    ),
    SourceInfo(
        "github", "GitHub", "Code",
        "Popular open-source repositories with stars, topics, and READMEs.",
        "https://github.com", "https://github.com/explore", "code", "#24292F",
    ),
    SourceInfo(
        "stackoverflow", "Stack Overflow", "Code",
        "High-voted programming questions and answers from Stack Overflow.",
        "https://stackoverflow.com", "https://stackoverflow.com/questions", "stack", "#D96C0B",
    ),
    SourceInfo(
        "npm", "npm", "Packages",
        "JavaScript packages from the npm registry with downloads and metadata.",
        "https://www.npmjs.com", "https://www.npmjs.com", "box", "#CB3837",
    ),
    SourceInfo(
        "pypi", "PyPI", "Packages",
        "Top Python packages with project descriptions and release metadata.",
        "https://pypi.org", "https://pypi.org", "box", "#3775A9",
    ),
    SourceInfo(
        "docker", "Docker Hub", "Packages",
        "Official and popular container images with pull counts.",
        "https://hub.docker.com", "https://hub.docker.com", "container", "#1D7FD1",
    ),
    SourceInfo(
        "crates", "crates.io", "Packages",
        "Most-downloaded Rust crates and their metadata.",
        "https://crates.io", "https://crates.io", "box", "#B7410E",
    ),
    SourceInfo(
        "hackernews", "Hacker News", "Community",
        "Top and recent technology stories and discussions from Hacker News.",
        "https://news.ycombinator.com", "https://news.ycombinator.com", "chat", "#E8590C",
    ),
    SourceInfo(
        "reddit", "Reddit", "Community",
        "Top posts from programming, Linux, AI, and self-hosting subreddits.",
        "https://www.reddit.com", "https://www.reddit.com", "chat", "#E03D00",
    ),
    SourceInfo(
        "youtube", "YouTube", "Community",
        "Programming, AI, Linux, and infrastructure videos from YouTube search.",
        "https://www.youtube.com", "https://www.youtube.com", "play", "#E11D48",
    ),
    SourceInfo(
        "devto", "DEV Community", "Community",
        "Practical developer articles from DEV Community.",
        "https://dev.to", "https://dev.to", "pen", "#1F2937",
    ),
    SourceInfo(
        "gitlab", "GitLab", "Code",
        "Most-starred public GitLab projects with topics and activity metadata.",
        "https://gitlab.com", "https://gitlab.com/explore", "code", "#FC6D26",
    ),
    SourceInfo(
        "medium", "Medium", "Community",
        "Popular programming, AI, design, and startup stories from Medium tags.",
        "https://medium.com", "https://medium.com", "pen", "#111827",
    ),
    SourceInfo(
        "bbc", "BBC News", "News",
        "Top stories, technology, business, science, and world news from BBC News.",
        "https://www.bbc.com/news", "https://www.bbc.com/news", "news", "#BB1919",
    ),
    SourceInfo(
        "theverge", "The Verge", "News",
        "Technology, science, and culture reporting from The Verge.",
        "https://www.theverge.com", "https://www.theverge.com", "spark", "#E11D48",
    ),
    SourceInfo(
        "arstechnica", "Ars Technica", "News",
        "In-depth technology, science, and policy reporting from Ars Technica.",
        "https://arstechnica.com", "https://arstechnica.com", "paper", "#FF4E00",
    ),
    SourceInfo(
        "itunes", "Apple Store & iTunes", "Media",
        "Apps, books, music, movies, and podcasts from the Apple iTunes Search API.",
        "https://www.apple.com/itunes/", "https://apps.apple.com/", "bag", "#0071E3",
    ),
    SourceInfo(
        "openlibrary", "Open Library", "Books",
        "Book records and cover images from the Open Library catalog.",
        "https://openlibrary.org", "https://openlibrary.org", "book", "#8B5E34",
    ),
    SourceInfo(
        "npr", "NPR", "News",
        "News, technology, business, and world reporting from NPR.",
        "https://www.npr.org", "https://www.npr.org/rss/", "news", "#1F6FEB",
    ),
    SourceInfo(
        "techcrunch", "TechCrunch", "News",
        "Startup, venture capital, AI, security, and app news from TechCrunch.",
        "https://techcrunch.com", "https://techcrunch.com", "news", "#0A9E01",
    ),
    SourceInfo(
        "wired", "WIRED", "News",
        "Technology, science, security, business, and culture reporting from WIRED.",
        "https://www.wired.com", "https://www.wired.com", "news", "#111827",
    ),
    SourceInfo(
        "aljazeera", "Al Jazeera", "News",
        "Breaking news and world coverage from Al Jazeera.",
        "https://www.aljazeera.com", "https://www.aljazeera.com", "news", "#C89B3C",
    ),
    SourceInfo(
        "guardian", "The Guardian", "News",
        "World, technology, science, business, food, travel, sport, and culture from The Guardian.",
        "https://www.theguardian.com", "https://www.theguardian.com", "news", "#052962",
    ),
    SourceInfo(
        "spacecom", "Space.com", "News",
        "Spaceflight, astronomy, skywatching, and science news from Space.com.",
        "https://www.space.com", "https://www.space.com", "spark", "#6D28D9",
    ),
    SourceInfo(
        "cbssports", "CBS Sports", "Sports",
        "Sports headlines, scores, and analysis from CBS Sports.",
        "https://www.cbssports.com", "https://www.cbssports.com", "trophy", "#B91C1C",
    ),
    SourceInfo(
        "nasa", "NASA", "Knowledge",
        "Space photos and descriptions from the NASA Image Library.",
        "https://images.nasa.gov", "https://images.nasa.gov", "spark", "#0B3D91",
    ),
    SourceInfo(
        "wikivoyage", "Wikivoyage", "Lifestyle",
        "Free travel guides for destinations around the world.",
        "https://www.wikivoyage.org", "https://en.wikivoyage.org", "globe", "#006699",
    ),
    SourceInfo(
        "themealdb", "TheMealDB", "Lifestyle",
        "Recipes with ingredient lists, instructions, and photos from TheMealDB.",
        "https://www.themealdb.com", "https://www.themealdb.com", "utensils", "#E07A5F",
    ),
    SourceInfo(
        "artic", "Art Institute of Chicago", "Lifestyle",
        "Artworks, artists, and collection highlights from the Art Institute of Chicago.",
        "https://www.artic.edu", "https://www.artic.edu/collection", "palette", "#8B1E3F",
    ),
    SourceInfo(
        "steam", "Steam", "Games",
        "PC games with descriptions, genres, prices, and artwork from the Steam store.",
        "https://store.steampowered.com", "https://store.steampowered.com", "gamepad", "#1B2838",
    ),
    SourceInfo(
        "stackexchange", "Stack Exchange", "Code",
        "Practical Q&As across 18 communities for tech, cooking, home improvement, gardening, travel, money, parenting, fitness, cars, outdoors, pets, and more.",
        "https://stackexchange.com", "https://stackexchange.com", "stack", "#2F6FB3",
    ),
    SourceInfo(
        "tvmaze", "TVmaze", "Media",
        "TV show guides with summaries, genres, ratings, and posters.",
        "https://www.tvmaze.com", "https://www.tvmaze.com", "tv", "#3C948B",
    ),
    SourceInfo(
        "nytimes", "The New York Times", "News",
        "Top stories, world, technology, science, business, and sports from The New York Times.",
        "https://www.nytimes.com", "https://www.nytimes.com", "news", "#111827",
    ),
    SourceInfo(
        "nbcnews", "NBC News", "News",
        "Breaking news, politics, business, and world reporting from NBC News.",
        "https://www.nbcnews.com", "https://www.nbcnews.com", "news", "#1F6FEB",
    ),
    SourceInfo(
        "cbsnews", "CBS News", "News",
        "Top stories and technology reporting from CBS News.",
        "https://www.cbsnews.com", "https://www.cbsnews.com", "news", "#B91C1C",
    ),
    SourceInfo(
        "cnet", "CNET", "News",
        "Technology news, reviews, and buying guides from CNET.",
        "https://www.cnet.com", "https://www.cnet.com", "news", "#E4422B",
    ),
    SourceInfo(
        "engadget", "Engadget", "News",
        "Consumer technology news and reviews from Engadget.",
        "https://www.engadget.com", "https://www.engadget.com", "news", "#0F766E",
    ),
    SourceInfo(
        "pcgamer", "PC Gamer", "Games",
        "PC gaming news, reviews, and hardware coverage from PC Gamer.",
        "https://www.pcgamer.com", "https://www.pcgamer.com", "gamepad", "#B91C1C",
    ),
    SourceInfo(
        "polygon", "Polygon", "Games",
        "Video game and entertainment news from Polygon.",
        "https://www.polygon.com", "https://www.polygon.com", "gamepad", "#D6336C",
    ),
    SourceInfo(
        "pitchfork", "Pitchfork", "Media",
        "Music news, reviews, and coverage from Pitchfork.",
        "https://pitchfork.com", "https://pitchfork.com", "play", "#111827",
    ),
    SourceInfo(
        "slickdeals", "Slickdeals", "Shopping",
        "Frontpage shopping deals, discounts, and product offers from Slickdeals.",
        "https://slickdeals.net", "https://slickdeals.net/deals/", "bag", "#E8590C",
    ),
    SourceInfo(
        "clevelandart", "Cleveland Museum of Art", "Lifestyle",
        "Open-access artworks, descriptions, and images from the Cleveland Museum of Art.",
        "https://www.clevelandart.org", "https://www.clevelandart.org/art/collection", "palette", "#7C2D12",
    ),
    SourceInfo(
        "openfoodfacts", "Open Food Facts", "Shopping",
        "Packaged food products with ingredients, Nutri-Score grades, and photos from Open Food Facts.",
        "https://world.openfoodfacts.org", "https://world.openfoodfacts.org", "utensils", "#2563EB",
    ),
    SourceInfo(
        "f34rless", "f34rless.dev", "Community",
        "Portfolio, projects, services, and artwork from developer f34rless.",
        "https://f34rless.dev", "https://f34rless.dev/projects", "code", "#7C3AED",
    ),
    SourceInfo(
        "wikibooks", "Wikibooks", "Knowledge",
        "Open textbooks and study guides from Wikibooks.",
        "https://www.wikibooks.org", "https://en.wikibooks.org", "book", "#006699",
    ),
    SourceInfo(
        "macrumors", "MacRumors", "News",
        "Apple news, rumors, reviews, and buying guides from MacRumors.",
        "https://www.macrumors.com", "https://www.macrumors.com", "news", "#7D4698",
    ),
    SourceInfo(
        "ninetofivemac", "9to5Mac", "News",
        "Apple news, leaks, reviews, and how-tos from 9to5Mac.",
        "https://9to5mac.com", "https://9to5mac.com", "news", "#E11D48",
    ),
    SourceInfo(
        "ninetofivegoogle", "9to5Google", "News",
        "Google, Android, Chrome, and Pixel news from 9to5Google.",
        "https://9to5google.com", "https://9to5google.com", "news", "#2563EB",
    ),
    SourceInfo(
        "androidpolice", "Android Police", "News",
        "Android news, app coverage, and tips from Android Police.",
        "https://www.androidpolice.com", "https://www.androidpolice.com", "news", "#16A34A",
    ),
    SourceInfo(
        "androidcentral", "Android Central", "News",
        "Android news, phone reviews, and accessories coverage from Android Central.",
        "https://www.androidcentral.com", "https://www.androidcentral.com", "news", "#0EA5E9",
    ),
    SourceInfo(
        "skynews", "Sky News", "News",
        "Breaking UK and world news from Sky News.",
        "https://news.sky.com", "https://news.sky.com", "news", "#D62828",
    ),
    SourceInfo(
        "theatlantic", "The Atlantic", "News",
        "Culture, politics, science, and world affairs from The Atlantic.",
        "https://www.theatlantic.com", "https://www.theatlantic.com", "news", "#111827",
    ),
    SourceInfo(
        "bbcsport", "BBC Sport", "Sports",
        "Football, tennis, F1, cricket, rugby, and sports news from BBC Sport.",
        "https://www.bbc.com/sport", "https://www.bbc.com/sport", "trophy", "#BB1919",
    ),
    SourceInfo(
        "gamesradar", "GamesRadar+", "Games",
        "Gaming news, reviews, guides, and entertainment coverage from GamesRadar+.",
        "https://www.gamesradar.com", "https://www.gamesradar.com", "gamepad", "#E11D48",
    ),
    SourceInfo(
        "nintendolife", "Nintendo Life", "Games",
        "Nintendo news, reviews, and retro coverage from Nintendo Life.",
        "https://www.nintendolife.com", "https://www.nintendolife.com", "gamepad", "#E60012",
    ),
    SourceInfo(
        "collider", "Collider", "Media",
        "Film and television news, reviews, and interviews from Collider.",
        "https://collider.com", "https://collider.com", "play", "#D97706",
    ),
    SourceInfo(
        "denofgeek", "Den of Geek", "Media",
        "TV, film, and genre entertainment news from Den of Geek.",
        "https://www.denofgeek.com", "https://www.denofgeek.com", "play", "#0F766E",
    ),
    SourceInfo(
        "bonappetit", "Bon Appétit", "Lifestyle",
        "Recipes, cooking guides, and food culture from Bon Appétit.",
        "https://www.bonappetit.com", "https://www.bonappetit.com", "utensils", "#B91C1C",
    ),
    SourceInfo(
        "healthline", "Healthline", "Lifestyle",
        "Health news, wellness research, and condition guides from Healthline.",
        "https://www.healthline.com", "https://www.healthline.com", "spark", "#0F766E",
    ),
    SourceInfo(
        "tasteofhome", "Taste of Home", "Lifestyle",
        "Recipes, cooking tips, and food ideas from Taste of Home.",
        "https://www.tasteofhome.com", "https://www.tasteofhome.com", "utensils", "#B45309",
    ),
    SourceInfo(
        "nomadicmatt", "Nomadic Matt", "Lifestyle",
        "Budget travel tips, destination guides, and travel advice from Nomadic Matt.",
        "https://www.nomadicmatt.com", "https://www.nomadicmatt.com", "globe", "#0EA5E9",
    ),
    SourceInfo(
        "xda", "XDA Developers", "News",
        "Android, technology, and developer news from XDA Developers.",
        "https://www.xda-developers.com", "https://www.xda-developers.com", "news", "#DC2626",
    ),
    SourceInfo(
        "howtogeek", "How-To Geek", "News",
        "Technology explainers, tips, and product guides from How-To Geek.",
        "https://www.howtogeek.com", "https://www.howtogeek.com", "news", "#0284C7",
    ),
    SourceInfo(
        'foxnews', 'Fox News', 'News',
        'Breaking news, politics, business, health, and sports coverage from Fox News.',
        'https://www.foxnews.com/', 'https://www.foxnews.com/', 'news', '#B91C1C',
    ),
    SourceInfo(
        'washingtonpost', 'The Washington Post', 'News',
        'National, world, politics, business, technology, and health reporting from The Washington Post.',
        'https://www.washingtonpost.com/', 'https://www.washingtonpost.com/', 'news', '#111827',
    ),
    SourceInfo(
        'axios', 'Axios', 'News',
        'Concise, smart news coverage of politics, business, technology, health, and the world from Axios.',
        'https://www.axios.com/', 'https://www.axios.com/', 'news', '#7C3AED',
    ),
    SourceInfo(
        'newsweek', 'Newsweek', 'News',
        'World, politics, technology, health, and culture reporting from Newsweek.',
        'https://www.newsweek.com/', 'https://www.newsweek.com/', 'news', '#C8102E',
    ),
    SourceInfo(
        'time', 'TIME', 'News',
        'World news, politics, business, health, science, and entertainment from TIME.',
        'https://time.com/', 'https://time.com/', 'news', '#E11D48',
    ),
    SourceInfo(
        'bloomberg', 'Bloomberg', 'News',
        'Markets, business, technology, politics, and global finance news from Bloomberg.',
        'https://www.bloomberg.com/', 'https://www.bloomberg.com/', 'paper', '#111827',
    ),
    SourceInfo(
        'economist', 'The Economist', 'News',
        'Global affairs, business, finance, science, and culture analysis from The Economist.',
        'https://www.economist.com/', 'https://www.economist.com/', 'paper', '#E3120B',
    ),
    SourceInfo(
        'thehill', 'The Hill', 'News',
        'Congress, campaigns, policy, business, and health news from The Hill.',
        'https://thehill.com/', 'https://thehill.com/', 'news', '#1F2937',
    ),
    SourceInfo(
        'cnbc', 'CNBC', 'News',
        'Markets, investing, technology, personal finance, and economy news from CNBC.',
        'https://www.cnbc.com/', 'https://www.cnbc.com/', 'paper', '#005594',
    ),
    SourceInfo(
        'marketwatch', 'MarketWatch', 'News',
        'Stock market, investing, personal finance, and economic news from MarketWatch.',
        'https://www.marketwatch.com/', 'https://www.marketwatch.com/', 'paper', '#0066CC',
    ),
    SourceInfo(
        'nerdwallet', 'NerdWallet', 'News',
        'Credit cards, loans, mortgages, insurance, investing, and money advice from NerdWallet.',
        'https://www.nerdwallet.com/', 'https://www.nerdwallet.com/', 'paper', '#00A862',
    ),
    SourceInfo(
        'fortune', 'Fortune', 'News',
        'Business, finance, technology, leadership, and global economy coverage from Fortune.',
        'https://fortune.com/', 'https://fortune.com/', 'paper', '#B45309',
    ),
    SourceInfo(
        'forbes', 'Forbes', 'News',
        'Business, technology, money, leadership, and entrepreneurship coverage from Forbes.',
        'https://www.forbes.com/', 'https://www.forbes.com/', 'paper', '#111827',
    ),
    SourceInfo(
        'motleyfool', 'The Motley Fool', 'News',
        'Investing ideas, stock market analysis, personal finance, and retirement guidance from The Motley Fool.',
        'https://www.fool.com/', 'https://www.fool.com/', 'paper', '#0F766E',
    ),
    SourceInfo(
        'businessinsider', 'Business Insider', 'News',
        'Business, finance, tech, markets, retail, and lifestyle news from Business Insider.',
        'https://www.businessinsider.com/', 'https://www.businessinsider.com/', 'paper', '#1D4ED8',
    ),
    SourceInfo(
        'gizmodo', 'Gizmodo', 'News',
        'Technology, science, AI, gadgets, and culture news from Gizmodo.',
        'https://gizmodo.com/', 'https://gizmodo.com/', 'spark', '#D92626',
    ),
    SourceInfo(
        'mashable', 'Mashable', 'News',
        'Digital culture, technology, entertainment, science, and trending news from Mashable.',
        'https://mashable.com/', 'https://mashable.com/', 'news', '#0EA5E9',
    ),
    SourceInfo(
        'zdnet', 'ZDNET', 'News',
        'Technology news, product reviews, business IT, and practical advice from ZDNET.',
        'https://www.zdnet.com/', 'https://www.zdnet.com/', 'paper', '#0F766E',
    ),
    SourceInfo(
        'makeuseof', 'MakeUseOf', 'News',
        'Practical tech guides, how-tos, app recommendations, and explainers from MakeUseOf.',
        'https://www.makeuseof.com/', 'https://www.makeuseof.com/', 'paper', '#2563EB',
    ),
    SourceInfo(
        'digitaltrends', 'Digital Trends', 'News',
        'Technology, mobile, computing, gaming, entertainment, and product reviews from Digital Trends.',
        'https://www.digitaltrends.com/', 'https://www.digitaltrends.com/', 'spark', '#0EA5E9',
    ),
    SourceInfo(
        'tomshardware', "Tom's Hardware", 'News',
        'PC hardware, CPUs, GPUs, reviews, builds, and technology news from Tom’s Hardware.',
        'https://www.tomshardware.com/', 'https://www.tomshardware.com/', 'terminal', '#B91C1C',
    ),
    SourceInfo(
        'androidauthority', 'Android Authority', 'News',
        'Android news, phone reviews, tips, and deals from Android Authority.',
        'https://www.androidauthority.com/', 'https://www.androidauthority.com/', 'news', '#16A34A',
    ),
    SourceInfo(
        'theregister', 'The Register', 'News',
        'Enterprise tech, security, AI, software, systems, and offbeat IT news from The Register.',
        'https://www.theregister.com/', 'https://www.theregister.com/', 'terminal', '#E11D48',
    ),
    SourceInfo(
        'prevention', 'Prevention', 'Lifestyle',
        'Practical health, fitness, nutrition, beauty, and wellness advice from Prevention.',
        'https://www.prevention.com/', 'https://www.prevention.com/', 'spark', '#0D9488',
    ),
    SourceInfo(
        'womenshealth', "Women's Health", 'Lifestyle',
        'Fitness, health, nutrition, beauty, and wellness advice from Women’s Health.',
        'https://www.womenshealthmag.com/', 'https://www.womenshealthmag.com/', 'spark', '#DB2777',
    ),
    SourceInfo(
        'statnews', 'STAT News', 'Lifestyle',
        'Biotech, pharma, public health, and medical research reporting from STAT News.',
        'https://www.statnews.com/', 'https://www.statnews.com/', 'spark', '#B91C1C',
    ),
    SourceInfo(
        'medicalxpress', 'Medical Xpress', 'Lifestyle',
        'Medical research news, condition summaries, treatments, and health science from Medical Xpress.',
        'https://medicalxpress.com/', 'https://medicalxpress.com/', 'spark', '#0F766E',
    ),
    SourceInfo(
        'sciencedaily', 'ScienceDaily Health', 'Lifestyle',
        'Health and medical science news, research summaries, and wellness studies from ScienceDaily.',
        'https://www.sciencedaily.com/', 'https://www.sciencedaily.com/news/health_medicine/', 'spark', '#2563EB',
    ),
    SourceInfo(
        'bbcgoodfood', 'BBC Good Food', 'Lifestyle',
        'Tested recipes, cooking guides, meal ideas, and food advice from BBC Good Food.',
        'https://www.bbcgoodfood.com/', 'https://www.bbcgoodfood.com/', 'utensils', '#B45309',
    ),
    SourceInfo(
        'delish', 'Delish', 'Lifestyle',
        'Easy recipes, party food, holiday dishes, and kitchen ideas from Delish.',
        'https://www.delish.com/', 'https://www.delish.com/', 'utensils', '#DC2626',
    ),
    SourceInfo(
        'epicurious', 'Epicurious', 'Lifestyle',
        'Recipes, cooking techniques, ingredients, and kitchen advice from Epicurious.',
        'https://www.epicurious.com/', 'https://www.epicurious.com/', 'utensils', '#111827',
    ),
    SourceInfo(
        'budgetbytes', 'Budget Bytes', 'Lifestyle',
        'Affordable, easy recipes with step-by-step photos and meal plans from Budget Bytes.',
        'https://www.budgetbytes.com/', 'https://www.budgetbytes.com/', 'utensils', '#16A34A',
    ),
    SourceInfo(
        'skinnytaste', 'Skinnytaste', 'Lifestyle',
        'Healthy, lightened-up recipes, meal plans, and cooking ideas from Skinnytaste.',
        'https://www.skinnytaste.com/', 'https://www.skinnytaste.com/', 'utensils', '#0EA5E9',
    ),
    SourceInfo(
        'loveandlemons', 'Love and Lemons', 'Lifestyle',
        'Seasonal vegetarian recipes, dinner ideas, and cooking guides from Love and Lemons.',
        'https://www.loveandlemons.com/', 'https://www.loveandlemons.com/', 'utensils', '#16A34A',
    ),
    SourceInfo(
        'spendwithpennies', 'Spend With Pennies', 'Lifestyle',
        'Easy, budget-friendly dinner recipes, slow cooker meals, and comfort food from Spend With Pennies.',
        'https://www.spendwithpennies.com/', 'https://www.spendwithpennies.com/', 'utensils', '#B45309',
    ),
    SourceInfo(
        'thepioneerwoman', 'The Pioneer Woman', 'Lifestyle',
        'Home cooking recipes, country living, home ideas, and family lifestyle from The Pioneer Woman.',
        'https://www.thepioneerwoman.com/', 'https://www.thepioneerwoman.com/', 'utensils', '#D97706',
    ),
    SourceInfo(
        'wirecutter', 'Wirecutter', 'Shopping',
        'Independent product reviews, buying guides, and daily deals from Wirecutter.',
        'https://www.nytimes.com/wirecutter/', 'https://www.nytimes.com/wirecutter/', 'bag', '#2563EB',
    ),
    SourceInfo(
        'sportsillustrated', 'Sports Illustrated', 'Sports',
        'NFL, NBA, MLB, college, and soccer news, analysis, and features from Sports Illustrated.',
        'https://www.si.com/', 'https://www.si.com/', 'trophy', '#B91C1C',
    ),
    SourceInfo(
        'skysports', 'Sky Sports', 'Sports',
        'Football, F1, cricket, rugby, tennis, golf, and sports news from Sky Sports.',
        'https://www.skysports.com/', 'https://www.skysports.com/', 'trophy', '#E11D48',
    ),
    SourceInfo(
        'yahoosports', 'Yahoo Sports', 'Sports',
        'NFL, NBA, MLB, college sports, fantasy advice, and sports news from Yahoo Sports.',
        'https://sports.yahoo.com/', 'https://sports.yahoo.com/', 'trophy', '#7C3AED',
    ),
    SourceInfo(
        'mlb', 'MLB.com', 'Sports',
        'Major League Baseball news, scores, standings, stats, and schedules from MLB.com.',
        'https://www.mlb.com/', 'https://www.mlb.com/', 'trophy', '#1D4ED8',
    ),
    SourceInfo(
        'variety', 'Variety', 'Media',
        'Film, TV, music, awards, and entertainment business news from Variety.',
        'https://variety.com/', 'https://variety.com/', 'play', '#B91C1C',
    ),
    SourceInfo(
        'hollywoodreporter', 'The Hollywood Reporter', 'Media',
        'Film, TV, music, awards, and entertainment business news from The Hollywood Reporter.',
        'https://www.hollywoodreporter.com/', 'https://www.hollywoodreporter.com/', 'play', '#111827',
    ),
    SourceInfo(
        'rollingstone', 'Rolling Stone', 'Media',
        'Music, TV and movies, culture, politics, and entertainment news from Rolling Stone.',
        'https://www.rollingstone.com/', 'https://www.rollingstone.com/', 'play', '#DC2626',
    ),
    SourceInfo(
        'billboard', 'Billboard', 'Media',
        'Music news, charts, album and song releases, and music business coverage from Billboard.',
        'https://www.billboard.com/', 'https://www.billboard.com/', 'play', '#0EA5E9',
    ),
    SourceInfo(
        'ign', 'IGN', 'Games',
        'Video game news, reviews, guides, movies, and TV coverage from IGN.',
        'https://www.ign.com/', 'https://www.ign.com/', 'gamepad', '#E11D48',
    ),
    SourceInfo(
        'gamespot', 'GameSpot', 'Games',
        'Video game news, reviews, guides, videos, and deals from GameSpot.',
        'https://www.gamespot.com/', 'https://www.gamespot.com/', 'gamepad', '#D97706',
    ),
    SourceInfo(
        'eurogamer', 'Eurogamer', 'Games',
        'Video game news, reviews, features, guides, and videos from Eurogamer.',
        'https://www.eurogamer.net/', 'https://www.eurogamer.net/', 'gamepad', '#2563EB',
    ),
    SourceInfo(
        'cntraveler', 'Condé Nast Traveler', 'Lifestyle',
        'Destination guides, hotel reviews, travel tips, and style from Condé Nast Traveler.',
        'https://www.cntraveler.com/', 'https://www.cntraveler.com/', 'globe', '#0F766E',
    ),
    SourceInfo(
        'thepointsguy', 'The Points Guy', 'Lifestyle',
        'Travel credit cards, points and miles, flight deals, and trip planning advice from The Points Guy.',
        'https://thepointsguy.com/', 'https://thepointsguy.com/', 'globe', '#0EA5E9',
    ),
    SourceInfo(
        'skift', 'Skift', 'Lifestyle',
        'Travel industry news, airline and hotel trends, tourism, and travel business intelligence from Skift.',
        'https://skift.com/', 'https://skift.com/', 'globe', '#111827',
    ),
    SourceInfo(
        'architecturaldigest', 'Architectural Digest', 'Lifestyle',
        'Interior design, architecture, decorating ideas, celebrity homes, and shopping from Architectural Digest.',
        'https://www.architecturaldigest.com/', 'https://www.architecturaldigest.com/', 'palette', '#111827',
    ),
    SourceInfo(
        'countryliving', 'Country Living', 'Lifestyle',
        'Country home decorating, gardening, recipes, crafts, and rural lifestyle ideas from Country Living.',
        'https://www.countryliving.com/', 'https://www.countryliving.com/', 'palette', '#B45309',
    ),
    SourceInfo(
        'housebeautiful', 'House Beautiful', 'Lifestyle',
        'Interior design inspiration, decorating ideas, room makeovers, and home shopping from House Beautiful.',
        'https://www.housebeautiful.com/', 'https://www.housebeautiful.com/', 'palette', '#0EA5E9',
    ),
    SourceInfo(
        'goodhousekeeping', 'Good Housekeeping', 'Lifestyle',
        'Home advice, recipes, health, product reviews, and everyday life tips from Good Housekeeping.',
        'https://www.goodhousekeeping.com/', 'https://www.goodhousekeeping.com/', 'palette', '#DC2626',
    ),
    SourceInfo(
        'familyhandyman', 'Family Handyman', 'Lifestyle',
        'DIY projects, home improvement guides, repairs, tools, and gardening tips from Family Handyman.',
        'https://www.familyhandyman.com/', 'https://www.familyhandyman.com/', 'palette', '#0F766E',
    ),
    SourceInfo(
        'techradar', 'TechRadar', 'News',
        'Technology news, product reviews, buying guides, and how-tos from TechRadar.',
        'https://www.techradar.com/', 'https://www.techradar.com/', 'news', '#E11D48',
    ),
    SourceInfo(
        'bleepingcomputer', 'BleepingComputer', 'News',
        'Cybersecurity news, malware alerts, vulnerability coverage, and technology security analysis from BleepingComputer.',
        'https://www.bleepingcomputer.com/', 'https://www.bleepingcomputer.com/', 'terminal', '#DC2626',
    ),
    SourceInfo(
        'krebs', 'Krebs on Security', 'News',
        'Investigative cybersecurity reporting, breach analysis, and fraud coverage from Brian Krebs.',
        'https://krebsonsecurity.com/', 'https://krebsonsecurity.com/', 'terminal', '#111827',
    ),
    SourceInfo(
        'neowin', 'Neowin', 'News',
        'Microsoft, Windows, software, gaming, and technology news from Neowin.',
        'https://www.neowin.net/', 'https://www.neowin.net/', 'news', '#0EA5E9',
    ),
    SourceInfo(
        'windowscentral', 'Windows Central', 'News',
        'Windows 11, PC hardware, Xbox, and Microsoft news, reviews, and guides from Windows Central.',
        'https://www.windowscentral.com/', 'https://www.windowscentral.com/', 'news', '#0078D4',
    ),
    SourceInfo(
        'phonearena', 'PhoneArena', 'News',
        'Smartphone news, reviews, comparisons, specs, and deals from PhoneArena.',
        'https://www.phonearena.com/', 'https://www.phonearena.com/', 'news', '#2563EB',
    ),
    SourceInfo(
        'gsmarena', 'GSMArena', 'News',
        'Phone reviews, specifications, rumors, and mobile industry news from GSMArena.',
        'https://www.gsmarena.com/', 'https://www.gsmarena.com/', 'news', '#0F766E',
    ),
    SourceInfo(
        'rockpapershotgun', 'Rock Paper Shotgun', 'Games',
        'PC gaming news, reviews, guides, features, and hardware coverage from Rock Paper Shotgun.',
        'https://www.rockpapershotgun.com/', 'https://www.rockpapershotgun.com/', 'gamepad', '#B91C1C',
    ),
    SourceInfo(
        'destructoid', 'Destructoid', 'Games',
        'Video game news, reviews, features, guides, and entertainment coverage from Destructoid.',
        'https://www.destructoid.com/', 'https://www.destructoid.com/', 'gamepad', '#D97706',
    ),
    SourceInfo(
        'nintendoeverything', 'Nintendo Everything', 'Games',
        'Nintendo Switch news, reviews, guides, release dates, and rumors from Nintendo Everything.',
        'https://nintendoeverything.com/', 'https://nintendoeverything.com/', 'gamepad', '#E60012',
    ),
    SourceInfo(
        'pushsquare', 'Push Square', 'Games',
        'PlayStation news, PS5 reviews, guides, features, and game releases from Push Square.',
        'https://www.pushsquare.com/', 'https://www.pushsquare.com/', 'gamepad', '#1D4ED8',
    ),
    SourceInfo(
        'indiewire', 'IndieWire', 'Media',
        'Film, TV, streaming, awards, reviews, and entertainment industry news from IndieWire.',
        'https://www.indiewire.com/', 'https://www.indiewire.com/', 'play', '#111827',
    ),
    SourceInfo(
        'slashfilm', '/Film', 'Media',
        'Movie and TV news, reviews, trailers, features, and genre entertainment from /Film.',
        'https://www.slashfilm.com/', 'https://www.slashfilm.com/', 'play', '#DC2626',
    ),
    SourceInfo(
        'cookieandkate', 'Cookie and Kate', 'Lifestyle',
        'Vegetarian recipes, seasonal cooking, and easy meal ideas from Cookie and Kate.',
        'https://cookieandkate.com/', 'https://cookieandkate.com/', 'utensils', '#F97316',
    ),
    SourceInfo(
        'pinchofyum', 'Pinch of Yum', 'Lifestyle',
        'Easy recipes, dinner ideas, and cooking guides from Pinch of Yum.',
        'https://pinchofyum.com/', 'https://pinchofyum.com/', 'utensils', '#E11D48',
    ),
    SourceInfo(
        'elledecor', 'ELLE Decor', 'Lifestyle',
        'Interior design, decorating ideas, architecture, trends, and shopping from ELLE Decor.',
        'https://www.elledecor.com/', 'https://www.elledecor.com/', 'palette', '#111827',
    ),
    SourceInfo(
        'veranda', 'Veranda', 'Lifestyle',
        'Interior design, decorating, travel, food, and lifestyle ideas from Veranda.',
        'https://www.veranda.com/', 'https://www.veranda.com/', 'palette', '#0F766E',
    ),
    SourceInfo(
        'domino', 'Domino', 'Lifestyle',
        'Home design, decorating ideas, shopping, renovations, and lifestyle inspiration from Domino.',
        'https://www.domino.com/', 'https://www.domino.com/', 'palette', '#7C3AED',
    ),
    SourceInfo(
        'openalex', 'OpenAlex', 'Knowledge',
        'Recent open scholarly works, citations, and abstracts across science, health, AI, and the humanities.',
        'https://openalex.org/', 'https://docs.openalex.org/', 'book', '#0F766E',
    ),
    SourceInfo(
        'wikimedia', 'Wikimedia Commons', 'Media',
        'Freely licensed photos, diagrams, and artwork from Wikimedia Commons.',
        'https://commons.wikimedia.org/', 'https://commons.wikimedia.org/wiki/Main_Page', 'palette', '#0369A1',
    ),
    SourceInfo(
        'openverse', 'Openverse', 'Media',
        'Openly licensed images, photos, and illustrations from the Openverse search index.',
        'https://openverse.org/', 'https://openverse.org/', 'palette', '#2563EB',
    ),
    SourceInfo(
        'independent', 'The Independent', 'News',
        'News, politics, world affairs, business, and lifestyle reporting from The Independent.',
        'https://www.independent.co.uk/', 'https://www.independent.co.uk/', 'news', '#B91C1C',
    ),
    SourceInfo(
        'euronews', 'Euronews', 'News',
        'European and world news, business, technology, science, and culture from Euronews.',
        'https://www.euronews.com/', 'https://www.euronews.com/', 'news', '#003399',
    ),
    SourceInfo(
        'france24', 'France 24', 'News',
        'International news, analysis, and world affairs from France 24.',
        'https://www.france24.com/', 'https://www.france24.com/en/', 'globe', '#0B3B8C',
    ),
    SourceInfo(
        'dw', 'Deutsche Welle', 'News',
        'German and international news, politics, business, science, and culture from Deutsche Welle.',
        'https://www.dw.com/', 'https://www.dw.com/en/', 'globe', '#0B5FA5',
    ),
    SourceInfo(
        'abcnews', 'ABC News', 'News',
        'Top stories, U.S. news, world news, politics, business, and technology from ABC News.',
        'https://abcnews.go.com/', 'https://abcnews.go.com/', 'news', '#111827',
    ),
    SourceInfo(
        'latimes', 'Los Angeles Times', 'News',
        'California, U.S., and world news, business, entertainment, and culture from the Los Angeles Times.',
        'https://www.latimes.com/', 'https://www.latimes.com/', 'news', '#111827',
    ),
    SourceInfo(
        'politico', 'Politico', 'News',
        'Politics, policy, Congress, campaigns, and government news from Politico.',
        'https://www.politico.com/', 'https://www.politico.com/', 'news', '#C8102E',
    ),
    SourceInfo(
        'thenextweb', 'TNW', 'News',
        'Technology, startups, programming, and digital culture news from TNW.',
        'https://thenextweb.com/', 'https://thenextweb.com/', 'news', '#EC4899',
    ),
    SourceInfo(
        'slashdot', 'Slashdot', 'News',
        'Technology news, Linux, science, programming, and IT discussion from Slashdot.',
        'https://slashdot.org/', 'https://slashdot.org/', 'terminal', '#0F766E',
    ),
    SourceInfo(
        'newscientist', 'New Scientist', 'News',
        'Science news, discoveries, space, health, technology, and environment reporting from New Scientist.',
        'https://www.newscientist.com/', 'https://www.newscientist.com/', 'spark', '#1D4ED8',
    ),
    SourceInfo(
        'smithsonianmag', 'Smithsonian Magazine', 'Knowledge',
        'History, science, nature, archaeology, art, and culture stories from Smithsonian Magazine.',
        'https://www.smithsonianmag.com/', 'https://www.smithsonianmag.com/', 'book', '#B45309',
    ),
    SourceInfo(
        'physorg', 'Phys.org', 'Knowledge',
        'Physics, space, earth science, technology, and research news from Phys.org.',
        'https://phys.org/', 'https://phys.org/', 'paper', '#0F766E',
    ),
    SourceInfo(
        'lithub', 'Literary Hub', 'Books',
        'Book news, fiction, poetry, criticism, interviews, and literary culture from Literary Hub.',
        'https://lithub.com/', 'https://lithub.com/', 'book', '#7C3AED',
    ),
    SourceInfo(
        'minimalistbaker', 'Minimalist Baker', 'Lifestyle',
        'Simple plant-based recipes, easy meals, and cooking tips from Minimalist Baker.',
        'https://minimalistbaker.com/', 'https://minimalistbaker.com/', 'utensils', '#16A34A',
    ),
    SourceInfo(
        'halfbakedharvest', 'Half Baked Harvest', 'Lifestyle',
        'Seasonal recipes, cozy dinners, holiday meals, and baking ideas from Half Baked Harvest.',
        'https://www.halfbakedharvest.com/', 'https://www.halfbakedharvest.com/', 'utensils', '#D97706',
    ),
    SourceInfo(
        'recipetineats', 'RecipeTin Eats', 'Lifestyle',
        'Easy dinner recipes, family meals, and reliable home cooking from RecipeTin Eats.',
        'https://www.recipetineats.com/', 'https://www.recipetineats.com/', 'utensils', '#E11D48',
    ),
    SourceInfo(
        'smittenkitchen', 'Smitten Kitchen', 'Lifestyle',
        'Approachable recipes, baking projects, and home-cooking favorites from Smitten Kitchen.',
        'https://smittenkitchen.com/', 'https://smittenkitchen.com/', 'utensils', '#B45309',
    ),
    SourceInfo(
        'espn', 'ESPN', 'Sports',
        'Sports news, scores, analysis, and highlights across the NFL, NBA, MLB, NHL, and college sports from ESPN.',
        'https://www.espn.com/', 'https://www.espn.com/', 'trophy', '#DC2626',
    ),
    SourceInfo(
        'sbnation', 'SB Nation', 'Sports',
        'Sports news, team communities, analysis, and commentary from SB Nation.',
        'https://www.sbnation.com/', 'https://www.sbnation.com/', 'trophy', '#1D4ED8',
    ),
    SourceInfo(
        'runnersworld', "Runner's World", 'Sports',
        'Running advice, training plans, shoe reviews, race coverage, and fitness guidance from Runner’s World.',
        'https://www.runnersworld.com/', 'https://www.runnersworld.com/', 'trophy', '#DC2626',
    ),
    SourceInfo(
        'deadline', 'Deadline', 'Media',
        'Entertainment industry news, film, TV, box office, awards, and Hollywood business from Deadline.',
        'https://deadline.com/', 'https://deadline.com/', 'play', '#111827',
    ),
    SourceInfo(
        'thewrap', 'TheWrap', 'Media',
        'Entertainment, film, TV, streaming, and media business news from TheWrap.',
        'https://www.thewrap.com/', 'https://www.thewrap.com/', 'play', '#B91C1C',
    ),
    SourceInfo(
        'nme', 'NME', 'Media',
        'Music news, album reviews, artist interviews, live gigs, and entertainment from NME.',
        'https://www.nme.com/', 'https://www.nme.com/', 'play', '#E11D48',
    ),
    SourceInfo(
        'consequence', 'Consequence', 'Media',
        'Music, film, TV news, reviews, interviews, and entertainment coverage from Consequence.',
        'https://consequence.net/', 'https://consequence.net/', 'play', '#7C3AED',
    ),
    SourceInfo(
        'caranddriver', 'Car and Driver', 'News',
        'Car reviews, buying guides, automotive news, road tests, and features from Car and Driver.',
        'https://www.caranddriver.com/', 'https://www.caranddriver.com/', 'news', '#1D4ED8',
    ),
    SourceInfo(
        'jalopnik', 'Jalopnik', 'News',
        'Car news, reviews, automotive culture, tips, and features from Jalopnik.',
        'https://jalopnik.com/', 'https://jalopnik.com/', 'news', '#DC2626',
    ),
    SourceInfo(
        'thedrive', 'The Drive', 'News',
        'Automotive news, car reviews, features, culture, and buying advice from The Drive.',
        'https://www.thedrive.com/', 'https://www.thedrive.com/', 'news', '#111827',
    ),
    SourceInfo(
        'pornhub', 'Pornhub', 'Media',
        'Video clips and channels from Pornhub.',
        'https://www.pornhub.com/', 'https://www.pornhub.com/', 'play', '#F59E0B', True,
    ),
    SourceInfo(
        'xvideos', 'XVideos', 'Media',
        'Video clips and channels from XVideos.',
        'https://www.xvideos.com/', 'https://www.xvideos.com/', 'play', '#E11D48', True,
    ),
    SourceInfo(
        'xnxx', 'XNXX', 'Media',
        'Video clips and channels from XNXX.',
        'https://www.xnxx.com/', 'https://www.xnxx.com/', 'play', '#DC2626', True,
    ),
    SourceInfo(
        'xhamster', 'xHamster', 'Media',
        'Video clips and channels from xHamster.',
        'https://xhamster.com/', 'https://xhamster.com/', 'play', '#F59E0B', True,
    ),
    SourceInfo(
        'redtube', 'RedTube', 'Media',
        'Video clips and channels from RedTube.',
        'https://www.redtube.com/', 'https://www.redtube.com/', 'play', '#EF4444', True,
    ),
    SourceInfo(
        'eporner', 'EPORNER', 'Media',
        'Video clips and channels from EPORNER.',
        'https://www.eporner.com/', 'https://www.eporner.com/', 'play', '#22C55E', True,
    ),
    SourceInfo(
        'redgifs', 'RedGifs', 'Media',
        'Short video clips from RedGifs creators.',
        'https://www.redgifs.com/', 'https://www.redgifs.com/', 'play', '#14B8A6', True,
    ),
    SourceInfo(
        'tnaflix', 'TNAFlix', 'Media',
        'Video clips and channels from TNAFlix.',
        'https://www.tnaflix.com/', 'https://www.tnaflix.com/', 'play', '#3B82F6', True,
    ),
    SourceInfo(
        'xozilla', 'Xozilla', 'Media',
        'Video clips and channels from Xozilla.',
        'https://www.xozilla.com/', 'https://www.xozilla.com/', 'play', '#F97316', True,
    ),
    SourceInfo(
        'porn300', 'Porn300', 'Media',
        'Video clips and channels from Porn300.',
        'https://www.porn300.com/', 'https://www.porn300.com/', 'play', '#6366F1', True,
    ),
    SourceInfo(
        'drtuber', 'DrTuber', 'Media',
        'Video clips and channels from DrTuber.',
        'https://www.drtuber.com/', 'https://www.drtuber.com/', 'play', '#0EA5E9', True,
    ),
    SourceInfo(
        'iceporn', 'IcePorn', 'Media',
        'Video clips and channels from IcePorn.',
        'https://www.iceporn.com/', 'https://www.iceporn.com/', 'play', '#06B6D4', True,
    ),
    SourceInfo(
        'viptube', 'VipTube', 'Media',
        'Video clips and channels from VipTube.',
        'https://www.viptube.com/', 'https://www.viptube.com/', 'play', '#8B5CF6', True,
    ),
    SourceInfo(
        'pornhat', 'PornHat', 'Media',
        'Video clips and channels from PornHat.',
        'https://www.pornhat.com/', 'https://www.pornhat.com/', 'play', '#EC4899', True,
    ),
    SourceInfo(
        'redditplus', 'Reddit Communities', 'Community',
        'Additional community posts from Reddit.',
        'https://www.reddit.com/', 'https://www.reddit.com/', 'chat', '#E03D00', True,
    ),
]
SOURCES: dict[str, SourceInfo] = {info.slug: info for info in SOURCE_LIST}
DEFAULT_SOURCE_ORDER: list[str] = [info.slug for info in SOURCE_LIST]
NSFW_SOURCE_SLUGS: frozenset[str] = frozenset(info.slug for info in SOURCE_LIST if info.nsfw)
VIDEO_SOURCE_SLUGS: tuple[str, ...] = (
    "youtube", "pornhub", "xvideos", "xnxx", "xhamster", "redtube", "eporner",
    "redgifs", "tnaflix", "xozilla", "porn300", "drtuber", "iceporn", "viptube", "pornhat",
)


def source_meta(slug: str) -> dict:
    info = SOURCES.get(slug)
    if info is None:
        return {}
    return {
        "slug": info.slug,
        "name": info.name,
        "category": info.category,
        "description": info.description,
        "homepage": info.homepage,
        "docsUrl": info.docs_url,
        "icon": info.icon,
        "accent": info.accent,
    }


def manifest_source_fields(slug: str) -> dict:
    info = SOURCES[slug]
    return {
        "source": info.slug,
        "name": info.name,
        "category": info.category,
        "description": info.description,
        "homepage": info.homepage,
        "docsUrl": info.docs_url,
        "icon": info.icon,
        "accent": info.accent,
    }


def run_connector(slug: str, *, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    """Import and run one source connector, deduping and bounding its output."""
    from ..normalize import dedupe_records

    if slug not in SOURCES:
        raise KeyError(f"Unknown source: {slug}")
    module = importlib.import_module(f"{__name__}.{slug}")
    result: ConnectorResult = module.fetch(quick=quick, limit=limit)
    result.records = dedupe_records(result.records, limit=limit)
    return result
