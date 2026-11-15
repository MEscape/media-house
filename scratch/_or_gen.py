import base64, json, sys, io, urllib.request, pathlib, time
from PIL import Image
key = [l.split('=',1)[1].strip().strip('"') for l in open('.env') if l.startswith('MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY=')][0]
model, out, prompt = sys.argv[1], sys.argv[2], sys.argv[3]
content = []
for n in (1997, 1993, 1994, 1995, 1996):
    im = Image.open(f'C:/Users/L14/Pictures/GOPR{n}.JPG').convert('RGB'); im.thumbnail((1280,1280))
    b = io.BytesIO(); im.save(b, 'JPEG', quality=90)
    content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}})
content.append({"type": "text", "text": prompt})
body = {"model": model, "messages": [{"role": "user", "content": content}], "modalities": ["image", "text"],
        "image_config": {"aspect_ratio": "3:4"}}
req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(body).encode(),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
t=time.time()
try:
    r = json.load(urllib.request.urlopen(req, timeout=300))
except urllib.error.HTTPError as e:
    print(e.code, e.read()[:800].decode()); sys.exit(1)
msg = r['choices'][0]['message']
for i, img in enumerate(msg.get('images') or []):
    url = img['image_url']['url']; data = base64.b64decode(url.split(',',1)[1])
    pathlib.Path(out).write_bytes(data); print('saved', out, Image.open(io.BytesIO(data)).size)
print('text:', (msg.get('content') or '')[:200]); print('usage', r.get('usage'), round(time.time()-t,1),'s')
