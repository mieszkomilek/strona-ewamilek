from pathlib import Path
import json,re,sys,hashlib
from collections import Counter
from urllib.parse import urlsplit

R=Path(__file__).resolve().parents[1]
c=json.loads((R/'site.config.json').read_text(encoding='utf-8'))
b=c['baseUrl']
E=[];W=[];titles={}

for n in c['indexablePages']:
    p=R/n
    if not p.exists():
        E.append(n+': brak pliku');continue
    s=p.read_text(encoding='utf-8');u=b if n=='index.html' else b+n
    if 'mieszkomilek.github.io/strona-ewamilek' in s:E.append(n+': stara domena')
    if f'href="{u}" rel="canonical"' not in s:E.append(n+': canonical')
    if len(re.findall(r'<h1\b',s,re.I))!=1:E.append(n+': H1')
    m=re.search(r'<title>(.*?)</title>',s,re.S)
    if not m:E.append(n+': title')
    else:
        t=re.sub(r'\s+',' ',m.group(1)).strip()
        if t in titles:W.append(n+': duplikat title z '+titles[t])
        titles[t]=n
    if 'name="description"' not in s:E.append(n+': description')
    if 'manifest.webmanifest' not in s:E.append(n+': manifest')
    if 'assets/js/site-shell.js' not in s:E.append(n+': brak wspólnego site-shell.js')
    if '<strong>Ewa Miłek</strong><small>Sztuka, która prowadzi do wnętrza</small>' not in s:
        W.append(n+': nagłówek brandingu nie został znormalizowany podczas builda')
    for img in re.findall(r'<img\b[^>]*>',s,re.I):
        if not re.search(r'\balt=',img,re.I):W.append(n+': obraz bez alt')

for n in c['privateOrPreviewPages']:
    p=R/n
    if p.exists() and 'noindex' not in p.read_text(encoding='utf-8').lower():W.append(n+': brak noindex')

# Access rules: all lightweight protected areas use YYYYMMDD.
offer=R/'oferta-2026.html'
if offer.exists():
    s=offer.read_text(encoding='utf-8')
    monthly="String(d.getFullYear())+String(d.getMonth()+1).padStart(2,'0')};"
    if monthly in s:E.append('oferta-2026.html: nadal używa YYYYMM zamiast YYYYMMDD')
    if 'maxlength="6"' in s:E.append('oferta-2026.html: pole hasła nadal ma 6 znaków')
    if 'assets/js/offer-admin-knowledge.js' not in s:E.append('oferta-2026.html: brak rozszerzenia oferty')

admin=R/'admin.html'
if admin.exists():
    s=admin.read_text(encoding='utf-8')
    if 'maxlength="8"' not in s:E.append('admin.html: pole hasła nie ma 8 znaków')
    if 'assets/js/offer-admin-knowledge.js' not in s:E.append('admin.html: brak rozszerzeń Admin')
    if 'assets/js/admin-offer-complete.js' not in s:E.append('admin.html: brak kontroli kompletności Admin')

# Both built pages must load the photo runtime and all original photos must exist.
for n in ('index.html', 'o-mnie.html'):
    s=(R/n).read_text(encoding='utf-8')
    if s.count(f'<script src="assets/js/photo-parallax.js?v={(R / "version.txt").read_text().strip()}"></script>') != 1:
        E.append(n+': wymagany dokładnie jeden skrypt photo-parallax.js')
photos=re.findall(r'src="(/?assets/photos/[^" ]+)"', (R/'assets/js/photo-parallax.js').read_text())
if len(set(photos)) != 7:
    E.append('photo-parallax.js: wymagane 7 zdjęć opublikowanych w galerii')
for photo in photos:
    p=R/photo.lstrip("/")
    if p.suffix != '.jpg' or not p.is_file() or not p.read_bytes().startswith(b'\xff\xd8\xff'):
        E.append(photo+': brak oryginalnego JPG')
if (R/'assets/photos/test-placeholder.txt').exists():
    E.append('pozostał przypadkowy plik testowy')

for p in R.glob('*.html'):
    s=p.read_text(encoding='utf-8')
    if s.count('class="skip-link"') != 1 or 'id="main-content"' not in s:
        E.append(f'{p.name}: brak dostępnego przejścia do głównej treści')
    for ref in re.findall(r'\b(?:src|href)="([^"]+)"', s):
        u=urlsplit(ref)
        if not u.path or u.scheme or u.path.startswith(('/', '#')):
            continue
        if not (R/u.path).exists() and not ref.startswith(('mailto:', 'javascript:')):
            E.append(f'{p.name}: brak lokalnego zasobu {ref}')

gallery=R/'tworczosc.html'
if gallery.exists():
    gallery_html=gallery.read_text(encoding='utf-8')
    count=len(re.findall(r'class="art-gallery-item"', gallery_html))
    library=json.loads((R/'data/photo-library.json').read_text(encoding='utf-8'))
    for excluded in library['excluded_ids']:
        if list((R/'assets/photos/ewa-milek').glob(f'{excluded:03}-*')):
            E.append(f'W repo znajduje się pominięte zdjęcie {excluded}')
    shop=json.loads((R/'data/sklep-akwarele.json').read_text(encoding='utf-8'))
    shop_gallery_count=sum(item.get('in_artwork_gallery', False) for item in shop['items'])
    if count != len(list((R/'facebook-zdjecia-galeria-sztuki-ewa-milek').glob('*.jpg'))) + len(library['photos']) + shop_gallery_count:
        E.append(f'tworczosc.html: niepełna galeria ({count} zdjęć)')
    for photo in library['photos']:
        original=R/photo['proposed_path']
        if not original.exists() or hashlib.sha256(original.read_bytes()).hexdigest() != photo['sha256']:
            E.append(f'Brak oryginału lub zmienione bajty zdjęcia {photo["id"]}')
        if photo['id'] in library['excluded_ids']:
            E.append(f'Galeria zawiera pominięte zdjęcie {photo["id"]}')
        for label, filename in [('Twórczość','tworczosc.html'), ('O mnie','o-mnie.html'), ('Mandala','mandala.html')]:
            if label in photo['pages'] and f'href="{photo["proposed_path"]}"' not in (R/filename).read_text(encoding='utf-8'):
                E.append(f'{filename}: brak zatwierdzonego zdjęcia {photo["id"]}')
    if gallery_html.count('data-gallery-schema') != 1 or '"@type":"ImageGallery"' not in gallery_html:
        E.append('tworczosc.html: brak pojedynczych danych SEO galerii')

# Stable identifiers must never point to different image bytes.
registry_text=(R/'assets/js/photo-ids.js').read_text(encoding='utf-8')
registry=json.loads(registry_text.split('window.EWA_PHOTO_IDS = ',1)[1].strip().removesuffix(';'))
id_hashes={}
for path, photo_id in registry.items():
    if not re.fullmatch(r'image_id_\d{3,}', photo_id) or not (R/path).is_file():
        E.append(f'Nieprawidłowy identyfikator zdjęcia: {photo_id}, {path}')
        continue
    digest=hashlib.sha256((R/path).read_bytes()).hexdigest()
    if photo_id in id_hashes and id_hashes[photo_id] != digest:
        E.append(f'Identyfikator {photo_id} wskazuje różne zdjęcia')
    id_hashes[photo_id]=digest
for photo in library['photos']:
    if registry.get(photo['proposed_path']) != photo.get('photo_id'):
        E.append(f'Niezgodność rejestru ID zdjęcia {photo["id"]}')

# Shop collection: immutable bytes, permanent IDs, source order and price privacy.
shop=json.loads((R/'data/sklep-akwarele.json').read_text(encoding='utf-8'))
shop_html=(R/'sklep.html').read_text(encoding='utf-8')
gallery_html=(R/'tworczosc.html').read_text(encoding='utf-8')
if Counter(item['category'] for item in shop['items']) != {'Portrety': 13, 'Natura': 29} or shop.get('representative_photo_id') != 'image_id_240':
    E.append('Sklep: wymagane 13 portretów, 29 prac Natura i reprezentant image_id_240')
shop_titles={item['photo_id']:item['title'] for item in shop['items']}
if shop_titles.get('image_id_251') != 'Dzieciątko' or shop_titles.get('image_id_252') != 'Panienka':
    E.append('Sklep: nieprawidłowe tytuły prac image_id_251 lub image_id_252')
if gallery_html.find(shop['items'][0]['path']) < 0 or shop_html.find(shop['items'][0]['path']) < 0:
    E.append('Sklep: brak reprezentanta Mapa przeżyć')
for item in shop['items']:
    asset=R/item['path']
    if not asset.is_file() or hashlib.sha256(asset.read_bytes()).hexdigest() != item['sha256']:
        E.append('Sklep: brak oryginału lub zmienione bajty '+item['photo_id'])
    if registry.get(item['path']) != item['photo_id']:
        E.append('Sklep: niezgodne stałe ID '+item['photo_id'])
    if item.get('in_artwork_gallery', False) and f'href="{item["path"]}"' not in gallery_html:
        E.append('Sklep: brak pracy na jednej z wymaganych stron '+item['photo_id'])
    if f'data-category="{item["category"]}" href="{item["path"]}"' not in shop_html:
        E.append('Sklep: brak karty lub niezgodna grupa '+item['photo_id'])
    if item['price_pln'] is not None and re.search(rf'\b{item["price_pln"]}\s*zł\b', gallery_html):
        E.append('Twórczość nie może pokazywać ceny pracy '+item['photo_id'])
if shop_html.count('class="shop-card"') != len(shop['items']):
    E.append('sklep.html: liczba kart nie odpowiada katalogowi')
if shop_html.count('Niedostępny') != 2:
    E.append('sklep.html: wymagane dwa statusy Niedostępny')
if shop_html.count('data-shop-schema') != 1:
    E.append('sklep.html: brak pojedynczych danych produktowych SEO')
home_html=(R/'index.html').read_text(encoding='utf-8')
home_showcase=re.search(r'<section[^>]*class="home-shop-showcase".*?</section>',home_html,re.S)
if not home_showcase:
    E.append('index.html: brak wyeksponowanej sekcji Sklepu')
else:
    showcase=home_showcase.group(0)
    for photo_id in ('image_id_240','image_id_241','image_id_247','image_id_248'):
        item=next((entry for entry in shop['items'] if entry['photo_id']==photo_id),None)
        if not item or showcase.count(item['path']) != 1 or showcase.count(f'data-photo-id="{photo_id}"') != 1:
            E.append('index.html: brak wyróżnionej pracy '+photo_id)
    if re.search(r'\b(?:1200|1250|1300|1400|1450)\s*zł\b',showcase):
        E.append('index.html: sekcja Sklepu nie może pokazywać cen')
client_mandalas=json.loads((R/'data/mandale-klientow.json').read_text(encoding='utf-8'))
mandala_html=(R/'mandala.html').read_text(encoding='utf-8')
coloring=(R/'kolorowanki.html').read_text(encoding='utf-8')
for photo in client_mandalas['photos']:
    path=photo['path']
    if not (R/path).is_file() or hashlib.sha256((R/path).read_bytes()).hexdigest() != photo['sha256']:
        E.append(f'Mandale klientów: brak oryginału lub zmienione bajty {path}')
    if registry.get(path) != photo['photo_id'] or f'href="{path}"' not in mandala_html:
        E.append(f'Mandale klientów: brak zdjęcia lub niezgodne ID {path}')
    if photo.get('allow_coloring_derivatives') is not False or path in coloring:
        E.append(f'Mandale klientów nie mogą być kolorowankami: {path}')
for path in (R/'assets/kolorowanki').glob('mandala-*.png'):
    if f'href="{path.relative_to(R).as_posix()}"' not in coloring:
        E.append(f'Brak pobierania kolorowanki {path.name}')

# Retired IDs and identical copies must never return to public assets.
retired=json.loads((R/'data/retired-photo-ids.json').read_text())['photos']
retired_hashes={p['sha256'] for p in retired}
for photo in retired:
    if photo['photo_id'] in registry.values() or (R/photo['path']).exists():
        E.append('Wycofane zdjęcie nadal aktywne: '+photo['photo_id'])
    for page in R.glob('*.html'):
        if photo['path'] in page.read_text():
            E.append(page.name+': odwołanie do wycofanego zdjęcia '+photo['photo_id'])
for folder in ('assets/photos','facebook-zdjecia-galeria-sztuki-ewa-milek'):
    for image in (R/folder).rglob('*.jpg'):
        if hashlib.sha256(image.read_bytes()).hexdigest() in retired_hashes:
            E.append('Kopia wycofanego zdjęcia: '+str(image.relative_to(R)))
for name in ('admin.html','PROJECT_BRAIN.md','scripts/site_qa.py','tracking/deployments.json','assets/js/admin-photo-browser.js'):
    if len((R/name).read_text(encoding='utf-8')) < 100:
        E.append('Uszkodzony lub pusty plik: '+name)
if 'id="admin-change-history"' not in (R/'admin.html').read_text() or 'assets/js/admin-change-history.js' not in (R/'admin.html').read_text():
    E.append('Admin: brak opisowej historii zmian')
history=json.loads((R/'data/admin-change-history.json').read_text())
if not history.get('versions') or history['versions'][0].get('version') != (R/'version.txt').read_text().strip():
    E.append('Admin: historia zmian nie jest zgodna z numerem wdrożenia')
for item in json.loads((R/'assets/kolorowanki/obrazy-ewy-manifest.json').read_text())['images']:
    asset=R/item['path']
    if not asset.is_file() or hashlib.sha256(asset.read_bytes()).hexdigest() != item['sha256']:
        E.append('Kolorowanki z obrazów Ewy: brak lub zmieniony plik '+item['path'])
    if f'href="{item["path"]}"' not in coloring:
        E.append('Brak pobierania: '+item['path'])

print('\n'.join('WARN '+x for x in W))
print('\n'.join('ERROR '+x for x in E))
print('errors',len(E),'warnings',len(W))
sys.exit(1 if E else 0)
