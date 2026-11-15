import base64, json, sys, io, urllib.request, pathlib
from PIL import Image
key = [l.split('=',1)[1].strip().strip('"') for l in open('.env') if l.startswith('MEDIA_HOUSE_SECRET_GEMINI_API_KEY=')][0]
model = sys.argv[1]; out = sys.argv[2]; prompt = sys.argv[3]
parts = []
for n in (1997, 1993, 1994, 1995, 1996):
    im = Image.open(f'C:/Users/L14/Pictures/GOPR{n}.JPG').convert('RGB'); im.thumbnail((1280,1280))
    b = io.BytesIO(); im.save(b, 'JPEG', quality=90)
    parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}})
parts.append({"text": prompt})
body = {"contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "3:4"}}}
req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
    data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
try:
    r = json.load(urllib.request.urlopen(req, timeout=180))
except urllib.error.HTTPError as e:
    print(e.code, e.read()[:800].decode()); sys.exit(1)
for c in r.get('candidates', []):
    for p in c.get('content', {}).get('parts', []):
        if 'inlineData' in p:
            pathlib.Path(out).write_bytes(base64.b64decode(p['inlineData']['data'])); print('saved', out)
        elif 'text' in p: print('text:', p['text'][:300])
print('usage', r.get('usageMetadata'))
