"""Colourful illustrations (SVG) drawn in code, so the site needs no internet and no photo files.

* kind_svg(kind)  - one illustration per type of equipment (wheelchair, bed, CPAP ...)
* role_svg(role)  - illustrations for the Donor / Renter / Receiver account types
When a donor uploads a real photo, that photo is used instead of the illustration.
"""
import math

DARK = "#1e293b"
HEART = "M12 21s-7-4.5-9.5-9A5.5 5.5 0 0 1 12 6a5.5 5.5 0 0 1 9.5 6c-2.5 4.5-9.5 9-9.5 9z"


def heart(cx, cy, k, fill):
    return f'<path transform="translate({cx - 12 * k:.1f} {cy - 13 * k:.1f}) scale({k})" d="{HEART}" fill="{fill}"/>'


def wheel(cx, cy, r, color=DARK, rim="#94a3b8", n=8, sw=9):
    spokes = "".join(
        f'<line x1="{cx}" y1="{cy}" x2="{cx + (r - 6) * math.cos(2 * math.pi * i / n):.1f}" '
        f'y2="{cy + (r - 6) * math.sin(2 * math.pi * i / n):.1f}" stroke="{rim}" stroke-width="2.5"/>'
        for i in range(n))
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="{sw}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r - 10}" fill="none" stroke="{rim}" stroke-width="3"/>'
            f'{spokes}<circle cx="{cx}" cy="{cy}" r="9" fill="{color}"/>')


def decor(c):
    return (
        '<circle cx="352" cy="46" r="88" fill="#fff" opacity=".38"/>'
        '<circle cx="30" cy="272" r="74" fill="#fff" opacity=".32"/>'
        f'<g fill="{c}" opacity=".5"><rect x="44" y="40" width="8" height="26" rx="3"/>'
        '<rect x="35" y="49" width="26" height="8" rx="3"/><rect x="333" y="232" width="6" height="20" rx="3"/>'
        '<rect x="326" y="239" width="20" height="6" rx="3"/></g>'
        '<g fill="#fff" opacity=".85"><circle cx="72" cy="122" r="4"/><circle cx="340" cy="122" r="5"/>'
        '<circle cx="306" cy="38" r="3"/><circle cx="92" cy="232" r="3"/></g>')


SHADOW = '<ellipse cx="200" cy="265" rx="125" ry="11" fill="#0f172a" opacity=".13"/>'


# ----------------------------------------------------------------- equipment drawings
def _wheelchair():
    return (
        f'<path d="M108 76H82" stroke="{DARK}" stroke-width="9" stroke-linecap="round"/>'
        '<rect x="106" y="64" width="20" height="104" rx="10" fill="#2563eb"/>'
        '<rect x="120" y="148" width="116" height="18" rx="9" fill="#3b82f6"/>'
        '<rect x="124" y="140" width="108" height="14" rx="7" fill="#60a5fa"/>'
        f'<rect x="116" y="118" width="92" height="10" rx="5" fill="{DARK}"/>'
        f'<path d="M232 168L278 214" stroke="{DARK}" stroke-width="9" stroke-linecap="round"/>'
        f'<rect x="262" y="212" width="48" height="10" rx="5" fill="{DARK}"/>'
        f'<line x1="236" y1="168" x2="236" y2="226" stroke="{DARK}" stroke-width="8" stroke-linecap="round"/>'
        f'<circle cx="236" cy="246" r="18" fill="#cbd5e1" stroke="{DARK}" stroke-width="6"/>'
        '<circle cx="236" cy="246" r="4" fill="#1e293b"/>'
        + wheel(160, 200, 62))


def _ewheelchair():
    return (
        '<rect x="108" y="44" width="30" height="24" rx="11" fill="#a78bfa"/>'
        '<rect x="110" y="62" width="26" height="102" rx="12" fill="#7c3aed"/>'
        '<rect x="122" y="140" width="100" height="28" rx="13" fill="#8b5cf6"/>'
        f'<rect x="146" y="120" width="86" height="12" rx="6" fill="{DARK}"/>'
        f'<line x1="224" y1="120" x2="224" y2="102" stroke="{DARK}" stroke-width="6" stroke-linecap="round"/>'
        '<circle cx="224" cy="98" r="8" fill="#f43f5e"/>'
        f'<path d="M222 164L268 206" stroke="{DARK}" stroke-width="9" stroke-linecap="round"/>'
        f'<rect x="254" y="204" width="46" height="10" rx="5" fill="{DARK}"/>'
        '<rect x="112" y="170" width="150" height="56" rx="16" fill="#6d28d9"/>'
        '<rect x="112" y="196" width="150" height="30" rx="14" fill="#f43f5e"/>'
        '<path d="M196 200l-14 14h10l-4 10 16-16h-10z" fill="#fff"/>'
        f'<circle cx="148" cy="238" r="26" fill="{DARK}"/><circle cx="148" cy="238" r="11" fill="#cbd5e1"/>'
        f'<circle cx="250" cy="244" r="20" fill="{DARK}"/><circle cx="250" cy="244" r="8" fill="#cbd5e1"/>')


def _bed():
    return (
        '<rect x="80" y="112" width="16" height="126" rx="8" fill="#1d4ed8"/>'
        '<rect x="326" y="168" width="16" height="70" rx="8" fill="#1d4ed8"/>'
        '<rect x="104" y="222" width="10" height="30" rx="5" fill="#64748b"/>'
        '<rect x="306" y="222" width="10" height="30" rx="5" fill="#64748b"/>'
        '<rect x="90" y="212" width="244" height="12" rx="6" fill="#64748b"/>'
        '<rect x="94" y="172" width="236" height="46" rx="14" fill="#fff" stroke="#cbd5e1" stroke-width="3"/>'
        '<rect x="176" y="164" width="154" height="54" rx="16" fill="#38bdf8"/>'
        '<rect x="102" y="152" width="64" height="26" rx="13" fill="#f8fafc" stroke="#cbd5e1" stroke-width="3"/>'
        + heart(252, 192, 1.3, "#fff") +
        '<path d="M130 172V130M160 172V130M130 130H160" stroke="#94a3b8" stroke-width="5" stroke-linecap="round" fill="none"/>'
        f'<circle cx="109" cy="256" r="9" fill="{DARK}"/><circle cx="311" cy="256" r="9" fill="{DARK}"/>')


def _oxygen():
    return (
        '<rect x="130" y="86" width="140" height="150" rx="22" fill="#fff" stroke="#cbd5e1" stroke-width="4"/>'
        '<path d="M162 86V72h76v14" stroke="#334155" stroke-width="8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
        '<rect x="146" y="104" width="108" height="50" rx="10" fill="#0f766e"/>'
        '<text x="200" y="138" text-anchor="middle" font-family="Arial, sans-serif" font-size="26" font-weight="700" fill="#fff">5.0 L</text>'
        '<circle cx="200" cy="192" r="23" fill="#fb923c" stroke="#fff" stroke-width="5"/>'
        '<line x1="200" y1="192" x2="212" y2="178" stroke="#fff" stroke-width="5" stroke-linecap="round"/>'
        '<circle cx="244" cy="176" r="5" fill="#22c55e"/>'
        '<rect x="266" y="196" width="26" height="14" rx="5" fill="#94a3b8"/>'
        '<path d="M292 203C340 203 348 238 312 252C290 260 300 232 330 236" stroke="#38bdf8" stroke-width="6" fill="none" stroke-linecap="round"/>'
        f'<circle cx="158" cy="250" r="12" fill="{DARK}"/><circle cx="242" cy="250" r="12" fill="{DARK}"/>')


def _walker():
    return (
        '<path d="M150 120V242M250 120V242" stroke="#64748b" stroke-width="7" stroke-linecap="round"/>'
        '<path d="M120 100H280" stroke="#94a3b8" stroke-width="11" stroke-linecap="round"/>'
        '<path d="M120 100V246M280 100V246" stroke="#94a3b8" stroke-width="11" stroke-linecap="round"/>'
        '<path d="M120 176H280" stroke="#94a3b8" stroke-width="9" stroke-linecap="round"/>'
        '<rect x="92" y="88" width="48" height="22" rx="11" fill="#facc15"/>'
        '<rect x="260" y="88" width="48" height="22" rx="11" fill="#facc15"/>'
        '<circle cx="120" cy="254" r="12" fill="#bef264" stroke="#84cc16" stroke-width="3"/>'
        '<circle cx="280" cy="254" r="12" fill="#bef264" stroke="#84cc16" stroke-width="3"/>'
        '<circle cx="150" cy="244" r="8" fill="#bef264" stroke="#84cc16" stroke-width="3"/>'
        '<circle cx="250" cy="244" r="8" fill="#bef264" stroke="#84cc16" stroke-width="3"/>')


def _crutch():
    return (
        '<path d="M110 72Q142 46 174 74" stroke="#f97316" stroke-width="18" fill="none" stroke-linecap="round"/>'
        '<path d="M142 70L170 250" stroke="#14b8a6" stroke-width="12" stroke-linecap="round"/>'
        '<path d="M146 150H188" stroke="#f97316" stroke-width="13" stroke-linecap="round"/>'
        f'<circle cx="171" cy="256" r="10" fill="{DARK}"/>')


def _crutches():
    return f'<g transform="translate(-4 0)">{_crutch()}</g><g transform="translate(364 0) scale(-1 1)">{_crutch()}</g>'


def _nebulizer():
    return (
        '<rect x="104" y="150" width="156" height="98" rx="18" fill="#3b82f6"/>'
        '<rect x="104" y="150" width="156" height="32" rx="16" fill="#60a5fa"/>'
        '<circle cx="138" cy="216" r="14" fill="#fff"/><circle cx="138" cy="216" r="6" fill="#22c55e"/>'
        '<g stroke="#bfdbfe" stroke-width="5" stroke-linecap="round"><line x1="190" y1="200" x2="236" y2="200"/>'
        '<line x1="190" y1="216" x2="236" y2="216"/><line x1="190" y1="232" x2="236" y2="232"/></g>'
        '<path d="M260 196C306 196 300 168 306 156" stroke="#0ea5e9" stroke-width="7" fill="none" stroke-linecap="round"/>'
        '<rect x="292" y="124" width="30" height="36" rx="8" fill="#e2e8f0" stroke="#94a3b8" stroke-width="3"/>'
        '<rect x="292" y="140" width="30" height="20" rx="6" fill="#7dd3fc"/>'
        '<ellipse cx="346" cy="134" rx="27" ry="34" transform="rotate(18 346 134)" fill="#bae6fd" stroke="#38bdf8" stroke-width="4"/>'
        '<circle cx="334" cy="140" r="8" fill="#fff"/>'
        '<path d="M332 104Q320 84 340 76" stroke="#38bdf8" stroke-width="3" fill="none"/>')


def _bp():
    return (
        '<g transform="translate(0 34)">'
        '<rect x="62" y="150" width="140" height="72" rx="22" fill="#f87171"/>'
        '<g stroke="#fecaca" stroke-width="4" stroke-linecap="round"><line x1="86" y1="150" x2="86" y2="222"/>'
        '<line x1="110" y1="150" x2="110" y2="222"/></g>'
        '<path d="M202 186H216" stroke="#475569" stroke-width="6" stroke-linecap="round"/>'
        '<rect x="214" y="96" width="116" height="126" rx="18" fill="#fff" stroke="#e2e8f0" stroke-width="4"/>'
        '<rect x="228" y="110" width="88" height="56" rx="8" fill="#0f172a"/>'
        '<text x="272" y="142" text-anchor="middle" font-family="Arial, sans-serif" font-size="28" font-weight="700" fill="#4ade80">120</text>'
        '<text x="272" y="160" text-anchor="middle" font-family="Arial, sans-serif" font-size="13" fill="#fda4af">80 · 72 bpm</text>'
        '<circle cx="272" cy="196" r="13" fill="#ef4444"/><circle cx="272" cy="196" r="5" fill="#fff"/></g>')


def _gluco():
    return (
        '<g transform="translate(0 22)">'
        '<rect x="148" y="72" width="104" height="170" rx="22" fill="#2563eb"/>'
        '<rect x="164" y="90" width="72" height="50" rx="8" fill="#dbeafe"/>'
        '<text x="200" y="104" text-anchor="middle" font-family="Arial, sans-serif" font-size="9" fill="#1e3a8a">mg/dL</text>'
        '<text x="200" y="132" text-anchor="middle" font-family="Arial, sans-serif" font-size="30" font-weight="700" fill="#1e3a8a">98</text>'
        '<circle cx="200" cy="180" r="15" fill="#93c5fd"/>'
        '<circle cx="172" cy="212" r="8" fill="#1e40af"/><circle cx="228" cy="212" r="8" fill="#1e40af"/>'
        '<rect x="182" y="58" width="36" height="16" rx="4" fill="#1e293b"/>'
        '<rect x="188" y="18" width="24" height="46" rx="4" fill="#fff" stroke="#e2e8f0" stroke-width="2"/>'
        '<path d="M200 22q-9 12 0 20q9-8 0-20z" fill="#ef4444"/>'
        '<rect x="276" y="146" width="24" height="96" rx="12" fill="#f59e0b"/>'
        '<rect x="276" y="132" width="24" height="20" rx="7" fill="#fcd34d"/></g>')


def _shower():
    drops = "".join(f'<path d="M{x} {y}q-7 10 0 16q7-6 0-16z" fill="#38bdf8" opacity=".7"/>'
                    for x, y in ((300, 44), (326, 74), (286, 86)))
    holes = "".join(f'<circle cx="{138 + i * 22}" cy="161" r="3.5" fill="#dbeafe"/>' for i in range(8))
    return (
        drops +
        '<rect x="124" y="58" width="10" height="100" rx="5" fill="#e2e8f0"/>'
        '<rect x="266" y="58" width="10" height="100" rx="5" fill="#e2e8f0"/>'
        '<rect x="120" y="66" width="160" height="15" rx="7" fill="#3b82f6"/>'
        '<rect x="120" y="90" width="160" height="15" rx="7" fill="#3b82f6"/>'
        '<rect x="120" y="114" width="160" height="15" rx="7" fill="#3b82f6"/>'
        '<rect x="112" y="148" width="176" height="24" rx="12" fill="#2563eb"/>' + holes +
        '<rect x="122" y="172" width="12" height="86" rx="6" fill="#e2e8f0"/>'
        '<rect x="266" y="172" width="12" height="86" rx="6" fill="#e2e8f0"/>'
        '<rect x="126" y="216" width="148" height="8" rx="4" fill="#cbd5e1"/>'
        f'<rect x="116" y="252" width="26" height="11" rx="5" fill="{DARK}"/>'
        f'<rect x="258" y="252" width="26" height="11" rx="5" fill="{DARK}"/>')


def _mattress():
    tubes = "".join(
        f'<rect x="{92 + i * 26}" y="138" width="22" height="104" rx="11" fill="{"#14b8a6" if i % 2 == 0 else "#5eead4"}"/>'
        for i in range(8))
    return (
        tubes +
        '<rect x="84" y="230" width="240" height="16" rx="8" fill="#0f766e"/>'
        '<path d="M324 214H340" stroke="#475569" stroke-width="7" stroke-linecap="round"/>'
        '<rect x="338" y="186" width="44" height="60" rx="11" fill="#334155"/>'
        '<circle cx="360" cy="208" r="9" fill="#5eead4"/><rect x="348" y="228" width="24" height="6" rx="3" fill="#94a3b8"/>'
        + heart(150, 110, 1.4, "#fb7185") + heart(190, 96, 1.0, "#fda4af"))


def _cpap():
    return (
        '<g transform="translate(0 26)">'
        '<rect x="136" y="92" width="92" height="42" rx="13" fill="#c4b5fd" stroke="#8b5cf6" stroke-width="3"/>'
        '<rect x="141" y="112" width="82" height="18" rx="6" fill="#7dd3fc"/>'
        '<rect x="116" y="130" width="156" height="90" rx="18" fill="#fff" stroke="#e9d5ff" stroke-width="4"/>'
        '<rect x="134" y="152" width="62" height="36" rx="7" fill="#312e81"/>'
        '<text x="165" y="178" text-anchor="middle" font-family="Arial, sans-serif" font-size="20" font-weight="700" fill="#fff">7.5</text>'
        '<circle cx="236" cy="170" r="15" fill="#8b5cf6"/><circle cx="236" cy="170" r="5" fill="#ede9fe"/>'
        '<path d="M272 168C336 168 318 96 346 76" stroke="#a78bfa" stroke-width="11" fill="none" stroke-linecap="round"/>'
        '<path d="M272 168C336 168 318 96 346 76" stroke="#fff" stroke-width="3" fill="none" stroke-dasharray="2 7" stroke-linecap="round"/>'
        '<ellipse cx="350" cy="66" rx="30" ry="22" fill="#ddd6fe" stroke="#8b5cf6" stroke-width="4"/>'
        '<path d="M322 60Q300 56 296 40M378 60Q392 50 390 34" stroke="#8b5cf6" stroke-width="4" fill="none" stroke-linecap="round"/></g>')


def _firstaid():
    return (
        '<g transform="translate(0 22)">'
        '<path d="M160 112V92h80v20" stroke="#b91c1c" stroke-width="12" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
        '<rect x="100" y="110" width="200" height="132" rx="24" fill="#ef4444"/>'
        '<rect x="100" y="110" width="200" height="38" rx="24" fill="#f87171"/>'
        '<rect x="186" y="138" width="28" height="72" rx="6" fill="#fff"/><rect x="164" y="160" width="72" height="28" rx="6" fill="#fff"/></g>')


# kind -> (background 1, background 2, accent for decorations, drawing)
KINDS = {
    "wheelchair":  ("#c9f7ee", "#a5e4fb", "#0d9488", _wheelchair),
    "ewheelchair": ("#e0e7ff", "#fbcfe8", "#7c3aed", _ewheelchair),
    "bed":         ("#dbeafe", "#bae6fd", "#2563eb", _bed),
    "oxygen":      ("#fef3c7", "#fed7aa", "#ea580c", _oxygen),
    "walker":      ("#ede9fe", "#ddd6fe", "#7c3aed", _walker),
    "crutches":    ("#fce7f3", "#fbcfe8", "#db2777", _crutches),
    "nebulizer":   ("#dcfce7", "#a7f3d0", "#059669", _nebulizer),
    "bp":          ("#ffe4e6", "#fecdd3", "#e11d48", _bp),
    "glucometer":  ("#fef9c3", "#fde68a", "#d97706", _gluco),
    "shower":      ("#cffafe", "#a5f3fc", "#0891b2", _shower),
    "mattress":    ("#e0f2fe", "#c7d2fe", "#4f46e5", _mattress),
    "cpap":        ("#f3e8ff", "#e9d5ff", "#9333ea", _cpap),
    "firstaid":    ("#f1f5f9", "#e2e8f0", "#ef4444", _firstaid),
}

CATEGORY_DEFAULT_KIND = {
    "wheelchair": "wheelchair", "walker": "walker", "bed": "bed", "respiratory": "oxygen",
    "monitor": "bp", "bathroom": "shower", "other": "firstaid",
}

# checked in this order against the equipment name
NAME_RULES = [
    ("electric", "ewheelchair"), ("power", "ewheelchair"), ("wheelchair", "wheelchair"),
    ("mattress", "mattress"), ("air bed", "mattress"), ("bed", "bed"),
    ("cpap", "cpap"), ("oxygen", "oxygen"), ("nebuli", "nebulizer"),
    ("walker", "walker"), ("crutch", "crutches"),
    ("glucometer", "glucometer"), ("glucose", "glucometer"), ("sugar", "glucometer"),
    ("blood pressure", "bp"), ("bp", "bp"),
    ("shower", "shower"), ("commode", "shower"), ("bath", "shower"),
]


def kind_for(name, category):
    low = (name or "").lower()
    for word, kind in NAME_RULES:
        if word in low:
            return kind
    return CATEGORY_DEFAULT_KIND.get(category, "firstaid")


def kind_svg(kind):
    if kind not in KINDS:
        kind = "firstaid"
    c1, c2, accent, draw = KINDS[kind]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" role="img">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/>'
        f'<stop offset="1" stop-color="{c2}"/></linearGradient></defs>'
        '<rect width="400" height="300" fill="url(#g)"/>'
        f'{decor(accent)}{SHADOW}{draw()}</svg>')


def category_svg(slug):
    return kind_svg(CATEGORY_DEFAULT_KIND.get(slug, "firstaid"))


# ----------------------------------------------------------------- account-type illustrations
def _donor():
    return (
        '<rect x="124" y="156" width="152" height="100" rx="12" fill="#ef4444"/>'
        '<rect x="112" y="128" width="176" height="36" rx="10" fill="#f87171"/>'
        '<rect x="186" y="128" width="28" height="128" fill="#fde047"/>'
        '<ellipse cx="166" cy="116" rx="30" ry="17" transform="rotate(-18 166 116)" fill="#fde047" stroke="#facc15" stroke-width="3"/>'
        '<ellipse cx="234" cy="116" rx="30" ry="17" transform="rotate(18 234 116)" fill="#fde047" stroke="#facc15" stroke-width="3"/>'
        '<circle cx="200" cy="122" r="11" fill="#facc15"/>'
        + heart(200, 62, 2.6, "#fff") + heart(122, 90, 1.2, "#fff") + heart(284, 84, 1.0, "#fff"))


def _renter():
    cells = ""
    for r in range(3):
        for c in range(4):
            x, y = 128 + c * 36, 138 + r * 34
            hot = (r, c) == (1, 2)
            cells += (f'<rect x="{x}" y="{y}" width="28" height="26" rx="7" '
                      f'fill="{"#6366f1" if hot else "#e0e7ff"}"/>')
    return (
        '<rect x="104" y="78" width="192" height="170" rx="20" fill="#fff"/>'
        '<path d="M104 98a20 20 0 0 1 20-20h152a20 20 0 0 1 20 20v26H104z" fill="#6366f1"/>'
        '<rect x="144" y="64" width="12" height="30" rx="6" fill="#312e81"/><rect x="244" y="64" width="12" height="30" rx="6" fill="#312e81"/>'
        + cells +
        '<circle cx="272" cy="226" r="30" fill="#22c55e" stroke="#fff" stroke-width="6"/>'
        '<path d="M258 227l10 10 18-20" stroke="#fff" stroke-width="7" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')


def _receiver():
    return (
        '<rect x="118" y="148" width="164" height="104" rx="10" fill="#fff"/>'
        '<path d="M92 156L200 70l108 86" fill="#10b981" stroke="#059669" stroke-width="6" stroke-linejoin="round"/>'
        '<rect x="180" y="192" width="40" height="60" rx="7" fill="#34d399"/>'
        '<rect x="132" y="168" width="36" height="34" rx="7" fill="#d1fae5"/><rect x="232" y="168" width="36" height="34" rx="7" fill="#d1fae5"/>'
        + heart(150, 186, 1.0, "#f43f5e") + heart(250, 186, 1.0, "#f43f5e") + heart(200, 122, 1.9, "#fff"))


ROLE_ART = {
    "donor":    ("#fecaca", "#fdba74", "#ef4444", _donor),
    "renter":   ("#c7d2fe", "#a5b4fc", "#4f46e5", _renter),
    "receiver": ("#bbf7d0", "#99f6e4", "#059669", _receiver),
}


def role_svg(role):
    c1, c2, accent, draw = ROLE_ART.get(role, ROLE_ART["donor"])
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" role="img">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/>'
        f'<stop offset="1" stop-color="{c2}"/></linearGradient></defs>'
        '<rect width="400" height="300" fill="url(#g)"/>'
        f'{decor(accent)}{SHADOW}{draw()}</svg>')