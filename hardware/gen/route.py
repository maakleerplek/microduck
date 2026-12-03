"""Autoroute a generated board with freerouting, then add post-route copper and fill zones.
Run with KiCad python.  usage: route.py <board.kicad_pcb> [passes] [placement_module]"""
import sys, os, subprocess, glob, json, pcbnew
def _local(key):
    """Machine-specific paths: environment variable first, else hardware/gen/local.json (not in git)."""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'local.json')
    return json.load(open(p)).get(key) if os.path.exists(p) else None


JAR = os.environ.get('FREEROUTING_JAR') or _local('freerouting_jar')
assert JAR, 'set FREEROUTING_JAR to a freerouting 2.1 jar (or put {"freerouting_jar": "..."} in hardware/gen/local.json)'
path = os.path.abspath(sys.argv[1])
passes = sys.argv[2] if len(sys.argv) > 2 else '8'
base = path[:-10]
dsn, ses = base + '.dsn', base + '.ses'
raw = base + '.routed_raw.kicad_pcb'
if '--post-only' not in sys.argv:
    # --continue: start from the previous raw routing result and let the router finish what is left
    b = pcbnew.LoadBoard(raw if '--continue' in sys.argv else path)
    assert pcbnew.ExportSpecctraDSN(b, dsn), 'dsn export failed'
    if os.path.exists(ses):
        os.remove(ses)
    try:
        # this router version ignores -mp; router.job_timeout is what makes it stop and write its best result
        job = int(os.environ.get('JOB_TIMEOUT', '240'))
        r = subprocess.run(['java', '-Djava.awt.headless=true', '-jar', JAR, '-de', dsn, '-do', ses, '-mp', passes, '-mt', '1',
                            '--router.job_timeout=%02d:%02d:%02d' % (job // 3600, job % 3600 // 60, job % 60),
                            '--gui.enabled=false', '--api_server.enabled=false',
                            '--usage_and_diagnostic_data.disable_analytics=true'],
                           capture_output=True, text=True, timeout=int(os.environ.get('ROUTE_TIMEOUT', '1500')))
    except subprocess.TimeoutExpired:
        print('freerouting timed out')
    assert os.path.exists(ses), 'no session file'
    b = pcbnew.LoadBoard(raw if '--continue' in sys.argv else path)
    assert pcbnew.ImportSpecctraSES(b, ses), 'ses import failed'
    pcbnew.SaveBoard(raw, b)
    for ext in ('.kicad_pro', '.kicad_prl'):
        pass
import shutil
shutil.copy(base + '.kicad_pro', base + '.routed_raw.kicad_pro')
b = pcbnew.LoadBoard(raw)
mods = [a for a in sys.argv[3:] if not a.startswith('--')]
if mods:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    __import__(mods[0]).post_route(b)
# ground pours on the remaining layers (added after routing so the router vias every GND pad to the In1 plane)
gnd = b.FindNet('/GND')
bb = b.GetBoardEdgesBoundingBox()
m = pcbnew.FromMM(0.35)
for lay in (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b)
    z.SetLayer(lay); z.SetNetCode(gnd.GetNetCode())
    o = z.Outline(); o.NewOutline()
    for x, y in ((bb.GetLeft() + m, bb.GetTop() + m), (bb.GetRight() - m, bb.GetTop() + m),
                 (bb.GetRight() - m, bb.GetBottom() - m), (bb.GetLeft() + m, bb.GetBottom() - m)):
        o.Append(x, y)
    z.SetAssignedPriority(0); z.SetLocalClearance(pcbnew.FromMM(0.25)); z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetThermalReliefGap(pcbnew.FromMM(0.25)); z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
# router leftovers: track stubs that end nowhere (DRC track_dangling); a dead-end chain carries no current
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcbgen import remove_dangling
if remove_dangling(b):
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(path, b)
print('routed:', len(b.GetTracks()), 'track segments/vias')
