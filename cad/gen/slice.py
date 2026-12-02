"""Slice binary STLs with a plane and draw the cut outlines (quick geometry inspection)."""
import sys, struct, numpy as np
from PIL import Image, ImageDraw

def load(p):
    f = open(p, 'rb'); f.read(80); n = struct.unpack('<I', f.read(4))[0]
    d = np.frombuffer(f.read(n * 50), dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]))
    return d['v'].reshape(-1, 3, 3).astype(float)

def cut(tri, axis, val):
    segs = []
    d = tri[:, :, axis] - val
    for t, dd in zip(tri, d):
        pts = []
        for i in range(3):
            a, b = dd[i], dd[(i + 1) % 3]
            if (a > 0) != (b > 0):
                s = a / (a - b)
                pts.append(t[i] + s * (t[(i + 1) % 3] - t[i]))
        if len(pts) == 2:
            segs.append(pts)
    return segs

def draw(files, axis, val, out, box, scale=8):
    ax = [i for i in range(3) if i != axis]
    (x0, x1), (y0, y1) = box
    W, H = int((x1 - x0) * scale), int((y1 - y0) * scale)
    im = Image.new('RGB', (W, H), 'white'); dr = ImageDraw.Draw(im)
    for g in range(int(x0 // 10 * 10), int(x1) + 1, 10):
        X = (g - x0) * scale; dr.line([(X, 0), (X, H)], fill=(225, 225, 225)); dr.text((X + 2, 2), str(g), fill=(120, 120, 120))
    for g in range(int(y0 // 10 * 10), int(y1) + 1, 10):
        Y = H - (g - y0) * scale; dr.line([(0, Y), (W, Y)], fill=(225, 225, 225)); dr.text((2, Y + 2), str(g), fill=(120, 120, 120))
    cols = [(31, 119, 180), (255, 127, 14), (44, 160, 44), (148, 103, 189), (140, 86, 75), (214, 39, 40)]
    for k, f in enumerate(files):
        for a, b in cut(load(f), axis, val):
            dr.line([((a[ax[0]] - x0) * scale, H - (a[ax[1]] - y0) * scale), ((b[ax[0]] - x0) * scale, H - (b[ax[1]] - y0) * scale)], fill=cols[k % 6], width=2)
        dr.text((W - 190, 4 + 12 * k), f.split('/')[-1], fill=cols[k % 6])
    im.save(out)

if __name__ == '__main__':
    axis = 'xyz'.index(sys.argv[1]); val = float(sys.argv[2]); out = sys.argv[3]
    box = [tuple(float(v) for v in sys.argv[4].split(',')), tuple(float(v) for v in sys.argv[5].split(','))]
    draw(sys.argv[6:], axis, val, out, box)
