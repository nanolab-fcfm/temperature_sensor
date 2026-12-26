"""3D models of the plug-in modules on the NanoLab boards (Temperature Sensor and Clicker).

  d1_mini   D1 mini with ESP-12F and USB-C  -> footprint "ESP"
  max31865  Adafruit MAX31865 breakout 3328 -> footprint "Temperature_module"
  pt100     3-wire Pt100 probe and cable    -> footprint "Temperature_module"
  mhp30     Miniware MHP30 hotplate, wired  -> Clicker header J101 (hw/3d of clicker_instrument)

Each STEP is in its footprint's frame (origin at the footprint origin, +Y up, z = 0 on the
carrier board), so the footprint uses it with zero offset and rotation. The small parts are
KiCad's own library models; set KICAD10_3DMODEL_DIR if KiCad is not in /Applications.

    uv tool install cad && cad server start
    cad run tools/module_models.py          # writes hw/3d/*.step
    for f in hw/3d/*.step; do gzip -9nc $f > ${f%.step}.stpz; done   # what the boards use
"""
import os
import re
from pathlib import Path

import build123d as bd
from cad import model, step
from cad.build123d import paint

LIB = Path(os.environ.get(
    "KICAD10_3DMODEL_DIR",
    "/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels",
))
OUT = Path(__file__).resolve().parent.parent / "hw" / "3d"

GOLD, TIN, SILK, BLACK = "#d9b45a", "#c9cbd0", "#f4f4f0", "#1b1b1d"
STANDOFF = 2.54  # header plastic between the carrier board and the module
SOCKET = 8.5     # female header, for modules with parts on the underside
FILM = 0.03      # drawn thickness of copper, silkscreen and solder lands
PIN = 0.64


def part(shape, label, color):
    shape.label, shape.color = label, color
    return shape


def face_colors(path):
    """The sRGB colour of each face of a KiCad STEP file, in the order of its shells.

    KiCad colours a part face by face (black body, tin legs), which step.read drops.
    """
    entities = dict(re.findall(r"#(\d+)\s*=\s*(.*?);\s*(?=#|ENDSEC)", path.read_text("latin-1"), re.S))

    def refs(key):
        return re.findall(r"#(\d+)", entities[key])

    def color(key):
        if entities[key].startswith("COLOUR_RGB"):
            return "#" + "".join(f"{round(float(v) * 255):02x}" for v in entities[key].rstrip(") \n").split(",")[-3:])
        return next(filter(None, map(color, refs(key))), None)

    def is_a(kind):
        return [key for key, text in entities.items() if re.match(kind + r"\s*\(", text)]

    styled = {refs(key)[-1]: color(refs(key)[0]) for key in is_a("STYLED_ITEM")}
    solids = {refs(key)[0]: styled.get(key) for key in is_a("MANIFOLD_SOLID_BREP")}
    return [styled.get(face) or solids.get(shell) for shell in is_a("CLOSED_SHELL") for face in refs(shell)]


def lib(path, x, y, z, rot=0, flip=False):
    """A KiCad library model placed on the module; flip mounts it on the underside."""
    turn = bd.Rot(0, 180, 0) if flip else bd.Rot(0, 0, 0)
    shape = step.read(str(LIB / path))
    for face, color in zip(shape.faces(), face_colors(LIB / path), strict=True):
        if color:
            paint(shape, face, color)
    return shape.moved(bd.Pos(x, y, z) * turn * bd.Rot(0, 0, rot))


def film(sketch, z):
    return bd.extrude(sketch, FILM).moved(bd.Pos(0, 0, z))


def text(txt, x, y, size, rot=0, align=(bd.Align.CENTER, bd.Align.CENTER)):
    return bd.Pos(x, y) * bd.Rot(0, 0, rot) * bd.Text(
        txt, font_size=size, font="Arial", font_style=bd.FontStyle.BOLD, align=align)


def rect(x0, y0, x1, y1):
    return bd.Pos((x0 + x1) / 2, (y0 + y1) / 2) * bd.Rectangle(abs(x1 - x0), abs(y1 - y0))


def ring(x, y, outer, drill):
    return bd.Pos(x, y) * (bd.Circle(outer / 2) - bd.Circle(drill / 2))


def lands(x, y, rot, pitch, w, h):
    """The two solder lands of a chip component."""
    return [bd.Pos(x, y) * bd.Rot(0, 0, rot) * bd.Pos(s * pitch / 2, 0) * bd.Rectangle(w, h)
            for s in (-1, 1)]


def headers(points, thickness, lift=0.0):
    """Soldered male header: plastic under the module, pins down through the carrier or a socket."""
    top = STANDOFF + thickness
    plastic, pins, solder = [], [], []
    for x, y in points:
        block = bd.Box(2.54, 2.54, STANDOFF)
        block = bd.chamfer(block.edges().filter_by(bd.Axis.Z), 0.5)
        plastic.append(bd.Pos(x, y, STANDOFF / 2) * block)
        pin = bd.Box(PIN, PIN, top + 1.2 + 3.0)
        pin = bd.chamfer(pin.faces().sort_by(bd.Axis.Z)[0].edges(), 0.15)
        pins.append(bd.Pos(x, y, (top + 1.2 - 3.0) / 2) * pin)
        cone = bd.Cone(0.8, 0.42, 0.7) - bd.Box(PIN, PIN, 2)
        solder.append(bd.Pos(x, y, top + FILM + 0.35) * cone)
    up = bd.Pos(0, 0, lift)
    return [part(up * bd.Compound(plastic), "header_plastic", BLACK),
            part(up * bd.Compound(pins), "header_pins", GOLD),
            part(up * bd.Compound(solder), "solder", TIN)]


def module(name, outline, thickness, holes, copper, land, silk, mask, parts, z=STANDOFF):
    """PCB with its artwork, z from the carrier board."""
    drills = [bd.Pos(x, y) * bd.Circle(d / 2) for x, y, d in holes]
    pcb = bd.extrude(outline - drills, thickness).moved(bd.Pos(0, 0, z))
    top = z + thickness
    under = [part(film(c, z - FILM), "copper_bottom", GOLD) for c in copper["both"]]
    layers = [
        part(pcb, "pcb", mask),
        part(bd.Compound([film(c, top) for c in copper["both"] + copper["top"]]), "copper", GOLD),
        part(bd.Compound([film(c, top) for c in land]), "lands", TIN),
        part(bd.Compound([film(c, top) for c in silk]), "silkscreen", SILK),
    ]
    return bd.Compound(label=name, children=layers + under + parts)


# ---------------------------------------------------------------- D1 mini (ESP-12F, USB-C)
@model
def d1_mini():
    """The lab's D1 mini: shielded ESP-12F on top; USB-C, CH340 and reset button underneath.

    Outline from the D1 mini drawing, part positions measured on a photo of the micro-USB version.
    It is drawn on female sockets, which leave room for the USB port under the board.
    """
    t, z = 1.0, SOCKET + STANDOFF
    top = z + t
    # The lab footprint puts the rows 22.098 mm apart (the real board: 22.86).
    names = {-1: ["3V3", "D8", "D7", "D6", "D5", "D0", "A0", "RST"], 1: ["5V", "G", "D4", "D3", "D2", "D1", "RX", "TX"]}
    pins = [(s * 11.049, -5.334 + 2.54 * i) for s in names for i in range(8)]

    body = bd.make_face(bd.Polyline(
        (-12.7, 17.65), (-10.2, 20.15), (10.2, 20.15), (12.7, 17.65), (12.7, -14.15), (-12.7, -14.15), close=True))
    body -= rect(-13, -15, -10.8, -8.35)
    body -= bd.Pos(-12.7, -8.35) * bd.Circle(1.9)
    usb = -0.5
    body -= rect(usb - 4.9, -15, usb + 4.9, -13.4)

    tabs = [(usb + x, y) for x in (-4.32, 4.32) for y in (-7.29, -11.4)]
    button = [(-9.7, -9.6), (-9.7, -12.0)]
    chips = [(8.7, -12.6, 0), (8.5, -6.8, 0), (7.6, -3.5, 0), (5.7, -3.4, 0), (6.4, 0, 0), (6.4, 1.6, 0), (6.4, 3.2, 0),
             (6.3, 9.5, 0), (6.3, 11.2, 0), (0.4, 7.2, 0), (0.4, 8.8, 0), *((-5.9, 2.7 + 1.95 * i, 0) for i in range(6))]
    land = [bd.Pos(x, y) * bd.SlotOverall(2.2, 1.4, rotation=90) for x, y in tabs]
    land += [bd.Pos(x, y) * bd.Circle(0.75) for x, y in button]
    under = [s for x, y, r in chips for s in lands(x, y, r, 1.6, 0.8, 0.95)]
    copper = {"both": [ring(x, y, 1.6, 1.0) for x, y in pins], "top": []}
    silk = [text(n, s * 9.15, -5.334 + 2.54 * i, 1.0, 90 * s) for s, row in names.items() for i, n in enumerate(row)]
    silk.append(text("RESET", -7.35, -7.8, 1.0))

    # Shield print, read from the antenna towards the USB port
    esp = lib("RF_Module.3dshapes/ESP-12E.step", 0, 8.15, top)
    can = max(esp.faces().filter_by(bd.Axis.Z).group_by(bd.Axis.Z)[-1], key=lambda f: f.area)
    c = can.center()
    pill = bd.Pos(3.2, -1.6) * bd.Rot(0, 0, -90) * bd.SlotOverall(8.2, 3.4) - text("WiFi", 3.2, -1.6, 2.3, -90)
    marks = [pill, text("FC", -0.6, 5.0, 2.8, -90)]
    marks += [text(line, x, -2.0, size, -90) for line, x, size in (
        ("ESP8266MOD", 0.3, 1.05), ("ISM 2.4GHz", -1.3, 0.95), ("PA +25dBm", -2.8, 0.95), ("802.11b/g/n", -4.3, 0.95))]

    def below(path, x, y, rot=0):
        return lib(path, x, y, z, rot, flip=True)

    socket = "Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x08_P2.54mm_Vertical.step"
    parts = headers(pins, t, SOCKET) + [
        *(lib(socket, s * 11.049, 12.446, 0) for s in names),
        esp, part(film(bd.Sketch() + marks, 0).moved(bd.Pos(c.X, c.Y, c.Z)), "shield_print", "#f0f0f0"),
        part(film(bd.Sketch() + under, z - FILM), "lands_bottom", TIN),
        below("Connector_USB.3dshapes/USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step", usb, -10.26),
        below("Button_Switch_SMD.3dshapes/SW_SPST_B3U-3000P.step", -9.4, -11.0, -90),
        below("Package_SO.3dshapes/SOIC-16_3.9x9.9mm_P1.27mm.step", -0.7, -2.0, 90),
        below("Package_TO_SOT_SMD.3dshapes/SOT-23-5.step", 10.2, -9.8, 90),
        *(below("Package_TO_SOT_SMD.3dshapes/SOT-23.step", x, y) for x, y in ((6.2, -7.8), (0.4, 4.5), (0.5, 11.7))),
        *(below("Capacitor_SMD.3dshapes/C_0603_1608Metric.step", x, y, r) for x, y, r in chips),
    ]
    holes = [(x, y, 1.0) for x, y in [*pins, *tabs]] + [(usb + x, -7.79, 0.65) for x in (-2.89, 2.89)]
    return module("d1_mini", body, t, holes, copper, land, silk, "#1676b0", parts, z)


# ---------------------------------------------------------------- Adafruit MAX31865 (3328)
@model
def max31865():
    """Coordinates are those of Adafruit's Eagle board (Adafruit-MAX31865-PCB, rev B)."""
    t, top = 1.6, STANDOFF + 1.6
    pins = [(3.81 + 2.54 * i, 2.667) for i in range(8)]
    mount = [(2.54, 25.4, 2.5), (22.86, 25.4, 2.5)]
    body = rect(0, 0, 25.4, 27.94)
    body = bd.fillet(body.vertices(), 2.54)

    jumper = [rect(-0.45 + dx, -0.75, 0.45 + dx, 0.75) for dx in (-1.016, 0, 1.016)]
    copper = {
        "both": [ring(x, y, 1.778, 1.0) for x, y in pins] + [ring(x, y, 3.2, d) for x, y, d in mount],
        "top": [bd.Pos(18.288, 16.002) * j for j in jumper]
               + lands(16.383, 19.05, 0, 1.3, 1.1, 1.5) + lands(9.144, 19.05, 0, 1.3, 1.1, 1.5)
               + [bd.Pos(23.749, 21.717) * bd.Circle(0.5), bd.Pos(1.27, 3.556) * bd.Circle(0.5)],
    }
    caps = [(4.572, 14.859, 0), (17.272, 9.779, 0), (12.7, 16.256, 0), (4.572, 5.969, 0), (4.572, 12.573, 0),
            (13.843, 6.604, 90)]
    resistors = [(17.526, 11.938, 0), (18.542, 6.604, 90), (22.606, 6.858, 90), (7.239, 6.731, 90)]
    diodes = [(16.51, 6.604, 90), (10.287, 5.969, 180), (20.574, 6.858, 90)]
    land = [s for x, y, r in caps + resistors for s in lands(x, y, r, 1.9, 1.24, 1.5)]
    land += [s for x, y, r in diodes for s in lands(x, y, r, 2.3, 0.7, 0.7)]

    END = (bd.Align.MAX, bd.Align.MAX)
    silk = [text(s, x, y, 1.15) for s, x, y in [
        ("SDI", 16.51, 1.0), ("CLK", 11.557, 1.0), ("CS", 19.05, 4.35), ("SDO", 13.97, 4.35),
        ("RDY", 21.844, 1.0), ("3V3", 8.89, 4.35), ("VIN", 3.81, 4.35), ("GND", 6.477, 1.0)]]
    silk += [text("MAX31865", 5.588, 16.9, 1.55),
             text("F+", 21.0, 22.6, 1.15, 90), text("RTD+", 13.55, 18.6, 1.0, 90),
             text("RTD-", 11.85, 18.6, 1.0, 90), text("F-", 4.4, 22.6, 1.15, 90),
             text("24", 17.78, 14.7, 1.1, 0, END), text("3", 19.939, 14.7, 1.1, 0, END),
             text("2/3 Wire", 7.1, 19.5, 1.1, 0, END),
             text("2 Wire", 18.45, 18.6, 1.1, 0, (bd.Align.MIN, bd.Align.MIN)),
             text("Rref", 19.3, 11.938, 1.15, 0, (bd.Align.MIN, bd.Align.CENTER)),
             rect(15.62, 10.8, 22.99, 13.08) - rect(15.87, 11.05, 22.74, 12.83)]

    qfn = "Package_DFN_QFN.3dshapes/QFN-20-1EP_5x5mm_P0.65mm_EP3.35x3.35mm.step"
    block = "TerminalBlock_Phoenix.3dshapes/TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal.step"
    parts = headers(pins, t) + [
        lib(qfn, 12.192, 11.811, top, 90),
        part(film(text("MAX\n31865", 12.192, 11.811, 0.85), top + 0.8), "marking", "#8b8b8f"),
        lib("Package_TO_SOT_SMD.3dshapes/SOT-23-5.step", 4.572, 9.271, top, 90),
        # Library origin is pin 1 with the wire entry towards -Y: turn it to face the board edge.
        lib(block, 17.956, 24.257, top, 180),
        lib(block, 10.971, 24.257, top, 180),
    ]
    parts += [lib("Capacitor_SMD.3dshapes/C_0805_2012Metric.step", x, y, top, r) for x, y, r in caps]
    parts += [lib("Resistor_SMD.3dshapes/R_0805_2012Metric.step", x, y, top, r) for x, y, r in resistors]
    parts += [lib("Diode_SMD.3dshapes/D_SOD-323.step", x, y, top, r) for x, y, r in diodes]
    # Terminal-block pads
    copper["both"] += [ring(x, 24.257, 2.18, 1.1) for x in (17.956, 14.456, 10.971, 7.471)]
    holes = [(x, y, 1.0) for x, y in pins] + mount + [(x, 24.257, 1.1) for x in (17.956, 14.456, 10.971, 7.471)]
    board = module("adafruit_max31865", body, t, holes, copper, land, silk, "#0a4ea3", parts)
    # Eagle frame -> footprint frame: pad 1 lands on (11.43, -11.43), pad 8 on (11.43, 6.35).
    return bd.Pos(14.097, -15.24, 0) * bd.Rot(0, 0, 90) * board


# ---------------------------------------------------------------- 3-wire Pt100 probe
@model
def pt100():
    """A generic probe wired to the MAX31865: the red pair in F+ and RTD+, white in RTD-.

    Drawn looking down on the board: +Y leaves the terminal block over the board edge, and the
    cable lies on the table to the left of the board.
    """
    table = -2.95                    # the longest header pins under the board touch the table
    wire_z = STANDOFF + 1.6 + 2.5    # centre of the terminal openings
    mouth, cable_r, boot_r = 11.6, 1.9, 2.5
    steel = "#b9bcc2"

    def tube(points, radius, tangents=()):
        path = bd.Line(*points) if len(points) == 2 else bd.Spline(*points, tangents=tangents)
        return bd.sweep(bd.Plane(path @ 0, z_dir=path % 0) * bd.Circle(radius), path=path)

    def along(start, direction, *sections):
        """Coaxial cylinders (radius, from, to) on an axis lying on the table."""
        axis = bd.Plane(start, z_dir=direction)
        return [axis * bd.Pos(0, 0, a) * bd.Cylinder(
            q, b - a, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)) for q, a, b in sections]

    # Breakout, where the three leads leave the jacket
    split, out = bd.Vector(-10, 36, table + boot_r), bd.Vector(-0.55, 0.835, 0).normalized()
    parts = []
    for name, x, color, side in (("lead_F+", 2.716, "#c8201e", 1), ("lead_RTD+", -0.784, "#c8201e", 0),
                                 ("lead_RTD-", -4.269, "#f1f0ea", -1)):
        end = split + bd.Vector(0.835, 0.55, 0) * (1.35 * side) + out * 1.0
        parts += [
            part(tube([(x, 9.4, wire_z), (x, mouth + 0.6, wire_z)], 0.45), name + "_conductor", TIN),
            part(tube([(x, mouth, wire_z), (x, mouth + 4.5, wire_z), end], 0.7,
                      tangents=[(0, 1, 0), tuple(out)]), name, color),
        ]
    parts.append(part(along(split, out, (boot_r, 0, 9))[0], "breakout_sleeve", BLACK))

    # Jacketed cable in loose bends, then the probe
    z = table + cable_r
    start = split + out * 7
    probe, aim = bd.Vector(-51, -24, z), bd.Vector(0.3, -0.954, 0).normalized()
    bends = [(-27, 49), (-43, 47.5), (-55.5, 40.5), (-55, 29.5), (-43, 24.5), (-31, 19), (-30, 8),
             (-41, 1), (-52, -6)]
    # A point just inside each end sets its direction; end tangents make this spline loop.
    ends = [(p.X, p.Y, z) for p in (start, start + out * 4, probe - aim * 5, probe)]
    parts.append(part(tube([*ends[:2], *[(x, y, z) for x, y in bends], *ends[2:]], cable_r), "cable", "#c4c6c4"))
    base = bd.Vector(probe.X, probe.Y, table + boot_r)
    parts.append(part(along(base, aim, (boot_r, -4, 7))[0], "strain_relief", BLACK))
    tip = along(base, aim, (2.4, 5, 40))[0]
    tip = bd.fillet(tip.edges().sort_by(bd.Axis(tuple(base), tuple(aim)))[-1], 1.2)
    for at in (9.5, 12):             # crimp rings
        outer, inner = along(base, aim, (3, at, at + 0.8), (2.15, at, at + 0.8))
        tip -= outer - inner
    parts.append(part(tip, "probe_steel", steel))
    # Drawn frame -> footprint frame, as for the breakout.
    return bd.Rot(0, 0, 90) * bd.Compound(label="pt100_3wire", children=parts)


# ---------------------------------------------------------------- Miniware MHP30 (Clicker)
def rounded(w, d, radius, z0, z1, y=0.0):
    """A block with rounded vertical edges, centred on x = 0."""
    return bd.extrude(bd.Pos(0, y) * bd.RectangleRounded(w, d, radius), z1 - z0).moved(bd.Pos(0, 0, z0))


def mhp30_body():
    """Controller 43 x 35 x 31 mm with the hot plate on top, 52 mm in all (manual, section 2.2).

    The display faces -Y, the A and B buttons and the USB-C port +Y. Details follow photos; the
    greys are lighter than the real black case so that it reads on the docs' dark background.
    """
    case, steel, white, face = "#56565b", "#d3d6da", "#f1f1ee", 17.5
    side = bd.Plane.YZ

    def wedge(points):
        return bd.extrude(side * bd.make_face(bd.Polyline(*points, close=True)), 30, both=True)

    # The case is split by a sloping vent, 2.2 mm high, that rises towards the back
    low, high, gap = 15.0, 19.5, 2.2
    lower = rounded(35, 43, 4, 0, 31, -4) & wedge(
        [(-25.5, 0), (-25.5, 7), (-18.2, 16.8), (-face, 16.8), (-face, low), (face, high), (face, 0)])
    upper = rounded(35, 35, 4, 0, 31) & wedge([(-face, low + gap), (face, high + gap), (face, 40), (-face, 40)])
    upper -= rounded(29.6, 29.6, 2.5, 28, 32)
    vent = rounded(33.4, 33.4, 3.4, 0, 31) & wedge([(-face, low), (face, high), (face, high + gap), (-face, low + gap)])
    # The lab removes the grille at the back: an open slot between two posts, dark inside
    behind = bd.Pos(0, 13.8 + 10, 20) * bd.Box(60, 20, 40)
    opening = bd.Pos(0, 8 + 10, 20) * bd.Box(27, 20, 40)
    posts, lining = (vent & behind) - opening, vent & (bd.Pos(0, 7.5, 20) * bd.Box(27, 1, 40))
    vent = vent - behind - opening - lining
    tilt = bd.Rot(7.33, 0, 0)
    slots = []
    for i in range(6):
        for row in (0.7, 1.5):
            a = -11 + 4.4 * i + (0.9 if row > 1 else -0.9)
            z = low + (a + face) / 35 * (high - low) + row
            slots += [bd.Pos(sx * 16.7, a, z) * tilt * bd.Box(0.1, 3, 0.45) for sx in (-1, 1)]

    front = bd.Plane((0, -21.85, 11.9), x_dir=(1, 0, 0), z_dir=(0, -0.802, 0.597))
    flat = bd.Plane((0, -face, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    back = bd.Plane((0, face, 0), x_dir=(-1, 0, 0), z_dir=(0, 1, 0))

    def on(plane, sketch, height=FILM, lift=0.0):
        return plane * bd.Pos(0, 0, lift) * bd.extrude(sketch, height)

    glass = bd.RectangleRounded(32, 9.6, 1.2)
    lit = text("100", 0.6, 0, 4.6) + text("°C", 6.6, 0.7, 2.4) + text("M1 20V", 11.2, 1.2, 1.3) + text("03:26", 11.2, -1.2, 1.3)
    logo = [rect(-13.6 + 1.5 * i, -0.45, -12.5 + 1.5 * i, 0.45) for i in range(3)]
    warn = bd.Pos(-11, 20.6) * (bd.RegularPolygon(2.6, 3, rotation=90) - bd.RegularPolygon(1.9, 3, rotation=90))
    pill = bd.SlotOverall(7.8, 3)
    port = bd.SlotOverall(9, 3.2)
    parts = [
        part(lower, "controller_base", case), part(upper, "controller_top", case),
        part(vent, "vent", steel), part(posts, "vent_posts", case), part(lining, "vent_inside", BLACK),
        part(bd.Compound(slots), "vent_slots", BLACK),
        part(on(front, glass, 0.15), "display_glass", "#0b0c0f"),
        part(on(front, lit, lift=0.15), "display_text", "#9fdcff"),
        part(on(front, bd.Sketch() + logo, lift=0.15), "logo", white),
        part(bd.Compound([on(flat, text("MHP30", 8.6, 20.2, 2.9)), on(flat, warn)]), "front_print", white),
        part(bd.Compound([on(back, bd.Pos(x, 10) * pill, 0.8) for x in (-9.5, 9.5)]), "buttons", "#7b7b82"),
        part(bd.Compound([on(back, text(s, x, 13.9, 2.0)) for s, x in (("B", -9.5), ("A", 9.5))]), "back_print", white),
        part(on(back, bd.Pos(0, 6) * (port - bd.SlotOverall(8.3, 2.5)), 0.12), "usb_c_rim", steel),
        part(on(back, bd.Pos(0, 6) * bd.SlotOverall(8.3, 2.5), 0.06), "usb_c", BLACK),
    ]

    # Hot plate: steel tray and brackets carrying the reflector and the black plate
    truss = bd.make_face(bd.Polyline((-9.6, 31.8), (-9.6, 33), (-3.2, 41.8), (3.2, 41.8), (9.6, 33), (9.6, 31.8), (6, 31.8),
                                     (2.2, 38), (-2.2, 38), (-6, 31.8), close=True))
    leg = bd.extrude(bd.Plane.XZ * truss, 0.4, both=True)
    frame = [bd.Rot(0, 0, 90 * i) * bd.Pos(0, 9, 0) * leg for i in range(4)]
    frame += [bd.Pos(x, y, 36.8) * bd.Box(1, 1, 10) for x in (-10.2, 10.2) for y in (-10.2, 10.2)]
    pan = bd.loft([bd.Pos(0, 0, 41.6) * bd.RectangleRounded(23.5, 23.5, 2), bd.Pos(0, 0, 45) * bd.RectangleRounded(30, 30, 2)])
    plate = rounded(31, 31, 1.5, 48.2, 52)
    plate = bd.fillet(plate.faces().sort_by(bd.Axis.Z)[-1].edges(), 0.5)
    parts += [
        part(rounded(28.6, 28.6, 2.2, 28, 31.8), "tray", steel), part(bd.Compound(frame), "bracket", steel),
        part(bd.Pos(0, 0, 32.5) * bd.Cylinder(7, 1.4), "insulator", "#e9e6dc"),
        part(pan, "reflector", steel), part(rounded(30, 30, 2, 45, 48.2), "reflector_rim", steel),
        part(plate, "hot_plate", "#66666c"),
    ]
    return bd.Compound(label="mhp30", children=parts)


@model
def mhp30():
    """The hotplate beside the Clicker, its buttons wired to J101 (A, GND, B), on USB-C power.

    Drawn looking down on the board from pin 1 of J101, with +Y pointing off the board's nearest edge. The
    wires enter through the middle of the open vent; how they are fixed inside is not drawn.
    """
    table, x0, back = -2.95, -45.0, -8.0
    vent_z = table + 20.6
    unit = mhp30_body().moved(bd.Pos(x0, back - 17.5, table))
    plug = bd.Pos(2.54, 0, STANDOFF) * bd.Box(7.62, 2.54, 14, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    wires = []
    for i, (name, color) in enumerate((("A", "#e8b51e"), ("GND", "#6a6d72"), ("B", "#2f7fd6"))):
        x, end, k = 2.54 * i, x0 + 2.2 - 2.2 * i, 1.5 * i
        path = bd.Spline((x, 0, 15.5), (x, 0.3, 19.5), (x - 1.5, 5 + k * 0.5, 26), (x - 10, 13 + k, 28.5),
                         (-22 - k * 0.4, 16 + k, 25), (-34 - k * 0.6, 13 + k, 22.5),
                         (end + 1, 4 + k * 0.6, 19), (end, back + 2, vent_z + 0.3), (end, back - 7, vent_z - 0.9))
        wires.append(part(bd.sweep(bd.Plane(path @ 0, z_dir=path % 0) * bd.Circle(0.65), path=path), "wire_" + name, color))

    # USB-C power cable, cut off behind the hotplate
    port = bd.Plane((x0, back, table + 6), x_dir=(-1, 0, 0), z_dir=(0, 1, 0))
    shell = port * bd.extrude(bd.SlotOverall(8.2, 2.4), 1.5)
    body = bd.extrude(bd.RectangleRounded(12, 6.4, 2.6), 17)
    body = port * bd.Pos(0, 0, 1.2) * bd.fillet(body.edges().group_by(bd.Axis.Z)[-1], 1)
    relief = port * bd.Pos(0, 0, 18.2 + 4) * bd.Cone(2.8, 2.2, 8)
    y, z, lie = back + 25, table + 6, table + 1.9
    path = bd.Spline((x0, y, z), (x0, y + 3, z - 0.2), (x0 - 2, y + 11, lie + 1.6), (x0 - 9, y + 19, lie),
                     (x0 - 22, y + 23, lie), (x0 - 36, y + 20, lie), (x0 - 48, y + 20, lie))
    cable = bd.sweep(bd.Plane(path @ 0, z_dir=path % 0) * bd.Circle(1.9), path=path)
    usb = [part(shell, "usb_shell", TIN), part(body, "usb_plug", "#e4e5e8"),
           part(relief, "usb_relief", "#cfd1d6"), part(cable, "usb_cable", "#e4e5e8")]
    # Drawn frame -> frame of the header footprint, whose pins run along -Y.
    return bd.Rot(0, 0, -90) * bd.Compound(
        label="mhp30_wired", children=[unit, part(plug, "plug", BLACK), *wires, *usb])


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    d1_mini().export(str(OUT / "Wemos_D1_mini.step"))
    max31865().export(str(OUT / "Adafruit_MAX31865.step"))
    pt100().export(str(OUT / "Pt100_3wire.step"))
    mhp30().export(str(OUT / "MHP30.step"))
