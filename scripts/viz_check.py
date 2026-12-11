import sys, os, pandas as pd, cv2
d, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
f = pd.read_csv(f"{d}/vsgui10k_fixations.csv")
s = f[f.img_type == 2]
for absent in [False, True]:
    for (img, tgt), g in list(s[s.absent == absent].groupby(["img_name", "tgt_id"]))[3:5]:
        im = cv2.imread(f"{d}/vsgui10k-images/{img}")
        H, W = im.shape[:2]
        r = g.iloc[0]
        x, y, w, h = [int(v) for v in (r.tgt_x * W, r.tgt_y * H, r.tgt_width * W, r.tgt_height * H)]
        cv2.rectangle(im, (x, y), (x + w, y + h), (0, 0, 255), 3)
        for pid, gp in g.groupby("pid"):
            pts = [(int(a * W), int(b * H)) for a, b in zip(gp.FPOGX_scaled, gp.FPOGY_scaled)]
            for i, p in enumerate(pts):
                cv2.circle(im, p, 6, (255, 120, 0), -1)
                if i: cv2.line(im, pts[i - 1], p, (255, 120, 0), 1)
        cv2.putText(im, f"absent={absent} '{r.tgt_text}' {r.tgt_color} {W}x{H}", (10, 30), 0, 0.8, (0, 0, 255), 2)
        cv2.imwrite(f"{out}/{'abs' if absent else 'pres'}_{img}", im)
        print(absent, img, tgt, W, H, r.tgt_text)
