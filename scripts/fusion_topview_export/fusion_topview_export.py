"""Fusion script: export the top-view geometry of the open SAGE_Master for the harness drawing.

Run INSIDE Autodesk Fusion with SAGE_Master open and active:
  Utilities > Scripts and Add-Ins > Scripts > "+" > Script or add-in from device >
  pick this folder (scripts/fusion_topview_export) > select it > Run.
Writes harness/harness_layout/_cad/tris_xy.f32 and index.json (every visible body, meshed, X/Y in mm).
Then run:  python scripts/cad_topview_extract.py  and  python scripts/build_harness_topview_html.py
"""
import adsk.core, adsk.fusion, json, array, os, time

OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "harness", "harness_layout", "_cad"))

def run(_context: str):
    app = adsk.core.Application.get()
    ui = app.userInterface
    t0 = time.time()
    d = adsk.fusion.Design.cast(app.activeProduct)
    root = d.rootComponent
    os.makedirs(OUT, exist_ok=True)
    xy = array.array("f")
    idx = []
    items = [(None, b) for b in root.bRepBodies]
    for occ in root.allOccurrences:
        if occ.isVisible:
            items += [(occ, b) for b in occ.bRepBodies]
    for occ, b in items:
        if not b.isVisible:
            continue
        mc = b.meshManager.createMeshCalculator()
        mc.setQuality(adsk.fusion.TriangleMeshQualityOptions.LowQualityTriangleMesh)
        m = mc.calculate()
        c, ni = m.nodeCoordinatesAsFloat, m.nodeIndices
        start = len(xy) // 6
        for k in range(0, len(ni), 3):
            for j in range(3):
                p = ni[k + j] * 3
                xy.append(c[p] * 10.0); xy.append(c[p + 1] * 10.0)
        bb = b.boundingBox
        idx.append(dict(path=occ.fullPathName if occ else "ROOT", body=b.name, start=start, n=len(ni) // 3,
                        bb=[round(v * 10, 1) for v in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z)]))
    with open(os.path.join(OUT, "tris_xy.f32"), "wb") as f:
        xy.tofile(f)
    with open(os.path.join(OUT, "index.json"), "w") as f:
        json.dump(idx, f)
    msg = f"{len(idx)} bodies, {len(xy)//6} triangles exported in {time.time()-t0:.0f} s to\n{OUT}"
    print(msg)
    if ui:
        ui.messageBox(msg + "\n\nNext: python scripts/cad_topview_extract.py, then python scripts/build_harness_topview_html.py")
