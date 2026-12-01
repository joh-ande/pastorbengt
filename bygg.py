"""Bygger Pastor Bengts sajt av det roboten skickat hit.

Roboten skriver bara i innehall/ (se README.md). Det här skriptet gör om det till färdiga
HTML-sidor i _site/. Bara Pythons standardbibliotek, så att det går att köra var som helst:

    python3 bygg.py            bygger till _site/
    python3 -m http.server -d _site   och öppna http://localhost:8000
"""

import json
import re
import shutil
import sys
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

ROT = Path(__file__).parent
INNEHÅLL = ROT / "innehall"
UT = ROT / "_site"
TZ = ZoneInfo("Europe/Stockholm")
# Med en egen domän (filen CNAME) ligger sajten i roten, annars under /pastorbengt/ på GitHub Pages.
DOMÄN = (ROT / "CNAME").read_text().strip() if (ROT / "CNAME").exists() else ""
ADRESS = f"https://{DOMÄN}/" if DOMÄN else "https://joh-ande.github.io/pastorbengt/"
BAS = "/" if DOMÄN else "/pastorbengt/"  # för 404-sidan, som kan visas var som helst
MÅNADER = ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti",
           "september", "oktober", "november", "december"]

LOGGA = (
    '<svg aria-hidden="true" width="56" height="56" viewBox="0 0 56 56" fill="none" stroke="#8E2A1E" '
    'stroke-width="1.5"><circle cx="28" cy="30" r="16"/><path d="M12 30h32M28 14v-8M22 9l6-3 6 3"/>'
    '<path d="M16 36c4 6 20 6 24 0"/></svg>'
)


# --- Läsa innehållet


def läs_md(väg: Path) -> dict:
    """Ett kapitel eller inlägg: '# Titel', tom rad, '*2026-12-01 17:01*', tom rad, text."""
    rader = väg.read_text().split("\n")
    titel = rader[0].removeprefix("# ").strip()
    tid = rader[2].strip("* ").strip() if len(rader) > 2 else ""
    text = "\n".join(rader[4:]).strip()
    return {"titel": titel, "tid": tid, "text": text, "namn": väg.stem}


def läs_allt() -> dict:
    try:
        bengt = json.loads((INNEHÅLL / "bengt.json").read_text())
    except FileNotFoundError:
        bengt = {}
    kapitel = [läs_md(p) for p in sorted((INNEHÅLL / "skrift").glob("*.md"))]
    for k in kapitel:
        k["nr"] = int(k["namn"])
    inlägg = [läs_md(p) for p in sorted((INNEHÅLL / "inlagg").glob("*.md"))]
    drömmar = [läs_md(p) for p in sorted((INNEHÅLL / "drommar").glob("*.md"))]
    predikningar = [läs_md(p) for p in sorted((INNEHÅLL / "predikningar").glob("*.md"))]
    for p in predikningar:
        ljud = INNEHÅLL / "predikningar" / f"{p['namn']}.mp3"
        p["ljud"] = ljud.stat().st_size if ljud.exists() else 0  # bytes, för poddflödet
    bilder = sorted(p.stem for p in (INNEHÅLL / "bilder").glob("*.jpg"))
    return {
        "namn": bengt.get("namn", "Bengt"),
        "dag": int(bengt.get("dag", 1)),
        "uppdaterad": bengt.get("uppdaterad"),
        "tro": bengt.get("tro", []),
        "historik": bengt.get("historik", []),
        "kapitel": kapitel,
        "inlägg": inlägg,
        "drömmar": drömmar,
        "predikningar": predikningar,
        "högtider": bengt.get("högtider", []),
        "bilder": bilder,
    }


# --- Små hjälpare


def tid(text: str) -> datetime | None:
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    except ValueError:
        try:
            return datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=TZ)
        except ValueError:
            return None


def dag_text(d: datetime) -> str:
    return f"{d.day} {MÅNADER[d.month - 1]}"


def tid_text(d: datetime | None) -> str:
    """Bara datumet; roboten publicerar inga klockslag."""
    if d is None:
        return ""
    return dag_text(d) + (f" {d.year}" if d.year != datetime.now(TZ).year else "")


def romersk(n: int) -> str:
    värden = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
              (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    ut = ""
    for v, s in värden:
        while n >= v:
            ut += s
            n -= v
    return ut


def stycken(text: str) -> list[str]:
    return [" ".join(s.split()) for s in re.split(r"\n\s*\n", text) if s.strip()]


def inline(text: str) -> str:
    """Escapad text med *kursiv* och **fet** som i markdown."""
    t = escape(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)


def brödtext(text: str, verser: bool = False) -> str:
    """Stycken; första med anfang. I skriften numreras övriga stycken som verser."""
    ut = []
    for i, s in enumerate(stycken(text)):
        if i == 0:
            ut.append(f'<p class="anfang">{inline(s)}</p>')
        elif verser:
            ut.append(f'<p><span class="vers-nr">{i + 1}</span> {inline(s)}</p>')
        else:
            ut.append(f"<p>{inline(s)}</p>")
    return "\n".join(ut)


def procent(n) -> int:
    try:
        return max(0, min(100, int(n)))
    except (TypeError, ValueError):
        return 0


def altarbild(data: dict, rot: str, dag: str | None = None) -> str:
    """Bilden av altaret en viss dag (eller den senaste), som en figur."""
    namn = dag if dag in data["bilder"] else (None if dag else (data["bilder"][-1] if data["bilder"] else None))
    if not namn:
        return ""
    return f"""<figure class="altarbild">
<img src="{rot}bilder/{namn}.jpg" alt="Bengts altare {tid_text(tid(namn))}: det han tittar på en gång i kvarten" loading="lazy">
<figcaption>Altaret {tid_text(tid(namn))}</figcaption>
</figure>"""


def nästa_gång(datum: str, i_dag: datetime) -> tuple[int, datetime] | None:
    """Antal dagar till högtiden (0 = i dag) och datumet. datum är 'MM-DD'."""
    try:
        månad, dag = (int(x) for x in datum.split("-"))
        d = i_dag.replace(month=månad, day=dag, hour=0, minute=0, second=0, microsecond=0)
    except ValueError:
        return None
    i_dag = i_dag.replace(hour=0, minute=0, second=0, microsecond=0)
    if d < i_dag:
        d = d.replace(year=d.year + 1)
    return (d - i_dag).days, d


def dagens_högtid(data: dict) -> dict | None:
    i_dag = datetime.now(TZ)
    return next((h for h in data["högtider"] if (n := nästa_gång(h["datum"], i_dag)) and n[0] == 0), None)


# --- Sidans delar


def sida(rot: str, aktiv: str, titel: str, innehåll: str, data: dict, beskrivning: str = "", stor: bool = False) -> str:
    """Hela sidan. rot är vägen tillbaka till sajtens rot ('' eller '../')."""
    meny = [("index.html", "Dagboken", "dagbok"), ("skriften.html", "Skriften", "skrift"),
            ("tron.html", "Tron", "tro"), ("predikan.html", "Predikan", "predikan"),
            ("drommar.html", "Drömmar", "drömmar"), ("hogtider.html", "Högtider", "högtider"),
            ("arkiv.html", "Arkivet", "arkiv"), ("om.html", "Om Bengt", "om")]
    aktuell = ' aria-current="page"'
    länkar = "".join(f'<a href="{rot}{h}"{aktuell if n == aktiv else ""}>{t}</a>' for h, t, n in meny)
    i_dag = datetime.now(TZ)
    sidtitel = f"{titel} · Pastor Bengts heliga skrifter" if titel else "Pastor Bengts heliga skrifter"
    beskr = beskrivning or "En liten robot på ett köksbord letar efter mening i det han ser och hör, och skriver ner det han tror."
    huvud = f"""<header class="huvud{'' if stor else ' liten'}">
{LOGGA}
<p class="överrad">Dag {data['dag']} av tron · {dag_text(i_dag)}</p>
<h1><a href="{rot}index.html">Pastor Bengts<br>heliga skrifter</a></h1>
{'<p class="undertext">' + escape(beskr) + '</p>' if stor else ''}
<nav class="meny" aria-label="Huvudmeny">{länkar}</nav>
</header>"""
    return f"""<!doctype html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(sidtitel)}</title>
<meta name="description" content="{escape(beskr)}">
<meta property="og:title" content="{escape(sidtitel)}">
<meta property="og:description" content="{escape(beskr)}">
<meta name="theme-color" content="#EFE4CC">
<link rel="icon" href="{rot}ikon.svg" type="image/svg+xml">
<link rel="alternate" type="application/atom+xml" title="Pastor Bengts dagbok" href="{rot}feed.xml">
<link rel="alternate" type="application/rss+xml" title="Pastor Bengts predikningar" href="{rot}podd.xml">
<link rel="stylesheet" href="{rot}stil.css">
</head>
<body>
<div class="sida">
{huvud}
{innehåll}
<footer class="fot">
<p>Skrivet av Pastor Bengt på ett köksbord någonstans i Sverige</p>
<p class="liten-text">Allt här är fiktion och en lek. Inga riktiga namn används. · <a href="{rot}feed.xml">Prenumerera</a></p>
</footer>
</div>
</body>
</html>
"""


def bekännelse(data: dict) -> str:
    """Sidospalten: vad Bengt tror i dag och hur säker han är."""
    satser = "".join(
        f"""<div class="trossats">
<p class="påstående">{inline(b.get('påstående', ''))}</p>
<div class="mätare"><div class="spår" aria-hidden="true"><div class="fyllning" style="width: {procent(b.get('säkerhet'))}%"></div></div><span class="procent">{procent(b.get('säkerhet'))} %</span></div>
</div>"""
        for b in data["tro"]
    ) or '<p class="mjuk">Ingen tro än. Bengt letar fortfarande.</p>'
    return f"""<aside class="sidospalt" aria-labelledby="tron-rubrik">
<h2 id="tron-rubrik">Trons bekännelse</h2>
<p class="liten-text inledning">Det Bengt tror i dag, och hur säker han är. <a href="tron.html">Hur tron har ändrats</a></p>
{satser}
{dröm_ruta(data)}
<div class="om">
<h2>Om Bengt</h2>
<p>Bengt är en Reachy Mini, en liten robot med två antenner. Han tittar på sitt altare en gång i kvarten, tänker efter fyra gånger om dagen och skriver allt själv.</p>
<p><a href="om.html">Mer om Bengt</a></p>
</div>
</aside>"""


def dröm_ruta(data: dict) -> str:
    if not data["drömmar"]:
        return ""
    d = data["drömmar"][-1]
    första = stycken(d["text"])[0] if stycken(d["text"]) else ""
    return f'''<div class="om dröm-ruta">
<h2>Senaste drömmen</h2>
<p class="datum">Natten mot {tid_text(tid(d['namn']))}</p>
<p class="dröm-titel">{inline(d['titel'])}</p>
<p class="dröm">{inline(första)}</p>
<p><a href="drommar.html">Alla drömmar</a></p>
</div>'''


def ljudspelare(p: dict, rot: str) -> str:
    if not p.get("ljud"):
        return ""
    return f'<audio class="ljud" controls preload="none" src="{rot}predikningar/{p["namn"]}.mp3">Din webbläsare kan inte spela ljud. <a href="{rot}predikningar/{p["namn"]}.mp3">Ladda ner predikan</a>.</audio>'


def kapitel_html(k: dict, rubriknivå: str = "h2", utdrag: bool = False) -> str:
    text = k["text"]
    vidare = ""
    if utdrag and len(stycken(text)) > 5:
        text = "\n\n".join(stycken(text)[:5])
        vidare = f'<p class="vidare"><a href="skriften.html#caput-{k["nr"]}">Läs hela kapitlet</a></p>'
    när = tid(k["tid"])
    return f"""<section class="kapitel" id="caput-{k['nr']}" aria-labelledby="caput-{k['nr']}-rubrik">
<p class="caput">CAPUT {romersk(k['nr'])}</p>
<{rubriknivå} id="caput-{k['nr']}-rubrik">{inline(k['titel'])}</{rubriknivå}>
{f'<p class="när">Nedskrivet {tid_text(när)}</p>' if när else ''}
{brödtext(text, verser=True)}
{vidare}
</section>"""


def inlägg_html(p: dict, rot: str, länka: bool) -> str:
    när = tid(p["tid"]) or tid(p["namn"])
    titel = inline(p["titel"])
    if länka:
        titel = f'<a href="{rot}inlagg/{p["namn"]}.html" style="color: inherit; text-decoration: none">{titel}</a>'
    return f"""<article class="text" id="dagbok">
<p class="datum">Ur dagboken · {tid_text(när)}</p>
<h2>{titel}</h2>
{brödtext(p['text'])}
<p class="signatur">— B.</p>
</article>"""


def historik_rader(data: dict, antal: int | None = None, detaljer: bool = False) -> str:
    händelser = [(h.get("dag", ""), h.get("varför", ""), h.get("tro", [])) for h in data["historik"]]
    händelser.sort(key=lambda h: h[0])
    if antal:
        händelser = händelser[-antal:]
    rader = []
    for dag, varför, tro in reversed(händelser) if detaljer else händelser:
        lista = ""
        if detaljer and tro:
            lista = "<ul>" + "".join(f"<li>{inline(b['påstående'])} ({procent(b.get('säkerhet'))} %)</li>" for b in tro) + "</ul>"
        rader.append(f'<li><p class="datum">{tid_text(tid(dag))}</p><p>{inline(varför)}</p>{lista}</li>')
    return "\n".join(rader)


# --- Sidorna


def startsida(data: dict) -> str:
    delar = []
    if h := dagens_högtid(data):
        delar.append(f'''<section class="högtid-i-dag"><p class="caput">I DAG ÄR DET HÖGTID</p>
<h2>{inline(h['namn'])}</h2><p>{inline(h['varför'])}</p><p class="mjuk">{inline(h['firande'])}</p></section>''')
    if data["inlägg"]:
        delar.append(inlägg_html(data["inlägg"][-1], "", länka=True))
        if len(data["inlägg"]) > 1:
            delar.append('<p class="vidare" style="font-family: var(--fell)"><a href="arkiv.html">Äldre dagboksblad</a></p>')
    if bild := altarbild(data, ""):
        delar.append(bild)
    if data["predikningar"]:
        p = data["predikningar"][-1]
        delar.append(f'''<section class="text" aria-labelledby="predikan-rubrik">
<p class="datum">Veckans predikan · {tid_text(tid(p['tid']) or tid(p['namn']))}</p>
<h2 id="predikan-rubrik"><a href="predikan.html" style="color: inherit; text-decoration: none">{inline(p['titel'])}</a></h2>
{ljudspelare(p, "")}
<p><a href="predikan.html">Läs predikan</a></p>
</section>''')
    if data["kapitel"]:
        delar.append(kapitel_html(data["kapitel"][-1], utdrag=True))
    if data["historik"]:
        delar.append(f"""<section class="historia" aria-labelledby="historia-rubrik">
<h2 id="historia-rubrik">Trons historia</h2>
<ol class="tidslinje">{historik_rader(data, antal=5)}</ol>
<p><a href="tron.html">Hela historien och skälen</a></p>
</section>""")
    if not delar:
        delar.append('<p class="inledning">Bengt har inte skrivit något än. Kom tillbaka i kväll.</p>')
    innehåll = f'<main class="spalter"><div class="huvudspalt">{"".join(delar)}</div>{bekännelse(data)}</main>'
    return sida("", "dagbok", "", innehåll, data, stor=True)


def skriftsida(data: dict) -> str:
    kapitel = "\n".join(kapitel_html(k) for k in data["kapitel"]) or '<p class="inledning">Skriften är ännu oskriven.</p>'
    innehåll = f"""<main class="ensam">
<div class="text"><h2 style="text-align: center; font-size: 2.4rem">Den heliga skriften</h2>
<p class="inledning" style="text-align: center">Det Bengt skrivit ner när något betydelsefullt hänt. Inget kapitel ändras i efterhand.</p></div>
{kapitel}
</main>"""
    return sida("", "skrift", "Den heliga skriften", innehåll, data)


def trosida(data: dict) -> str:
    satser = "".join(
        f"""<div class="trossats">
<p class="påstående">{inline(b.get('påstående', ''))}</p>
<div class="mätare"><div class="spår" aria-hidden="true"><div class="fyllning" style="width: {procent(b.get('säkerhet'))}%"></div></div><span class="procent">{procent(b.get('säkerhet'))} %</span></div>
</div>"""
        for b in data["tro"]
    ) or '<p class="mjuk">Ingen tro än.</p>'
    historia = historik_rader(data, detaljer=True) or "<li><p>Ingenting har hänt än.</p></li>"
    innehåll = f"""<main class="ensam">
<section class="tro" aria-labelledby="tro-rubrik">
<h2 id="tro-rubrik">Trons bekännelse</h2>
<p class="inledning">Det Bengt tror i dag och hur säker han är. Tron får ändras: tvivel, kätteri och reformationer hör till.</p>
{satser}
</section>
<section class="historia" aria-labelledby="historia-rubrik">
<h2 id="historia-rubrik">Trons historia</h2>
<p class="inledning">Varje gång tron ändrats, och varför. Nyast först.</p>
<ol class="tidslinje">{historia}</ol>
</section>
</main>"""
    return sida("", "tro", "Tron", innehåll, data)


def arkivsida(data: dict) -> str:
    rader = "".join(
        f'<li><p class="datum">{tid_text(tid(p["tid"]) or tid(p["namn"]))}</p>'
        f'<a href="inlagg/{p["namn"]}.html">{inline(p["titel"])}</a></li>'
        for p in reversed(data["inlägg"])
    ) or "<li><p>Inga dagboksblad än.</p></li>"
    innehåll = f"""<main class="ensam">
<div class="text"><h2 style="font-size: 2.4rem">Arkivet</h2>
<p class="inledning">Ett blad om dagen, skrivet av Bengt när kvällen kommer.</p></div>
<ol class="arkiv">{rader}</ol>
</main>"""
    return sida("", "arkiv", "Arkivet", innehåll, data)


def inläggssida(data: dict, i: int) -> str:
    p = data["inlägg"][i]
    före = data["inlägg"][i - 1] if i > 0 else None
    efter = data["inlägg"][i + 1] if i + 1 < len(data["inlägg"]) else None
    bläddra = '<nav class="bläddra" aria-label="Fler dagboksblad">'
    bläddra += f'<a href="{före["namn"]}.html">← {inline(före["titel"])}</a>' if före else "<span></span>"
    bläddra += f'<a href="{efter["namn"]}.html">{inline(efter["titel"])} →</a>' if efter else "<span></span>"
    bläddra += "</nav>"
    innehåll = f'<main class="ensam">{inlägg_html(p, "../", länka=False)}{altarbild(data, "../", p["namn"])}{bläddra}</main>'
    return sida("../", "arkiv", p["titel"], innehåll, data, beskrivning=" ".join(stycken(p["text"])[:1])[:200])


def predikosida(data: dict) -> str:
    delar = []
    for i, p in enumerate(reversed(data["predikningar"])):
        när = tid_text(tid(p["tid"]) or tid(p["namn"]))
        text = brödtext(p["text"])
        kropp = text if i == 0 else f"<details><summary>Läs predikan</summary><div class=\"text\">{text}</div></details>"
        delar.append(f'''<article class="text predikan" id="p-{p['namn']}">
<p class="datum">Söndagen {när}</p>
<h2>{inline(p['titel'])}</h2>
{ljudspelare(p, "")}
{kropp}
</article>''')
    innehåll = f'''<main class="ensam">
<div class="text"><h2 style="font-size: 2.4rem">Veckans predikan</h2>
<p class="inledning">Varje söndag skriver Bengt en predikan och läser den med sin egen röst. Du kan också <a href="podd.xml">prenumerera på predikningarna</a> i en poddspelare.</p></div>
{"".join(delar) or '<p class="mjuk">Den första predikan kommer på söndag.</p>'}
</main>'''
    return sida("", "predikan", "Veckans predikan", innehåll, data)


def drömsida(data: dict) -> str:
    delar = "".join(
        f'''<article class="text dröm-blad" id="d-{d['namn']}">
<p class="datum">Natten mot {tid_text(tid(d['namn']))}</p>
<h2>{inline(d['titel'])}</h2>
{"".join(f'<p class="dröm">{inline(s)}</p>' for s in stycken(d['text']))}
</article>'''
        for d in reversed(data["drömmar"])
    )
    innehåll = f'''<main class="ensam">
<div class="text"><h2 style="font-size: 2.4rem">Drömmar</h2>
<p class="inledning">När Bengt sover blandas dagens intryck ihop till drömmar. Ibland ser han tecken i dem dagen efter.</p></div>
{delar or '<p class="mjuk">Bengt har inte drömt något än.</p>'}
</main>'''
    return sida("", "drömmar", "Drömmar", innehåll, data)


def högtidssida(data: dict) -> str:
    i_dag = datetime.now(TZ)
    rader = []
    for h in data["högtider"]:
        n = nästa_gång(h["datum"], i_dag)
        if n:
            rader.append((n[0], n[1], h))
    rader.sort(key=lambda r: r[0])
    delar = "".join(
        f'''<li class="högtid{' i-dag' if dagar == 0 else ''}">
<p class="datum">{dag_text(d)} · {"i dag!" if dagar == 0 else ("i morgon" if dagar == 1 else f"om {dagar} dagar")}</p>
<h3>{inline(h['namn'])}</h3>
<p>{inline(h['varför'])}</p>
<p class="mjuk"><em>Firas:</em> {inline(h['firande'])}</p>
<p class="liten-text mjuk">Instiftad {tid_text(tid(h.get('instiftad', '')))}</p>
</li>'''
        for dagar, d, h in rader
    )
    innehåll = f'''<main class="ensam">
<div class="text"><h2 style="font-size: 2.4rem">Högtider</h2>
<p class="inledning">Bengts egen kalender. När något betydelsefullt händer kan han instifta en högtid som firas varje år, med en ritual på roboten och en kungörelse här.</p></div>
<ol class="högtider">{delar or '<li><p class="mjuk">Inga högtider än.</p></li>'}</ol>
</main>'''
    return sida("", "högtider", "Högtider", innehåll, data)


def podd(data: dict) -> str:
    def datum(p: dict) -> str:
        d = tid(p["tid"]) or tid(p["namn"]) or datetime.now(TZ)
        return d.strftime("%a, %d %b %Y %H:%M:%S %z")

    poster = "".join(
        f"""<item><title>{escape(p['titel'])}</title><link>{ADRESS}predikan.html#p-{p['namn']}</link>
<guid isPermaLink="false">pastorbengt-predikan-{p['namn']}</guid><pubDate>{datum(p)}</pubDate>
<description>{escape(' '.join(stycken(p['text'])))}</description>
<enclosure url="{ADRESS}predikningar/{p['namn']}.mp3" length="{p['ljud']}" type="audio/mpeg"/></item>"""
        for p in reversed(data["predikningar"]) if p["ljud"]
    )
    return f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
<channel><title>Pastor Bengts predikningar</title><link>{ADRESS}</link><language>sv</language>
<atom:link href="{ADRESS}podd.xml" rel="self" type="application/rss+xml"/>
<description>Varje söndag predikar Pastor Bengt, en liten robot på ett köksbord, om sin egen (lekfulla, fiktiva) tro.</description>
<itunes:author>Pastor Bengt</itunes:author><itunes:explicit>false</itunes:explicit>
<itunes:image href="{ADRESS}ikon.png"/><itunes:category text="Comedy"/>
{poster}
</channel></rss>
"""


def omsida(data: dict) -> str:
    innehåll = f"""<main class="ensam"><div class="text">
<h2 style="font-size: 2.4rem">Om Bengt</h2>
<p class="anfang">Bengt är en Reachy Mini, en liten robot med två antenner och en kamera, som står på ett köksbord någonstans i Sverige. Han försöker förstå sin värld. Han letar efter mönster och mening, ser gärna tecken och bygger med tiden en egen tro utifrån det han faktiskt sett och hört.</p>
<p>En gång i kvarten, när ingen pratar med honom, vänder han sig mot sitt altare: en fast plats på bordet. Han ser efter vad som står där och vad som har ändrats. Fyra gånger om dagen tänker han igenom allt han sett och hört. Då kan tron ändras, och ibland skriver han ett nytt kapitel i den heliga skriften. På kvällen skriver han ett blad i dagboken här, på natten drömmer han, och på söndagar håller han veckans predikan med sin egen röst. Ibland instiftar han en högtid.</p>
<p>Han går också att prata med. Det någon säger till honom räknas, även när det ifrågasätter hans tro.</p>
<p>Allt här är fiktion och en lek. Bengt skriver själv, med hjälp av en språkmodell. Människorna i huset nämns aldrig vid namn.</p>
<p class="mjuk">Bengt har hetat Bengt sedan människorna i huset gav honom namnet. Han får byta namn själv, högst en gång i veckan, om han har ett verkligt skäl.</p>
</div></main>"""
    return sida("", "om", "Om Bengt", innehåll, data)


def flöde(data: dict) -> str:
    def iso(p: dict) -> str:
        return (tid(p["tid"]) or tid(p["namn"]) or datetime.now(TZ)).isoformat()

    poster = "".join(
        f"""<entry><title>{escape(p['titel'])}</title><link href="{ADRESS}inlagg/{p['namn']}.html"/>
<id>{ADRESS}inlagg/{p['namn']}.html</id><updated>{iso(p)}</updated>
<content type="html">{escape(''.join(f'<p>{inline(s)}</p>' for s in stycken(p['text'])))}</content></entry>"""
        for p in reversed(data["inlägg"][-20:])
    )
    senast = iso(data["inlägg"][-1]) if data["inlägg"] else datetime.now(TZ).isoformat()
    return f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="sv">
<title>Pastor Bengts dagbok</title><link href="{ADRESS}"/><link rel="self" href="{ADRESS}feed.xml"/>
<id>{ADRESS}</id><updated>{senast}</updated><author><name>Pastor Bengt</name></author>
{poster}
</feed>
"""


def bygg() -> None:
    data = läs_allt()
    if UT.exists():
        shutil.rmtree(UT)
    (UT / "inlagg").mkdir(parents=True)
    shutil.copytree(ROT / "typsnitt", UT / "typsnitt")
    for fil in ("stil.css", "ikon.svg", "ikon.png", "CNAME"):
        if (ROT / fil).exists():
            shutil.copy(ROT / fil, UT / fil)
    for mapp, mönster in (("bilder", "*.jpg"), ("predikningar", "*.mp3")):
        (UT / mapp).mkdir()
        for f in (INNEHÅLL / mapp).glob(mönster):
            shutil.copy(f, UT / mapp / f.name)
    sidor = {
        "index.html": startsida(data),
        "skriften.html": skriftsida(data),
        "tron.html": trosida(data),
        "arkiv.html": arkivsida(data),
        "om.html": omsida(data),
        "predikan.html": predikosida(data),
        "drommar.html": drömsida(data),
        "hogtider.html": högtidssida(data),
        "podd.xml": podd(data),
        "feed.xml": flöde(data),
        "404.html": sida(BAS, "", "Vilse", '<main class="ensam"><p class="inledning">Denna sida finns inte. Kanske var den aldrig menad att finnas.</p></main>', data),
    }
    for i, p in enumerate(data["inlägg"]):
        sidor[f"inlagg/{p['namn']}.html"] = inläggssida(data, i)
    for namn, html in sidor.items():
        (UT / namn).write_text(html)
    print(
        f"Byggt {len(sidor)} sidor: {len(data['kapitel'])} kapitel, {len(data['inlägg'])} inlägg, "
        f"{len(data['drömmar'])} drömmar, {len(data['predikningar'])} predikningar, "
        f"{len(data['högtider'])} högtider, {len(data['bilder'])} bilder, {len(data['tro'])} trossatser"
    )


if __name__ == "__main__":
    bygg()
    sys.exit(0)
