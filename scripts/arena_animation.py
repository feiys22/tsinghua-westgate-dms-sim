"""Arena 16.20 animation. Static PNGs supply the architecture, all moving objects are native."""
import ctypes
import io
import time
from contextlib import contextmanager
from pathlib import Path

import olefile
import pythoncom
import win32clipboard
import win32com.client
from PIL import Image

ASSETS = Path(__file__).resolve().parents[1] / "arena_model" / "assets" / "animation"
# The floor plan and dashboard share one embedded bitmap so we only paste once.
WIDTH, HEIGHT, DASHBOARD = 3304, 900, 1704
TEAL, RUST, NAVY, PURPLE = "007d70", "c36532", "183a39", "56217c"
QUEUE = "Var_Upstream_Q + NQ(South Snake Queue.Queue)"


def color(value):
    r, g, b = bytes.fromhex(value)
    return r + (g << 8) + (b << 16)


def xy(x, y, dashboard=False):
    return round(4 * (x + (DASHBOARD if dashboard else 0))), round(4 * y) - 3900


def rect(x1, y1, x2, y2, dashboard=False):
    return (*xy(x1, y1, dashboard), *xy(x2, y2, dashboard))


def bitmap(scenario):
    with Image.open(ASSETS / f"{scenario}.png") as img:
        if img.size != (WIDTH, HEIGHT):
            raise ValueError("Animation background must match the Arena canvas")
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "BMP")
        return buf.getvalue()


def _open_clipboard():
    for attempt in range(12):
        try:
            win32clipboard.OpenClipboard()
            return
        except Exception:
            if attempt == 11:
                raise
            time.sleep(.1)


@contextmanager
def temporary_dib(data):
    """Restore clipboard items in memory, unless the user copied something during paste."""
    user = ctypes.windll.user32
    handle = ctypes.c_void_p
    user.GetClipboardData.argtypes = [ctypes.c_uint]
    user.GetClipboardData.restype = handle
    user.SetClipboardData.argtypes = [ctypes.c_uint, handle]
    user.SetClipboardData.restype = handle
    duplicate = ctypes.windll.ole32.OleDuplicateData
    duplicate.argtypes = [handle, ctypes.c_uint, ctypes.c_uint]
    duplicate.restype = handle
    saved = []
    _open_clipboard()
    try:
        fmt = 0
        while True:
            fmt = win32clipboard.EnumClipboardFormats(fmt)
            if not fmt:
                break
            original = user.GetClipboardData(fmt)
            if original:
                copied = duplicate(original, fmt, 0)
                if copied:
                    saved.append((fmt, copied))
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
    finally:
        win32clipboard.CloseClipboard()
    sequence = user.GetClipboardSequenceNumber()
    try:
        time.sleep(.4)
        if user.GetClipboardSequenceNumber() != sequence:
            raise RuntimeError("Clipboard changed before Arena paste. Retry the model build.")
        yield
    finally:
        _open_clipboard()
        try:
            if user.GetClipboardSequenceNumber() == sequence:
                win32clipboard.EmptyClipboard()
                for fmt, item in saved:
                    if not user.SetClipboardData(fmt, item):
                        print(f"Could not restore clipboard format {fmt}")
        finally:
            win32clipboard.CloseClipboard()


def embed(m):
    view = m.ActiveView
    view.SplitScreen = False
    x, y, right, bottom = rect(0, 0, WIDTH, HEIGHT)
    view.ZoomRegion(x, y, right, bottom)
    sel = view.Selection
    sel.DeselectAll()
    with temporary_dib(bitmap("S0")[14:]):
        view.Paste(x, y)
    if sel.Count != 1:
        raise RuntimeError("Arena did not insert the two-view background")
    shape = sel.Item(1)
    if (shape.Left, shape.Top) != (x, y):
        sel.Move(x - shape.Left, y - shape.Top)
    shape.Resize(5, right - shape.Right, bottom - shape.Bottom)
    if max(abs(shape.Left - x), abs(shape.Top - y), abs(shape.Right - right),
           abs(shape.Bottom - bottom)) > 5:
        raise RuntimeError("Background does not line up with the native gates")
    sel.DeselectAll()


def replace_background(path, scenario):
    """Replace only the full-size map in a closed working copy, preserving its BMP header."""
    dest = bitmap(scenario)
    with olefile.OleFileIO(str(path), write_mode=True) as doc:
        streams = [k for k in doc.listdir() if doc.get_size(k) == len(dest)]
        backgrounds = []
        for stream in streams:
            b = doc.openstream(stream).read()
            if b[:2] == b'BM' and b[10:30] == dest[10:30]:
                backgrounds.append((stream, b[:54]))
        if len(backgrounds) != 1:
            raise ValueError("Expected one embedded 3304 x 900 map in the model copy")
        key, header = backgrounds[0]
        doc.write_stream(key, header + dest[54:])


def overview(m):
    view = m.ActiveView
    view.SplitScreen = False
    view.Selection.DeselectAll()
    view.ZoomRegion(*rect(-2, -2, 1602, 902))


def metrics(m, draw_text=None, draw_line=None):
    def number(box, expr, fmt, fore, dashboard=False):
        bg = color("fcfbf7" if dashboard else "fcfcf9")
        obj = m.StatusVariables.Create(*rect(*box, dashboard), expr, fmt, False,
                                       bg, bg, color(fore), "Arial")
        obj.UseTitle = False

    def clock(box, dashboard=False):
        bg = color("fcfbf7" if dashboard else "fcfcf9")
        obj = m.StatusClocks.Create(*rect(*box, dashboard), True, True, 60, 13, 2, 32,
                                    bg, bg, color("271732" if dashboard else NAVY))
        obj.UseTitle = False

    def plot():
        bg, accent = color("fcfbf7"), color("9d73bd")
        obj = m.StatusPlots.Create(*rect(626, 316, 1524, 598, True), 90, True, False, 1, 0,
                                   accent, color("d3c6db"), bg)
        obj.UseTitle = False
        obj.ShowXLabels = obj.ShowYLabels = False
        obj.TimeRange = 90
        obj.FillArea = True
        obj.FillAreaColor = accent
        obj.BackgroundColor = bg
        # A small history drops the start of the peak even when the time range is correct.
        obj.AddExpression(QUEUE, 0, 340, 12000, False, color(PURPLE))

    visitor, campus = "TAVG(Tally_Vis_TotalWait)", "TAVG(Tally_Campus_WaitSec)"
    number((31, 310, 209, 386), QUEUE, "##0", TEAL)
    clock((108, 220, 277, 263))
    number((569, 97, 823, 207), QUEUE, "##0", PURPLE, True)
    number((961, 106, 1143, 185), "Var_Vis_Passed", "###0", "271732", True)
    clock((1291, 113, 1536, 169), True)
    number((573, 758, 762, 849), visitor, "#0.00", "271732", True)
    number((910, 758, 1099, 849), campus, "#0.00", "271732", True)
    number((1245, 758, 1457, 849), "100 * TAVG(Tally_Campus_Over30s)", "##0.00", "271732", True)
    plot()
    if draw_text is None:  # The existing scale and ticks stay in place on a visual refresh.
        return
    for value in (0, 100, 200, 300):
        y = 598 - value * 282 / 340
        draw_text(m, *xy(570 if value else 593, y + 7, True), str(value), size=79, color=color("5f536a"))
        draw_line(m, *rect(614, y, 625, y, True), color("baa9c9"))
    for minutes in range(0, 91, 15):
        x = 626 + 898 * minutes / 90
        draw_line(m, *rect(x, 599, x, 609, True), color("baa9c9"))
        draw_text(m, *xy(x - (5 if not minutes else 12), 636, True), str(minutes),
                  size=79, color=color("5f536a"))


def sharing_indicators(m, continuous=False):
    """Only the combined model has an open/closed lamp and editable thresholds."""
    for area in (rect(993, 537, 1067, 549), rect(887, 269, 941, 285, True)):
        m.StatusLevels.Create(*area, "Var_TidalOpen", 0, 2, 0, 1,
                              color("e3e5e6"), color("babfc1"), color("ef8524"))
    paper = color("fcfbf7")
    for x, expr in ((1126, "Var_InTransit" if continuous else "Ctrl_TidalOpen"),
                    (1265, "NQ(Tidal Shared Turnstile.Queue)" if continuous else "Ctrl_TidalClose")):
        field = m.StatusVariables.Create(*rect(x, 260, x+57, 293, True), expr, "##0",
                                         False, paper, paper, color(PURPLE), "Arial")
        field.UseTitle = False


SHARED_BEND = [(1174, 625), (1120, 602), (1085, 590)]


def refresh(m, scenario, style_shape):
    """Refresh the existing native views without recreating any flowchart modules."""
    overview(m)
    v = m.ActiveView
    sel = v.Selection
    before = m.Modules.Count, m.Connections.Count, m.Queues.Count
    def remove(shape):
        sel.DeselectAll()
        sel.Add(shape)
        if sel.Count != 1:
            raise RuntimeError("Could not select a single animation object")
        sel.Delete()

    for group in (m.StatusClocks, m.StatusPlots, m.StatusVariables):
        for i in range(group.Count, 0, -1):
            remove(group.Item(i).shape)
    for i in range(m.StatusLevels.Count, 0, -1):
        level = m.StatusLevels.Item(i)
        if level.expression == "Var_TidalOpen":
            remove(level.shape)
    metrics(m)
    if scenario == "S4":
        sharing_indicators(m)
    v.SetLayer(16, True)
    try:
        stations = {m.Stations.Item(i).Identifier: m.Stations.Item(i)
                    for i in range(1, m.Stations.Count + 1)}
        start, end = stations["Sta_Shed_Split"], stations["Sta_Tidal_Gate"]
        routes = [m.Routes.Item(i) for i in range(1, m.Routes.Count + 1)]
        old, = [r for r in routes if r.Source.Identifier == start.Identifier
                and r.Destination.Identifier == end.Identifier]
        remove(old.shape)
        vertices = [xy(x, y) for x, y in SHARED_BEND]
        args = [win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_I4, list(col))
                for col in zip(*vertices)]
        route = m.Routes.Create(start, end, False, False, *args)
        style_shape(m, route.shape, line_col=color(PURPLE), lw=1)
        if route.shape.PointCount != len(vertices) + 2:
            raise RuntimeError("Incomplete shared-lane route")
    finally:
        v.SetLayer(16, False)
    if before != (m.Modules.Count, m.Connections.Count, m.Queues.Count):
        raise RuntimeError("Animation refresh changed the model")
    overview(m)


def lanes(m, style_shape):
    def queue(box, name, tint):
        obj = m.Queues.Create(*rect(*box), 1)
        obj.Identifier = name + ".Queue"
        obj.color = color(tint)

    for x, name, resource, tint in [
        (918, "Campus Fixed Turnstile", "Campus_Fixed", RUST),
        (1030, "Tidal Shared Turnstile", "Campus_Tidal", RUST),
        (1176, "Left Wide Gate", "Gate_Left", TEAL),
        (1323, "Mid ID Turnstile", "Gate_Mid", TEAL),
        (1470, "Right ID Turnstile", "Gate_Right", TEAL),
    ]:
        queue((x, 462, x, 520), name, tint)
        m.StatusLevels.Create(*rect(x - 25, 379, x + 25, 391), f"NR(Res_{resource})",
                              0, 2, 0, 1, color("fafaf6"), color("caccc2"), color(tint))
    queue((556, 715, 358, 715), "North Photo Queue", "a29879")
    queue((1304.5, 778, 1592.75, 778), "South Snake Queue", TEAL)

    # These are station centres. The COM constructor uses the top left of a 148 x 54 marker.
    stations = {}
    for name, x, y in [
        ("CampFix_Exit", 918, 300), ("CampFix_Top", 918, 103),
        ("Tidal_Exit", 1030, 300), ("Tidal_Top", 1030, 103),
        ("Left_Exit", 1176, 306), ("Left_Top", 1176, 100),
        ("MR_Exit", 1264, 300), ("MR_Top", 1545, 101),
        ("Shed_Split", 1239, 647), ("Tidal_Gate", 1030, 588),
        ("Left_Wide", 1176, 585), ("Campus_Entry", 974, 679),
        ("Denied_Outside", 1140, 810), ("Middle_Check", 1323, 480), ("Right_Check", 1470, 480),
    ]:
        station = m.Stations.Create(*xy(x - 18.5, y - 6.75))
        station.Identifier = "Sta_" + name
        stations[name] = station

    def route(start, end, tint, via=()):
        vertices = [xy(x, y) for x, y in via]
        args = [win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_I4, list(col))
                for col in zip(*vertices)]
        obj = m.Routes.Create(stations[start], stations[end], False, False, *args)
        style_shape(m, obj.shape, line_col=color(tint), lw=1)
        if obj.shape.PointCount != len(vertices) + 2:
            raise RuntimeError(f"Lost route vertices from {start} to {end}")

    for k in ("CampFix", "Tidal", "Left"):
        route(k + "_Exit", k + "_Top", TEAL if k == "Left" else RUST)
    route("MR_Exit", "MR_Top", TEAL, [(1264, 273), (1545, 273), (1545, 239),
          (1264, 239), (1264, 206), (1545, 206), (1545, 173), (1264, 173),
          (1264, 140), (1545, 140)])
    # Follow the conditional arc above the side gate, clear of the exit path.
    route("Shed_Split", "Tidal_Gate", PURPLE, SHARED_BEND)
    route("Shed_Split", "Left_Wide", TEAL)

    # A failed scan rejoins the accessible lane. Only a refused entry goes through
    # the side gate. Both paths include that gate before their destinations diverge.
    for origin, approach in [
        ("Middle_Check", [(1251, 491), (1251, 550)]),
        ("Right_Check", [(1396, 491), (1396, 550)]),
        ("Tidal_Gate", [(1054, 572)]),
    ]:
        x = approach[-1][0]
        if origin == "Tidal_Gate":
            route(origin, "Left_Wide", TEAL, [(1108, 589)])
            gate = [(1080, 600), (1120, 619)]
        else:
            route(origin, "Left_Wide", TEAL, approach + [(x - 18, 567), (1205, 585)])
            gate = approach + [(x - 23, 580), (1165, 615)]
        gate += [(1140, 641), (1140, 757)]
        route(origin, "Denied_Outside", "923b3b", gate)
        route(origin, "Campus_Entry", RUST, gate + [(1092, 757), (1068, 748),
              (1048, 725), (1034, 704), (1013, 685)])


def create(m, draw_text, draw_line, style_shape):
    embed(m)
    overview(m)
    metrics(m, draw_text, draw_line)
    lanes(m, style_shape)
    for name, key, box in [
        ("WestGate_2D_Stage", "1", rect(-2, -2, 1602, 902)),
        ("KPI_Dashboard", "2", rect(-2, -2, 1602, 902, True)),
        ("Stage_and_Dashboard", "3", (-10, -3910, 13226, -290)),
        ("Flowchart_Overview", "4", (40, 100, 11960, 7120)),
        ("Core_Gates_Zoom", "5", rect(676, 294, 1594, 821)),
    ]:
        m.NamedViews.Create(name, key, *box)
    for layer in (12, 16, 26):  # T bars, construction routes, station markers
        m.ActiveView.SetLayer(layer, False)
        m.ActiveView.SetRunLayer(layer, False)
    m.ActiveView.SetRunLayer(28, True)
    overview(m)
