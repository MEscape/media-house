import base64, json, sys, io, urllib.request, pathlib, time
from PIL import Image
key = [l.split('=',1)[1].strip().strip('"') for l in open('.env') if l.startswith('MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY=')][0]
out, base, direction = sys.argv[1], sys.argv[2], sys.argv[3]
def enc(im):
    im = im.convert("RGB"); im.thumbnail((1024, 1024)); b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}}
cut = Image.open(f"scratch/studio/cut_{base}.png"); grey = Image.new("RGBA", cut.size, (200,200,200,255)); grey.alpha_composite(cut)
content = [enc(grey)] + [enc(Image.open(f"scratch/studio/head_{n}.jpg")) for n in (1993, 1997, 1996, 1994, 1995)]
prompt = ("Image 1 is a real photo of a person. Images 2-6 are close-ups of the SAME person from other angles. "
 "Edit image 1: change ONLY the pose and the facial expression to: " + direction + ". "
 "The face must stay exactly this person - copy it from the close-ups: the same eye shape and size, eyelids, eyebrows, "
 "nose shape, lip shape and thickness, jawline, face length, skin tone and freckles, and the same wavy brown mullet. "
 "Do not enlarge the eyes, do not smooth the skin, do not make the face rounder, younger or prettier. A natural, real "
 "expression of THIS person. Upper body from mid-chest up, the whole hair in frame. Plain flat light-grey background, "
 "soft even studio light, sharp focus. Photorealistic photograph.")
content.append({"type": "text", "text": prompt})
body = {"model": "google/gemini-nano-banana-2.1", "messages": [{"role": "user", "content": content}], "modalities": ["image", "text"], "image_config": {"aspect_ratio": "3:4"}}
req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
r = json.load(urllib.request.urlopen(req, timeout=300)); msg = r['choices'][0]['message']
pathlib.Path(out).write_bytes(base64.b64decode(msg['images'][0]['image_url']['url'].split(',',1)[1])); print(out, r['usage']['cost'])
