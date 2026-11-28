import base64, json, sys, urllib.request, pathlib, time
key = [l.split('=',1)[1].strip().strip('"') for l in open('.env') if l.startswith('MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY=')][0]
model, out = sys.argv[1], sys.argv[2]
prompt = ("Wide 16:9 background plate for a YouTube thumbnail: a pitch-black night sky with several large golden, "
  "pink and white firework bursts and glowing sparks, soft smoke, bokeh, bright towards the right half, dark and "
  "empty in the lower left. No people, no text, no logos, no objects in the foreground. Photographic, high contrast.")
body = {"model": model, "messages": [{"role": "user", "content": prompt}], "modalities": ["image"], "image_config": {"aspect_ratio": "16:9"}}
req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
t=time.time()
try: r = json.load(urllib.request.urlopen(req, timeout=300))
except urllib.error.HTTPError as e: print(e.code, e.read()[:300]); sys.exit()
msg = r['choices'][0]['message']; pathlib.Path(out).write_bytes(base64.b64decode(msg['images'][0]['image_url']['url'].split(',',1)[1]))
print(model, r['usage'].get('cost'), round(time.time()-t,1))
