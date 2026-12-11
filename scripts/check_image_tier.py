import sys, json, base64, cv2, anthropic
sys.path.insert(0, "pipeline")
from config import PROCESSED
c = anthropic.Anthropic()
tasks = json.loads((PROCESSED / "tasks.json").read_text())
for t in sorted(tasks, key=lambda t: -t["W"] * t["H"])[:1] + [t for t in tasks if t["category"] == "mobile"][:1]:
    im = cv2.imread(str(PROCESSED / "img" / f"{t['img']}.png"))
    b = base64.standard_b64encode(cv2.imencode(".png", im)[1].tobytes()).decode()
    try:
        r = c.messages.create(model="claude-haiku-5-5", max_tokens=50, output_config={"effort": "low"},
            messages=[{"role": "user", "content": [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b},
                       "transformations": {"oversized_image": "error"}}, {"type": "text", "text": "Image width and height in px? Reply 'WxH' only."}]}])
        print(t["W"], t["H"], "OK in_tokens", r.usage.input_tokens, "->", next(x.text for x in r.content if x.type == "text"))
    except anthropic.BadRequestError as e:
        print(t["W"], t["H"], "REJECTED:", str(e)[:300])
