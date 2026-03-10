import requests, re, urllib.parse
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml',
    'Accept-Language': 'es-AR,es;q=0.9,en-US;q=0.8',
})

queries = [
    'site:linkedin.com/posts hiring python developer',
    'site:linkedin.com/posts hiring react developer remoto',
    'site:linkedin.com/posts hiring flutter developer',
    'site:linkedin.com/posts contratando desarrollador remoto',
    'site:linkedin.com/posts hiring fullstack node typescript',
]

all_posts = []

for q in queries:
    for page_start in [1]:  # Test 1 page per query
        params = {'p': q, 'b': page_start}
        r = s.get('https://search.yahoo.com/search', params=params, timeout=10)
        print(f'\nQuery: {q[:60]}  Status: {r.status_code}')
        
        soup = BeautifulSoup(r.text, 'html.parser')
        
        for a in soup.find_all('a', href=True):
            href = a['href']
            if '/RU=' in href:
                ru_match = re.search(r'/RU=([^/]+)', href)
                if ru_match:
                    actual = urllib.parse.unquote(ru_match.group(1))
                    if 'linkedin.com/posts/' in actual:
                        # Get the title from the parent
                        title = a.get_text(strip=True)[:100]
                        if actual not in [p['url'] for p in all_posts]:
                            all_posts.append({'url': actual, 'title': title})
                            print(f'  [{len(all_posts)}] {title[:70]}')
                            print(f'      {actual[:120]}')

print(f'\n=== Total unique posts: {len(all_posts)} ===')

# Test: can we fetch a LinkedIn post page without auth?
if all_posts:
    test_url = all_posts[0]['url']
    print(f'\nTesting fetch of: {test_url[:100]}')
    r2 = s.get(test_url, timeout=10, allow_redirects=True)
    print(f'Status: {r2.status_code}, Length: {len(r2.text)}')
    soup2 = BeautifulSoup(r2.text, 'html.parser')
    # Check if we get the post content or auth wall
    title = soup2.title.string if soup2.title else 'none'
    print(f'Title: {title[:100]}')
    # Look for post text
    desc = soup2.find('meta', attrs={'name': 'description'})
    if desc:
        print(f'Description: {desc.get("content","")[:200]}')
    og_desc = soup2.find('meta', attrs={'property': 'og:description'})
    if og_desc:
        print(f'OG Desc: {og_desc.get("content","")[:200]}')
