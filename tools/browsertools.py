"""
Browser-facing tools — for anything the user wants to SEE live in a browser
rather than have summarized as text (stock prices, live scores, YouTube videos).

These are distinct from web_search/web_fetch: those return text content for
the model to read and summarize. These tools instead open a real browser
window so the human can look at live, visual, or interactive results
themselves — e.g. a stock chart, a live scoreboard, or an actual video.
"""

import os
import shutil
import subprocess
import webbrowser
import urllib.parse


def _find_chrome():
    """Locate the Chrome executable. Returns None if not found."""
    candidates = [
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return None


def open_url_in_chrome(url):
    """Open a specific URL in Google Chrome. Falls back to the system default
    browser if Chrome isn't found.

    Args:
        url: The full URL to open, e.g. 'https://example.com'

    Returns:
        Confirmation message
    """
    chrome_exe = _find_chrome()
    if chrome_exe:
        subprocess.Popen([chrome_exe, url])
        return f"Opened in Chrome: {url}"

    webbrowser.open(url)
    return f"Chrome not found — opened in default browser instead: {url}"


def search_in_browser(query):
    """Open a live Google search for the query directly in the browser, so the
    user can see current results themselves. Use this for anything the user
    wants to SEE visually and that changes often — stock prices, live sports
    scores, weather, current prices — rather than a text summary.

    Args:
        query: The search query, e.g. 'AAPL stock price' or
               'India vs Australia score'

    Returns:
        Confirmation message
    """
    encoded = urllib.parse.quote_plus(query)
    url = f"https://www.google.com/search?q={encoded}"
    return open_url_in_chrome(url)


SITE_SEARCH_TEMPLATES = {
    #search engines
    "google": "https://www.google.com/search?q={query}",
    "bing": "https://www.bing.com/search?q={query}",
    "duckduckgo": "https://duckduckgo.com/?q={query}",

    # shopping
    "amazon": "https://www.amazon.com/s?k={query}",
    "flipkart": "https://www.flipkart.com/search?q={query}",
    "ebay": "https://www.ebay.com/sch/i.html?_nkw={query}",
    "etsy": "https://www.etsy.com/search?q={query}",

    # vdos
    "youtube": "https://www.youtube.com/results?search_query={query}",
    "spotify": "https://open.spotify.com/search/{query}",
    "netflix": "https://www.netflix.com/search?q={query}",
    "imdb": "https://www.imdb.com/find/?q={query}",

    # prog
    "github": "https://github.com/search?q={query}",
    "stackoverflow": "https://stackoverflow.com/search?q={query}",
    "leetcode": "https://leetcode.com/search/?q={query}",
    
    "huggingface": "https://huggingface.co/models?search={query}",
    "npm": "https://www.npmjs.com/search?q={query}",
    "pypi": "https://pypi.org/search/?q={query}",
    "mdn": "https://developer.mozilla.org/search?q={query}",

    # general info
    "wikipedia": "https://en.wikipedia.org/w/index.php?search={query}",
    "reddit": "https://www.reddit.com/search/?q={query}",

    # socials
    "twitter": "https://twitter.com/search?q={query}",
    "x": "https://twitter.com/search?q={query}",

    # maps 
    "maps": "https://www.google.com/maps/search/{query}",
    "google maps": "https://www.google.com/maps/search/{query}",
}


SITE_ALIASES = {
    "yt": "youtube",
    "gh": "github",
    "wiki": "wikipedia",
    "hf": "huggingface",
    "gmaps": "google maps",
}


def open_site_search(site, query):
    """Search for something on a specific website and open the results in
    Chrome.

    Use this for requests like:
      - "pull up water bottles on amazon"
      - "search python tutorials on youtube"
      - "find react hooks on github"
      - "look up wireless earbuds on flipkart"
      - "search qwen on huggingface"

    Args:
        site: Website name (amazon, github, reddit, youtube, etc.)
        query: Search query

    Returns:
        Confirmation message.
    """

    site_key = site.lower().strip()

    # normalize URLs if the model accidentally passes one
    site_key = site_key.replace("https://", "")
    site_key = site_key.replace("http://", "")
    site_key = site_key.replace("www.", "")
    site_key = site_key.rstrip("/")

    # normalize aliases
    site_key = SITE_ALIASES.get(site_key, site_key)

    encoded_query = urllib.parse.quote_plus(query)

    if site_key in SITE_SEARCH_TEMPLATES:
        url = SITE_SEARCH_TEMPLATES[site_key].format(query=encoded_query)
    else:
        # fallback: Google search scoped to the requested site
        scoped = urllib.parse.quote_plus(f"site:{site_key} {query}")
        url = f"https://www.google.com/search?q={scoped}"

    return open_url_in_chrome(url)


def play_youtube_video(query):
    """Search YouTube for a query and open the top result so it plays in the
    browser. Use this whenever the user asks to watch, play, or see a video
    on a topic.

    Args:
        query: What to search for on YouTube, e.g. 'lofi hip hop radio' or
               'python decorators explained'

    Returns:
        Confirmation message with the video URL opened, or an error if
        yt-dlp isn't installed or no results were found.
    """
    try:
        import yt_dlp
    except ImportError:
        return "Error: yt-dlp is not installed. Run: pip install yt-dlp"

    ydl_opts = {
        "quiet": True,
        "extract_flat": True,
        "skip_download": True,
        "noplaylist": True,
    }

    search_query = f"ytsearch1:{query}"

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(search_query, download=False)
    except Exception as e:
        return f"Error searching YouTube for '{query}': {str(e)}"

    entries = info.get("entries") if info else None
    if not entries:
        return f"No YouTube results found for '{query}'"

    video_id = entries[0].get("id")
    if not video_id:
        return f"Found a result for '{query}' but couldn't extract its video ID"

    url = f"https://www.youtube.com/watch?v={video_id}"
    title = entries[0].get("title", "")

    result = open_url_in_chrome(url)
    return f"{result} — Now playing: {title}" if title else result