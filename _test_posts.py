"""Test LinkedIn posts scraping via multiple search engines."""
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import time

print("=== Testing search engines for LinkedIn posts ===\n")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        locale="es-AR",
        viewport={"width": 1280, "height": 720},
    )
    page = ctx.new_page()

    all_posts = []

    # --- DuckDuckGo ---
    print("[DuckDuckGo]")
    for q in ["linkedin.com/posts hiring python developer", "linkedin.com/posts contratando desarrollador"]:
        url = f"https://duckduckgo.com/?q={q}&t=h_&df=m&ia=web"
        page.goto(url, timeout=15000)
        time.sleep(3)
        links = page.query_selector_all("a[href*='linkedin.com/posts/']")
        count = 0
        for a in links:
            href = a.get_attribute("href") or ""
            title = a.inner_text()[:100]
            if href and "duckduckgo" not in href:
                all_posts.append((href.split("?")[0], title))
                count += 1
        print(f"  {q[:50]}: {count} posts")

    # --- Google ---
    print("\n[Google]")
    for q in ["linkedin posts hiring python developer argentina", "linkedin posts contratando desarrollador remoto"]:
        url = f"https://www.google.com/search?q={q}&tbs=qdr:m&num=20"
        page.goto(url, timeout=15000)
        time.sleep(2)
        soup = BeautifulSoup(page.content(), "html.parser")
        count = 0
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if "linkedin.com/posts/" in href:
                import urllib.parse
                if href.startswith("/url"):
                    parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                    href = parsed.get("q", [""])[0]
                if href:
                    title = a_tag.get_text(strip=True)[:100]
                    all_posts.append((href.split("?")[0], title))
                    count += 1
        print(f"  {q[:50]}: {count} posts")

    # --- Bing ---
    print("\n[Bing]")
    for q in ["linkedin.com/posts hiring python developer", "linkedin.com/posts contratando desarrollador"]:
        url = f"https://www.bing.com/search?q={q}"
        page.goto(url, timeout=15000)
        time.sleep(2)
        links = page.query_selector_all("a[href*='linkedin.com/posts/']")
        count = 0
        for a in links:
            href = a.get_attribute("href") or ""
            title = a.inner_text()[:100]
            if href and "bing.com" not in href:
                all_posts.append((href.split("?")[0], title))
                count += 1
        print(f"  {q[:50]}: {count} posts")

    # Deduplicate
    seen = set()
    unique = []
    for href, title in all_posts:
        if href not in seen:
            seen.add(href)
            unique.append((href, title))

    print(f"\n=== TOTAL UNIQUE POSTS: {len(unique)} ===")
    for href, title in unique[:15]:
        print(f"  {title[:80]}")
        print(f"    {href[:150]}")

    browser.close()
