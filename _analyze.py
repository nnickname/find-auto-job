"""Quick script to analyze Bumeran and Trabajando rendered HTML."""
from src.playwright_helper import fetch_rendered_html
from bs4 import BeautifulSoup

print("=" * 60)
print("BUMERAN - Analyzing rendered HTML structure")
print("=" * 60)

html = fetch_rendered_html(
    'https://www.bumeran.com.ar/empleos-busqueda-python.html',
    wait_selector='a[href*="/empleos/"]',
    timeout=10000,
)

if html:
    soup = BeautifulSoup(html, 'html.parser')
    import re
    links = soup.select('a[href*="/empleos/"]')
    job_links = [l for l in links if re.search(r'-\d+\.html$', l.get('href', '')) and 'busqueda' not in l.get('href', '')]

    for link in job_links[:3]:
        print("\n--- JOB LINK ---")
        href = link.get('href', '')
        print(f"href: {href}")
        print(f"link text: {repr(link.get_text(strip=True)[:100])}")
        print(f"link classes: {link.get('class', [])}")

        # Walk up to find the card container
        parent = link.parent
        for _ in range(5):
            if parent is None:
                break
            tag = parent.name
            classes = parent.get('class', [])
            text = parent.get_text(separator=' /// ', strip=True)[:300]
            print(f"  parent: <{tag} class='{' '.join(classes)}'>")
            print(f"    text: {repr(text)}")
            if len(classes) > 0 and any(c for c in classes if 'card' in c.lower() or 'aviso' in c.lower() or 'item' in c.lower()):
                print("    ^^^ CARD CONTAINER FOUND")
                # Print children
                for child in parent.children:
                    if hasattr(child, 'name') and child.name:
                        child_cls = child.get('class', [])
                        child_text = child.get_text(strip=True)[:100]
                        print(f"    child: <{child.name} class='{' '.join(child_cls)}'> → {repr(child_text)}")
                break
            parent = parent.parent

    print(f"\n\nTotal job links found: {len(job_links)}")
else:
    print("Failed to fetch HTML")

print("\n\n")
print("=" * 60)
print("TRABAJANDO - Analyzing rendered HTML structure")
print("=" * 60)

html2 = fetch_rendered_html(
    'https://www.trabajando.cl/trabajo-empleo/python',
    wait_selector='a[href*="/trabajo/"]',
    timeout=10000,
)

if html2:
    soup2 = BeautifulSoup(html2, 'html.parser')
    links2 = soup2.select('a[href*="/trabajo/"]')
    job_links2 = [l for l in links2 if re.search(r'/trabajo/\d+-', l.get('href', ''))]

    for link in job_links2[:3]:
        print("\n--- JOB LINK ---")
        href = link.get('href', '')
        print(f"href: {href}")
        print(f"link text: {repr(link.get_text(strip=True)[:100])}")
        print(f"link classes: {link.get('class', [])}")

        parent = link.parent
        for _ in range(5):
            if parent is None:
                break
            tag = parent.name
            classes = parent.get('class', [])
            text = parent.get_text(separator=' /// ', strip=True)[:300]
            print(f"  parent: <{tag} class='{' '.join(classes)}'>")
            print(f"    text: {repr(text)}")
            if len(classes) > 0:
                for child in parent.children:
                    if hasattr(child, 'name') and child.name:
                        child_cls = child.get('class', [])
                        child_text = child.get_text(strip=True)[:100]
                        if child_text:
                            print(f"    child: <{child.name} class='{' '.join(child_cls)}'> → {repr(child_text)}")
                break
            parent = parent.parent

    print(f"\n\nTotal job links found: {len(job_links2)}")
else:
    print("Failed to fetch HTML")
