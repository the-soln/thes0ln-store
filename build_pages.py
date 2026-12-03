#!/usr/bin/env python3
"""Build the search-engine pages for thes0ln.com.

The store itself is one page (index.html) that loads catalog.json in the browser, which search
engines read poorly. This script runs on every deploy and writes real pages next to it:

  /item/<slug>/        one page per item in the catalog
  /<category>/         one page per category (e.g. /flooring/)
  /sitemap.xml         every page above, for Google
  /robots.txt          points crawlers at the sitemap
  /404.html            shown when an old item link is followed after it sold

Everything is derived from catalog.json, so publishing from the app is all it takes to refresh them.
Output goes to _site/, which is what gets deployed.
"""
import datetime
import html
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, '_site')
SITE = 'https://thes0ln.com'
BRAND = 'The Soln'
CITY = 'Philadelphia, PA'
CAT_PHOTO = {'Windows': 'img/cat-windows.jpg', 'Doors': 'img/cat-doors.jpg', 'Flooring': 'img/cat-flooring.jpg',
             'Kitchen & bath': 'img/cat-kitchen-bath.jpg', 'Plumbing': 'img/cat-plumbing.jpg', 'Tools': 'img/cat-tools.jpg',
             'Outdoor power': 'img/cat-outdoor.jpg'}


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=True)


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', str(s).lower()).strip('-')


def short_hash(s):
    h = 2166136261
    for ch in str(s):
        h ^= ord(ch)
        h = (h * 16777619) & 0xffffffff
    digs, out = '0123456789abcdefghijklmnopqrstuvwxyz', ''
    while h:
        out = digs[h % 36] + out
        h //= 36
    return out.rjust(5, '0')[-5:]


def item_slug(it):
    # readable words from the name, plus a short code from the item's id so two similar names never collide
    return f"{slugify(it.get('name', 'item'))[:64].rstrip('-')}-{short_hash(it.get('id', ''))}"


def money(v):
    v = float(v or 0)
    return '${:,.0f}'.format(v) if v == int(v) else '${:,.2f}'.format(v)


def num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def clip(text, n):
    text = re.sub(r'\s+', ' ', str(text or '')).strip()
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(' ', 1)[0].rstrip(',.;:·-')
    return cut + '…'


def unit_of(it):
    return ' a case' if it.get('category') == 'Flooring' else ''


def title_name(it):
    """The item's name, shortened for a search result: brand first, plank dimensions and case size dropped (they are in the specs)."""
    n = it.get('name', '')
    if it.get('category') == 'Flooring':
        n = re.sub(r'\s+x\s+[\d.\-/]+\s*in\.?(?:\s*W)?\s+x\s+[\d.\-/]+\s*in\.?(?:\s*L)?', '', n)
        n = re.sub(r'\s*\([^)]*(?:sq\.?\s*ft|carton|case)[^)]*\)\s*$', '', n, flags=re.I)
    brand = it.get('brand') or ''
    if brand and brand.lower() not in n.lower():
        n = f'{brand} {n}'
    return clip(n, 90)


def photo_of(it):
    ph = it.get('photos') or []
    if ph:
        return ph[0], False
    return CAT_PHOTO.get(it.get('category'), ''), True   # second value: it is a stock photo


def join_words(words):
    words = [w for w in words if w]
    if len(words) <= 1:
        return ''.join(words)
    return ', '.join(words[:-1]) + ' and ' + words[-1]


def page(title, desc, path, body, og_image='', jsonld=(), icon=''):
    url = SITE + path
    ld = ''.join('<script type="application/ld+json">' + json.dumps(j, ensure_ascii=False).replace('</', '<\\/') + '</script>\n' for j in jsonld)
    og = f'<meta property="og:image" content="{esc(SITE + "/" + og_image)}">\n<meta name="twitter:card" content="summary_large_image">\n' if og_image else ''
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(url)}">
{og}<meta name="theme-color" content="#ffffff">
<meta name="referrer" content="strict-origin-when-cross-origin">
{icon}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@600;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/seo.css">
{ld}</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="/"><span class="name">The <b>Soln</b></span></a>
  <nav class="nav"><a href="/#shop">Shop</a><a href="/#about">About</a><a class="btn primary sm" href="/#book">Book pickup</a></nav>
</div></header>
<main class="wrap">
{body}
</main>
<footer><div class="wrap">
  <div class="brand"><span class="name">The <b>Soln</b></span></div>
  <div>Pickup in {CITY} by appointment · Cash only</div>
  <div class="links">{{FOOTLINKS}}</div>
</div></footer>
</body>
</html>
'''


def card(it):
    ph, stock = photo_of(it)
    img = f'<img src="/{esc(ph)}" alt="{esc(it["name"])}" loading="lazy">' if ph else ''
    qty = int(num(it.get('qty')) or 1)
    return f'''<a class="card" href="/item/{item_slug(it)}/">
  <div class="ph">{img}{'<span class="stock">Stock photo</span>' if stock and ph else ''}</div>
  <div class="body"><div class="cat-l">{esc(it.get('category', ''))}{' · ' + esc(it['brand']) if it.get('brand') else ''}</div>
  <div class="name">{esc(it['name'])}</div>
  <div class="meta">{esc(' · '.join(x for x in [('Model ' + it['model']) if it.get('model') else '', ('Size ' + it['size']) if it.get('size') else '', f'{qty} available'] if x))}</div>
  <div class="price">{money(it['price'])}<small>{unit_of(it)}</small></div></div>
</a>'''


HOW = '''<section class="how"><h2>How buying works</h2>
<div class="steps"><div class="step"><b>1. Request</b>Pick an item and request a pickup date and time.</div><div class="step"><b>2. Confirm</b>We email you a confirmation with the details.</div><div class="step"><b>3. We call</b>We call you before the pickup to answer questions.</div></div>
<p class="fine">Pickup in ''' + CITY + ''' by appointment only. Cash only. Buyer loads and transports.</p></section>'''


def item_page(it, items, icon, tname):
    slug = item_slug(it)
    path = f'/item/{slug}/'
    cat = it.get('category') or 'Inventory'
    cslug = slugify(cat)
    price = num(it.get('price'))
    retail = num(it.get('retail'))
    qty = int(num(it.get('qty')) or 1)
    unit = unit_of(it)
    photos = it.get('photos') or []
    main, stock = photo_of(it)
    name = it.get('name', '')
    title = f"{tname}, {money(price)}{unit} | {BRAND}, Philadelphia"
    first = clip((it.get('desc') or '').split('\n')[0], 110)
    desc = clip(f"{first} {money(price)}{unit}, {qty} available. Cash pickup in {CITY} by appointment.".strip(), 300)
    gallery = ''.join(f'<img src="/{esc(p)}" alt="{esc(name)} photo {k + 1}" loading="{"eager" if k == 0 else "lazy"}">' for k, p in enumerate(photos))
    if not photos and main:
        gallery = f'<div class="stockwrap"><img src="/{esc(main)}" alt="{esc(cat)}"><span class="stock">Stock photo</span></div>'
    specs = [('Brand', it.get('brand')), ('Model', it.get('model')), ('Size', it.get('size')), ('Condition', it.get('condition')), ('Available', f'{qty} unit{"" if qty == 1 else "s"}')]
    was = f'<div class="was">Retail {money(retail)} · <b>you save {money(retail - price)} ({round((1 - price / retail) * 100)}%)</b></div>' if retail > price > 0 else ''
    more = [x for x in items if x.get('category') == cat and x is not it][:8]
    body = f'''<nav class="crumb"><a href="/">Home</a> › <a href="/{cslug}/">{esc(cat)}</a> › {esc(name)}</nav>
<div class="dwrap">
  <div class="photos">{gallery}</div>
  <div class="buybox">
    <div class="cat-l">{esc(cat)}{' · ' + esc(it['brand']) if it.get('brand') else ''}</div>
    <h1>{esc(name)}</h1>
    {f'<span class="cond">{esc(it["condition"])}</span>' if it.get('condition') else ''}
    <div class="price">{money(price)}<small>{unit}</small></div>
    {was}
    <dl class="specs">{''.join(f'<dt>{k}</dt><dd>{esc(v)}</dd>' for k, v in specs if v)}</dl>
    {f'<div class="desc">{esc(it["desc"])}</div>' if it.get('desc') else ''}
    <a class="btn primary lg" href="/#book={esc(it.get('id', ''))}">Request a pickup appointment</a>
    <p class="fine">Pickup in {CITY} by appointment only. Cash only. You'll get a confirmation email, then a call from us.</p>
  </div>
</div>
{f'<section><h2>More {esc(cat.lower())}</h2><div class="grid">{"".join(card(x) for x in more)}</div></section>' if more else ''}
{HOW}'''
    product = {'@context': 'https://schema.org', '@type': 'Product', 'name': name, 'description': clip(it.get('desc') or name, 500),
               'category': cat, 'sku': it.get('id', ''), 'url': SITE + path,
               'offers': {'@type': 'Offer', 'url': SITE + path, 'priceCurrency': 'USD', 'price': f'{price:.2f}',
                          'availability': 'https://schema.org/InStock',
                          'itemCondition': 'https://schema.org/NewCondition' if (it.get('condition') or 'New') == 'New' else 'https://schema.org/UsedCondition',
                          'seller': {'@type': 'Organization', 'name': BRAND, 'url': SITE + '/'},
                          'availableAtOrFrom': {'@type': 'Place', 'address': {'@type': 'PostalAddress', 'addressLocality': 'Philadelphia', 'addressRegion': 'PA', 'addressCountry': 'US'}}}}
    imgs = [SITE + '/' + p for p in photos]
    if imgs:
        product['image'] = imgs
    if it.get('brand'):
        product['brand'] = {'@type': 'Brand', 'name': it['brand']}
    if it.get('model'):
        product['mpn'] = str(it['model']).split('·')[0].strip()
    crumbs = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': SITE + '/'},
        {'@type': 'ListItem', 'position': 2, 'name': cat, 'item': f'{SITE}/{cslug}/'},
        {'@type': 'ListItem', 'position': 3, 'name': name, 'item': SITE + path}]}
    return path, page(title, desc, path, body, og_image=main if not stock else '', jsonld=(product, crumbs), icon=icon)


def category_page(cat, group, icon):
    cslug = slugify(cat)
    path = f'/{cslug}/'
    brands = sorted({x['brand'] for x in group if x.get('brand')})
    low = min(num(x.get('price')) for x in group)
    n = len(group)
    if cat == 'Flooring':
        mils = sorted({int(m) for x in group for m in re.findall(r'(\d+)\s*mil\b', x.get('name', ''), re.I)})
        mil_txt = join_words([str(m) for m in mils]) + ' mil' if mils else ''
        h1 = 'Luxury vinyl plank flooring in Philadelphia, by the case'
        title = f"Luxury Vinyl Plank Flooring in Philadelphia, from {money(low)} a Case | {BRAND}"
        desc = clip(f"Brand-new waterproof click-lock luxury vinyl plank (LVP) flooring from {join_words(brands) or 'top brands'}, sold by the case and discounted well below retail. Cash pickup in {CITY} by appointment.", 300)
        intro = (f"<p>Brand-new, waterproof, click-lock luxury vinyl plank (LVP) flooring, sold by the case and discounted well below big-box retail. "
                 f"In stock now: {esc(join_words(brands)) or 'several brands'}{' with ' + mil_txt + ' wear layers' if mil_txt else ''}, from {money(low)} a case.</p>"
                 f"<p>Every listing shows the plank size and the square feet in each case, so you can work out how many cases your room needs before you come. "
                 f"Buying enough for a whole house or a rental? Ask about pricing on larger quantities when you request your pickup.</p>")
    else:
        h1 = f'{cat} in Philadelphia, brand new and discounted'
        title = f"{cat} in Philadelphia, Brand New, from {money(low)} | {BRAND}"
        desc = clip(f"Brand-new {cat.lower()}{' from ' + join_words(brands) if brands else ''}, discounted well below retail. {n} listing{'' if n == 1 else 's'} in stock. Cash pickup in {CITY} by appointment.", 300)
        intro = (f"<p>Brand-new {esc(cat.lower())}{' from ' + esc(join_words(brands)) if brands else ''}, discounted well below big-box retail. "
                 f"Model numbers and sizes are on every listing so you can confirm the fit before you come.</p>")
    body = f'''<nav class="crumb"><a href="/">Home</a> › {esc(cat)}</nav>
<h1 class="pagehead">{esc(h1)}</h1>
<div class="intro">{intro}<p>Pickup is in {CITY}, by appointment, cash only.</p></div>
<div class="grid">{''.join(card(x) for x in group)}</div>
{HOW}'''
    items_ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': h1, 'itemListElement': [
        {'@type': 'ListItem', 'position': k + 1, 'url': f'{SITE}/item/{item_slug(x)}/', 'name': x.get('name', '')} for k, x in enumerate(group)]}
    crumbs = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': SITE + '/'},
        {'@type': 'ListItem', 'position': 2, 'name': cat, 'item': SITE + path}]}
    og = CAT_PHOTO.get(cat, '')
    return path, page(title, desc, path, body, og_image=og, jsonld=(items_ld, crumbs), icon=icon)


CSS = '''/* styles for the generated item and category pages; matches the look of the main store page */
:root{--bg:#fff;--bg-2:#f6f4ef;--line:#e4dfd5;--line-2:#cbc2b4;--text:#1c1915;--text-2:#4a443b;--text-3:#7b7366;--accent:#f3c653;--accent-2:#ffd66a;--accent-ink:#1a1306;--accent-text:#9c6f08;--ok:#2e7d32;--radius:8px;--head:"Chakra Petch",Inter,sans-serif;--body:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 var(--body)}
a{color:inherit}
img{max-width:100%}
.wrap{max-width:1180px;margin:0 auto;padding:0 20px}
h1,h2{font-family:var(--head);line-height:1.15;margin:0;letter-spacing:.02em}
.top{position:sticky;top:0;z-index:5;background:#fff;border-top:4px solid var(--accent);border-bottom:1px solid var(--line);box-shadow:0 2px 10px rgba(28,25,21,.06)}
.top .wrap{display:flex;align-items:center;justify-content:space-between;gap:14px;height:62px}
.brand{text-decoration:none}.brand .name{font-family:var(--head);font-weight:700;font-size:26px;letter-spacing:.08em;text-transform:uppercase}.brand .name b{color:var(--accent-text)}
.nav{display:flex;gap:4px;align-items:center}.nav a{text-decoration:none;font-weight:600;font-size:15px;padding:10px 12px;border-radius:6px;color:var(--text-2)}
.btn{display:inline-flex;align-items:center;justify-content:center;border:2px solid var(--line-2);background:#fff;color:var(--text);border-radius:var(--radius);padding:10px 16px;text-decoration:none;font-weight:600;font-size:14px}
.btn.primary,.nav a.btn.primary{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}.btn.sm{padding:6px 11px;font-size:13px}.btn.lg{padding:14px 22px;font-size:16px;width:100%}
main{padding-top:20px;padding-bottom:30px}
.crumb{font-weight:500;color:var(--text-2);margin-bottom:18px}.crumb a{color:var(--accent-text);text-underline-offset:3px}
.pagehead{font-size:clamp(28px,4.5vw,44px);text-transform:uppercase;margin-bottom:14px}
.intro{max-width:780px;color:var(--text-2);margin-bottom:26px}.intro p{margin:0 0 10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
.card{display:flex;flex-direction:column;border:2px solid var(--line);border-radius:var(--radius);overflow:hidden;text-decoration:none;background:#fff}
.card:hover{border-color:var(--line-2);box-shadow:0 10px 24px rgba(28,25,21,.12)}
.card .ph{aspect-ratio:1;background:var(--bg-2);position:relative;overflow:hidden}.card .ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.stock{position:absolute;left:8px;bottom:8px;background:rgba(255,255,255,.92);color:var(--text-2);font-size:11px;font-weight:500;padding:3px 6px;border-radius:3px;border:1px solid var(--line-2)}
.card .body{padding:14px;display:flex;flex-direction:column;gap:6px;flex:1}
.cat-l{font-weight:700;font-size:12px;color:var(--text-3);letter-spacing:.06em;text-transform:uppercase}
.card .name{font-weight:600;font-size:15px;line-height:1.3}.card .meta{font-size:13px;color:var(--text-2)}
.card .price{font-family:var(--head);font-weight:700;font-size:20px;margin-top:auto;padding-top:6px}
.price small{font:500 14px var(--body);color:var(--text-2)}
.dwrap{display:grid;grid-template-columns:1fr;gap:20px}
@media(min-width:820px){.dwrap{grid-template-columns:1.15fr .85fr;align-items:start}.buybox{position:sticky;top:82px}}
.photos{display:grid;grid-template-columns:1fr 1fr;gap:8px}.photos img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:var(--radius);border:1px solid var(--line);display:block}
.photos img:first-child,.photos .stockwrap{grid-column:1/-1}.stockwrap{position:relative}
.buybox{background:var(--bg-2);border:2px solid var(--line);border-radius:var(--radius);padding:20px}
.buybox h1{font:600 24px/1.3 var(--body);letter-spacing:0;margin:8px 0 10px}
.cond{display:inline-block;font-weight:600;font-size:13px;padding:4px 7px;border-radius:3px;background:rgba(46,125,50,.1);color:var(--ok);border:1px solid rgba(46,125,50,.35)}
.buybox .price{font-family:var(--head);font-weight:700;font-size:36px;line-height:1;margin:10px 0 6px}
.was{font-size:15px;color:var(--text-2)}.was b{color:var(--ok)}
.specs{display:grid;grid-template-columns:auto 1fr;gap:10px 16px;margin:14px 0;padding:14px 0;border-top:1px dashed var(--line-2);border-bottom:1px dashed var(--line-2)}
.specs dt{color:var(--text-2);font-weight:600;font-size:14px}.specs dd{margin:0;font-weight:500}
.desc{white-space:pre-line;margin-bottom:16px}
.fine{font-size:15px;color:var(--text-2);margin:12px 0 0}
section{margin-top:44px}section h2{font-size:24px;text-transform:uppercase;margin-bottom:16px}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.step{background:var(--bg-2);border:1px solid var(--line);border-radius:var(--radius);padding:14px;font-size:15px}.step b{display:block;font-family:var(--head);color:var(--accent-text);margin-bottom:4px}
footer{border-top:1px solid var(--line-2);margin-top:40px;padding:28px 0 36px;background:var(--bg-2);color:var(--text-2);font-size:15px}
footer .wrap{display:flex;flex-wrap:wrap;gap:14px 24px;align-items:center;justify-content:space-between}footer .links a{color:var(--accent-text);text-underline-offset:3px}
.gone{text-align:center;padding:60px 0}.gone p{color:var(--text-2);max-width:520px;margin:12px auto 22px}.gone .btn{width:auto}
@media(max-width:720px){.wrap{padding:0 14px}.nav a:not(.btn){display:none}.grid{grid-template-columns:repeat(2,1fr);gap:10px}.steps{grid-template-columns:1fr}.buybox{padding:16px}.buybox .price{font-size:30px}}
'''


def main():
    cat = json.load(open(os.path.join(ROOT, 'catalog.json'), encoding='utf-8'))
    items = [i for i in cat.get('items', []) if i.get('name') and num(i.get('price')) > 0]
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    for name in ('catalog.json',):
        shutil.copy2(os.path.join(ROOT, name), os.path.join(OUT, name))
    if os.path.isdir(os.path.join(ROOT, 'img')):
        shutil.copytree(os.path.join(ROOT, 'img'), os.path.join(OUT, 'img'))
    index = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    m = re.search(r'<link rel="icon"[^>]*>', index)
    icon = m.group(0) if m else ''

    cats = {}
    for it in items:
        cats.setdefault(it.get('category') or 'Inventory', []).append(it)
    cat_links = ' · '.join(f'<a href="/{slugify(c)}/">{esc(c)}</a>' for c in sorted(cats))
    foot = 'Browse: ' + cat_links if cat_links else ''

    def write(path, text):
        dest = os.path.join(OUT, path.strip('/'), 'index.html') if path.endswith('/') else os.path.join(OUT, path.strip('/'))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text.replace('{FOOTLINKS}', foot))

    urls = [('/', 1.0)]
    for c in sorted(cats):
        path, text = category_page(c, cats[c], icon)
        write(path, text)
        urls.append((path, 0.8))
    seen = set()
    # two items whose short names match (same window in two sizes, say) get their size or model added so every title is unique
    names = [title_name(it) for it in items]
    for k, it in enumerate(items):
        if names.count(names[k]) > 1 and (it.get('size') or it.get('model')):
            names[k] = f"{names[k]} ({it.get('size') or it.get('model')})"
    for it, tname in zip(items, names):
        try:
            path, text = item_page(it, items, icon, tname)
        except Exception as e:   # one odd item must never stop the whole site from deploying
            print('skipped item', it.get('id'), repr(e))
            continue
        if path in seen:
            continue
        seen.add(path)
        write(path, text)
        urls.append((path, 0.6))

    gone = ('<div class="gone"><h1 class="pagehead">That one may have sold</h1><p>Inventory changes every week, so the item you were looking for is likely gone. '
            'Here is what is in stock right now.</p><a class="btn primary lg" href="/">See current inventory</a></div>')
    write('/404.html', page(f'Not found | {BRAND}', 'This item is no longer listed.', '/404.html', gone, icon=icon).replace('<link rel="canonical" href="https://thes0ln.com/404.html">\n', '<meta name="robots" content="noindex">\n'))

    # the main store page, with links to the category pages so crawlers (and people) can reach them
    write('/index.html', index.replace('<!--seo:catlinks-->', foot))
    write('/seo.css', CSS)
    day = (cat.get('updated') or datetime.datetime.utcnow().isoformat())[:10]
    write('/sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + ''.join(f'  <url><loc>{esc(SITE + p)}</loc><lastmod>{day}</lastmod><priority>{pr}</priority></url>\n' for p, pr in urls) + '</urlset>\n')
    write('/robots.txt', f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
    print(f'built {len(seen)} item pages, {len(cats)} category pages, {len(urls)} urls in the sitemap')


if __name__ == '__main__':
    main()
