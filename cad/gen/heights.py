"""Component heights from the board STEP exports (KiCad 3D models) against the space each board has.

usage: heights.py            writes cad/results/heights.txt

Budgets (docs/design.md, docs/mechanical.md):
  body front  : 4.2 mm above the board, connectors excepted (they are checked with their plugs in plugs.py / sweep.py)
  body back   : the board stands 1.6 mm off the battery support on its bosses; through-hole tails go into pockets
  head front  : about 12 mm to the face; the clearance check gives the real distance per part
  head back   : the cavity behind the board, at least 13 mm deep (HD-1910 section)
The heights are those of the KiCad library 3D models, not of the parts that will be bought; footprints without a
3D model are listed so their datasheet height can be checked by hand.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plugs

BUDGET = {('body', 'top'): 4.2, ('body', 'bottom'): 1.6, ('head', 'top'): 12.0, ('head', 'bottom'): 13.0}


def main():
    lines = ['component heights from the KiCad STEP exports (library 3D models), mm above / below the board surface']
    for board in ('body', 'head'):
        sb = plugs.step_bodies(board)
        fps, _ = plugs.pcb(board)
        pcb_lo, pcb_hi = [v for k, v in sb.items() if k.endswith('_PCB')][0]
        bot = pcb_lo[2]
        top = min(lo[2] for n, (lo, hi) in sb.items() if not n.endswith('_PCB') and lo[2] > bot + 0.3)
        # group STEP bodies by footprint: the footprint whose position lies in the body's bbox (nearest centre wins)
        per = {}
        for n, (lo, hi) in sb.items():
            if n.endswith('_PCB'):
                continue
            c = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2)
            side = 'top' if hi[2] - top > bot - lo[2] else 'bottom'      # through-hole parts: the side of the body
            cand = [(abs(f['x'] - c[0]) + abs(-f['y'] - c[1]), r) for r, f in fps.items() if f['side'] == side
                    and lo[0] - 1 <= f['x'] <= hi[0] + 1 and lo[1] - 1 <= -f['y'] <= hi[1] + 1]
            if not cand:
                continue
            r = min(cand)[1]
            up, down = hi[2] - top, bot - lo[2]
            a = per.setdefault(r, [0.0, 0.0])
            a[0], a[1] = max(a[0], up), max(a[1], down)
        lines.append('\n== %s board (thickness in the model %.2f mm)' % (board, top - bot))
        for side in ('top', 'bottom'):
            b = BUDGET[(board, side)]
            rows = []
            for r, f in fps.items():
                if f['side'] != side or r.startswith(('H', 'TP', 'MH', 'G', 'FID', 'NT')) or f['lib'].startswith(('MountingHole', 'TestPoint', 'Fiducial')):
                    continue
                h = per.get(r)
                hh = None if h is None else (h[0] if side == 'top' else h[1])
                tail = None if h is None else (h[1] if side == 'top' else h[0])      # pins through to the other side
                rows.append((-(hh or 0), r, f['lib'].split(':')[1][:44], hh, tail))
            lines.append('-- %s side, budget %.1f mm%s' % (side, b, ' (connectors excepted)' if (board, side) == ('body', 'top') else ''))
            for _, r, lib, hh, tail in sorted(rows):
                conn = r.startswith('J')
                if hh is None and lib.startswith('SolderWire'):
                    flag = 'wire pads: the battery leads are modelled in plugs.py'
                elif hh is None:
                    flag = 'NO 3D MODEL: check datasheet height'
                elif hh > b and not (conn and (board, side) == ('body', 'top')):
                    flag = 'OVER BUDGET by %.2f' % (hh - b)
                else:
                    flag = ('connector, see plug checks' if conn else 'ok, margin %.2f' % (b - hh))
                lines.append('  %-5s %-44s %6s  %s%s' % (r, lib, '-' if hh is None else '%.2f' % hh, flag,
                                                         '' if not tail or tail < 0.3 else '  (pins %.2f through the board)' % tail))
    os.makedirs(plugs.RES, exist_ok=True)
    open(os.path.join(plugs.RES, 'heights.txt'), 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
