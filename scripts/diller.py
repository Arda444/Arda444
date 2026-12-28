"""Arda444 profilindeki dil grafiğini GitHub'ın ölçtüğü baytlarla yenile."""

import json
import math
import subprocess
from collections import Counter
from html import escape
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
OWNER = "Arda444"
QUERY = """
query($login: String!, $endCursor: String) {
  user(login: $login) {
    repositories(first: 50, after: $endCursor, ownerAffiliations: [OWNER],
                 visibility: PUBLIC, isFork: false, orderBy: {field: NAME, direction: ASC}) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        name owner { login } visibility isFork
        languages(first: 100) {
          totalSize
          edges { size node { name } }
        }
      }
    }
  }
}
"""


def fetch_pages():
    output = subprocess.check_output([
        "gh", "api", "graphql", "--paginate", "--slurp",
        "-f", f"query={QUERY}", "-f", f"login={OWNER}",
    ])
    return json.loads(output)


def measure(pages):
    """Eksik bir yanıtta yayımdaki grafiği değiştirme."""
    totals = Counter()
    seen = set()
    count = 0
    for page in pages:
        if page.get("errors"):
            raise ValueError("GitHub dil verileri alınamadı.")
        repos = page["data"]["user"]["repositories"]
        for repo in repos["nodes"]:
            name = repo["name"].casefold()
            seen.add(name)
            if (repo["visibility"] != "PUBLIC" or repo["isFork"]
                    or repo["owner"]["login"].casefold() != OWNER.casefold()
                    or name == OWNER.casefold()):
                continue
            languages = repo["languages"]
            if not languages["totalSize"]:
                continue
            sizes = {item["node"]["name"]: item["size"] for item in languages["edges"]}
            if sum(sizes.values()) != languages["totalSize"] or min(sizes.values()) < 0:
                raise ValueError("Eksik dil verisi.")
            totals.update(sizes)
            count += 1

    if not count or repos["pageInfo"]["hasNextPage"] or len(seen) != repos["totalCount"]:
        raise ValueError("Açık proje listesi boş veya eksik.")
    return count, sorted(totals.items(), key=lambda item: (-item[1], item[0]))


# Kartların özgün simgeleri. Yeni diller için iki harfli bir simge üretilir.
DEFS = """<linearGradient id="py" x2="0" y2="1"><stop stop-color="#6FBDF5"/><stop offset="1" stop-color="#3378AB"/></linearGradient>
<linearGradient id="kt" x1="0" y1="1" x2=".9" y2="0"><stop stop-color="#FF7142"/><stop offset=".5" stop-color="#D245DD"/><stop offset="1" stop-color="#7847FF"/></linearGradient>
<linearGradient id="cs" x2="0" y2="1"><stop stop-color="#B897FF"/><stop offset="1" stop-color="#7044D3"/></linearGradient>"""

SNAKE = 'M-14-23Q-14-29 0-29Q14-29 14-23V-6Q14-1 9-1H-7Q-17-1-17 9V14H-21Q-29 14-29 0Q-29-13-22-13H0V-16H-14Z'
EYE = '<circle cx="-7" cy="-22" r="2.5" fill="white"/>'
ICONS = {
    "C#": ("#AD8BFF", '<path fill="url(#cs)" d="M0 -31 27 -16V16L0 31-27 16V-16Z"/>'
                      '<text y="10" fill="white">C#</text>'),
    "Kotlin": ("#EE68C4", '<path fill="url(#kt)" d="M-24 -24H24L0 0 24 24H-24Z"/>'),
    "JavaScript": ("#FFD857", '<rect x="-25" y="-25" width="50" height="50" rx="7" fill="#F4DB4F"/>'
                              '<text x="21" y="18" text-anchor="end" fill="#161D25">JS</text>'),
    "PowerShell": ("#62BBFF", '<path fill="#267BCC" d="M-20-22H32L20 22H-32Z"/>'
                              '<path fill="none" stroke="white" stroke-width="5" d="M-12-14 3-2-16 11M1 12H12"/>'),
    "Python": ("#6AE1CE", f'<path fill="url(#py)" d="{SNAKE}"/>{EYE}'
                          f'<g transform="rotate(180)"><path fill="#FFD356" d="{SNAKE}"/>{EYE}</g>'),
    "Batchfile": ("#93A8C4", '<rect x="-27" y="-23" width="54" height="46" rx="7" fill="#32445F" stroke="#90A9C4" stroke-width="2"/>'
                             '<path fill="none" stroke="#F7FCFF" stroke-width="3.5" d="M-24-12H23M-16-5l8 7-8 7M-1 9H13"/>'),
}
PALETTE = ["#FF987D", "#85DB93", "#94A4FF", "#58DEE3", "#F9B85A", "#FF83A3", "#B3D0FF"]


def badge(name, index):
    if name in ICONS:
        return ICONS[name]
    color = PALETTE[index % len(PALETTE)]
    letters = "".join(ch for ch in name if ch.isupper())[:2]
    initials = letters if len(letters) == 2 else name[:2].upper()
    return color, (
        f'<rect x="-27" y="-26" width="54" height="52" rx="12" fill="{color}" fill-opacity=".14" stroke="{color}" stroke-width="2"/>'
        f'<text y="9" fill="{color}" font-size="25">{escape(initials)}</text>'
    )


def percentage(share):
    return "< %0,1" if share < .001 else f"%{100 * share:.1f}".replace(".", ",")


def render(count, sizes):
    total = sum(size for _, size in sizes)
    entries = [(name, size / total) for name, size in sizes if size]
    alt = " · ".join(f"{name} {percentage(share)}" for name, share in entries)
    title = escape(f"{count} açık projede dil dağılımı • {alt}")
    rows = math.ceil(len(entries) / 6)
    height = 230 + 168 * (rows - 1)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1320" height="{height}" viewBox="0 0 1320 {height}" role="img" aria-labelledby="description">',
        f'<title id="description">{title}</title>',
        f'<defs>{DEFS}</defs>',
        f'<rect width="1320" height="{height}" rx="21" fill="#0C1524"/>',
        '<g font-family="Segoe UI, Helvetica Neue, Arial, sans-serif" text-anchor="middle" font-weight="700" font-size="28" stroke-linejoin="round" stroke-linecap="round">',
    ]
    index = 0
    x = 40
    # Dil sayısı arttığında sütunları daraltmadan yeni satır aç.
    for row in range(rows):
        columns = math.ceil((len(entries) - index) / (rows - row))
        width = 1320 / columns
        for col in range(columns):
            name, share = entries[index]
            color, icon = badge(name, index)
            font = min(28, (width - 24) / (.62 * len(name)))
            cx = (col + .5) * width
            parts.append(f'<g transform="translate({cx:g} {row * 168})">')
            if col:
                parts.append(f'<path d="M{-width / 2:g} 42v107" stroke="#27384F" stroke-width="1.7"/>')
            parts.extend([
                f'<g transform="translate(0 54) scale(.97)">{icon}</g>',
                f'<text y="117" font-size="{font:.1f}" font-weight="600" fill="#F4F8FF">{escape(name)}</text>',
                f'<text y="158" fill="{color}">{escape(percentage(share))}</text>',
                '</g>',
            ])
            bar = 1240 * share
            parts.append(f'<rect x="{x:.3f}" y="{height - 39}" width="{bar:.3f}" height="10" fill="{color}"/>')
            x += bar
            index += 1
    parts.append('</g></svg>\n')
    return "\n".join(parts), escape(alt)


def main():
    count, sizes = measure(fetch_pages())
    svg, alt = render(count, sizes)
    ElementTree.fromstring(svg)

    readme = ROOT / "README.md"
    source = readme.read_text(encoding="utf-8")
    start, end = "<!-- diller:baslangic -->", "<!-- diller:bitis -->"
    if source.count(start) != 1 or source.count(end) != 1 or source.index(start) > source.index(end):
        raise ValueError("README içindeki grafik sınırlarını kontrol et.")
    block = (
        f'\n<img src="./assets/diller.svg" width="100%" alt="{alt}">\n\n'
        f'<sub>GitHub’ın {count} açık projemde ölçtüğü kod boyutlarına göre hesaplanır. '
        'Her gün otomatik kontrol edilir.</sub>\n'
    )
    updated = source.split(start)[0] + start + block + end + source.split(end)[1]
    (ROOT / "assets/diller.svg").write_text(svg, encoding="utf-8", newline="\n")
    readme.write_text(updated, encoding="utf-8", newline="\n")
    print(f"{count} açık proje, {len(sizes)} dil. {alt}")


if __name__ == "__main__":
    main()
