"""Builds the device versions of the practice apps from the shared source folders.

    thai-practice/      ->  android/thai-practice/   windows/thai-practice/   ipad/thai-practice/
    spanish-practice/   ->  android/spanish-practice/ ...

Each version gets its own name, install id, offline cache and LP_DEVICE setting. The original
folders stay as the auto-detecting version, so links and installs made before still work.
Run from the repo root after changing a source app:  python3 tools/build_devices.py
"""
import json, os, re, shutil

DEVICES = {
    'android': ('Fold', 'Fold'),
    'windows': ('PC', 'PC'),
    'ipad': ('iPad', 'iPad'),
}
APPS = {
    'thai-practice': ('Thai Practice', 'Thai'),
    'spanish-practice': ('Spanish Practice', 'Spanish'),
}

def one(s, a, b):
    assert s.count(a) == 1, (a, s.count(a))
    return s.replace(a, b)

for app, (title, short) in APPS.items():
    src = open(f'{app}/index.html', encoding='utf8').read()
    sw = open(f'{app}/sw.js', encoding='utf8').read()
    man = json.load(open(f'{app}/manifest.webmanifest', encoding='utf8'))
    for dev, (label, short_label) in DEVICES.items():
        out = f'{dev}/{app}'
        os.makedirs(out, exist_ok=True)
        page = re.sub(r'(<meta charset="[^"]+"\s*/?>)', r'\1\n    <script>window.LP_DEVICE="%s";</script>' % dev, src, count=1)
        assert 'window.LP_DEVICE="%s"' % dev in page, 'charset meta not found'
        page = page.replace('src="../vendor/', 'src="../../vendor/')
        page = re.sub(r'<title>([^<]*)</title>', lambda m: '<title>%s (%s)</title>' % (m.group(1), label), page, count=1)
        open(f'{out}/index.html', 'w', encoding='utf8').write(page)
        w = one(sw, "const PREFIX = '%s-';" % app, "const PREFIX = '%s-%s-';" % (dev, app))
        w = one(w, "const VENDOR = '../vendor/';", "const VENDOR = '../../vendor/';")
        open(f'{out}/sw.js', 'w', encoding='utf8').write(w)
        m = dict(man)
        m['name'] = '%s (%s)' % (title, label)
        m['short_name'] = '%s (%s)' % (short, short_label)
        m['id'] = './'; m['start_url'] = './'; m['scope'] = './'
        open(f'{out}/manifest.webmanifest', 'w', encoding='utf8').write(json.dumps(m, ensure_ascii=False, indent=2))
        if os.path.isdir(f'{out}/icons'): shutil.rmtree(f'{out}/icons')
        shutil.copytree(f'{app}/icons', f'{out}/icons')
        print('built', out)
