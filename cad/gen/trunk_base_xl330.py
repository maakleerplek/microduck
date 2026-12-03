"""XL330 variant: extend the cable opening in the trunk base rearwards, from x -6 to x -10 (as on the kryakva clone).

usage: trunk_base_xl330.py      writes cad/xl330/trunk_base_opening.step and .3mf, and cad/build/trunk_base_xl330.stl
                                 (trunk frame, mm), which geom.py and blender_prep.py use in place of the original mesh

Why: the neck cable bundle, the head-servo cable and the two battery leads pass this opening (docs/mechanical.md
sections 4 and 5). The original slot (12 x 6 mm, x -6..+6, round ends) pinches the bundles against the hip links at the
hip-yaw limits and leaves no room for the battery leads. The longer slot is only visible from below, between the legs.
The trunk base comes from the STEP conversion of Pollen's mesh (tianjin66, CC BY-NC-SA 4.0), placed with the MJCF.
"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit, mjcf_asm

STEP = fit.SRC + '/cad_src/microduck-step-3d-models-ai-stl/02_STEP_final/trunk_base__躯干底板__x1.step'
X_NEW, X_OLD, HALF_W = -10.0, -6.0, 3.0      # new rear end, old rear end, half width of the slot (mm)


def main():
    out = os.path.join(HERE, '..', 'xl330', 'trunk_base_opening')
    allp, _ = mjcf_asm.collect(fit.MJCF, 'trunk_base')
    T = [t for b, m, f, t in allp if m == 'trunk_base'][0].copy()
    T[:3, 3] *= 1000
    zc = 0.75                      # mid-thickness of the plate at the opening (plate z -1.0 .. 2.5 incl. ribs)
    cmds = [{"command": "file.insert_step", "params": {"path": STEP, "name": "tb"}},
            {"command": "occurrence.move", "params": {"occurrence": "tb", "space": "world", "tolerance": 1e-4,
                                                      "to_matrix": [round(float(v), 6) for v in T[:3, :].reshape(-1)],
                                                      "move_grounded": True}},
            {"command": "body.rename", "params": {"body": "Open CASCADE STEP translator 8.0 1", "name": "trunk_base"}},
            # straight part of the extension, from the new round end's centre to the old slot
            fit.box(X_NEW + HALF_W, -HALF_W, zc - 6, X_OLD + HALF_W, HALF_W, zc + 6, "cut", "SlotExt", "trunk_base"),
            fit.cyl((X_NEW + HALF_W, 0, zc - 6), (0, 0, 1), 2 * HALF_W, 12, "cut", "SlotEnd", "trunk_base"),
            {"command": "file.export_step", "params": {"path": out + '.step', "bodies": ["trunk_base"]}},
            {"command": "file.export_3mf", "params": {"path": out + '.3mf', "bodies": ["trunk_base"], "quality": "fine"}},
            {"command": "file.export", "params": {"path": os.path.join(fit.B, 'trunk_base_xl330.stl'), "bodies": ["trunk_base"]}},
            {"command": "inspect.measure", "params": {"bodies": ["trunk_base"]}}]
    d = fit.run(cmds, 'xl330_trunk_base.sc', None, '_tb_res.json', ['--validation', 'off'])
    m = [r for r in d if isinstance(r, dict) and 'bodies' in r and isinstance(r['bodies'], list) and r['bodies']
         and isinstance(r['bodies'][0], dict)]
    print(json.dumps(m[:1])[:400] if m else d)


if __name__ == '__main__':
    main()
