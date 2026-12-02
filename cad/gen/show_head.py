import json, os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit
h = os.path.join(fit.HW, 'head', 'fab', 'microduck_head.step')
h0 = fit.step_bbox(h)
print('step min', h0)
M = fit.place([[0, 1, 0], [0, 0, 1], [1, 0, 0]], (66.9, -fit.HEAD_W / 2, 135.0 - fit.HEAD_H / 2), h0)
cmds = [{"command": "file.insert_step", "params": {"path": os.path.abspath(h), "name": "head_pcb"}},
        {"command": "occurrence.move", "params": {"occurrence": "head_pcb", "space": "world", "move_grounded": True, "to_matrix": M}}]
fit.run(cmds, 'hd1910_head.sc', 'kryakva.sc', '_hres.json')
print('ok')
