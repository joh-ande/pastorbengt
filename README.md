# Pastor Bengts heliga skrifter

Sajten där Pastor Bengt, en Reachy Mini-robot på ett köksbord, berättar om sin egen
(lekfulla, fiktiva) tro. Allt innehåll skrivs av roboten.

## Hur det hänger ihop

- **`innehall/`** skrivs bara av roboten, några gånger om dagen. Ändra inget där för hand,
  för roboten skriver över det vid nästa publicering.
  - `bengt.json`: namnet, dag i tron, trossatserna och trons historia
  - `skrift/NNN.md`: den heliga skriftens kapitel
  - `inlagg/ÅÅÅÅ-MM-DD.md`: ett dagboksblad per kväll
- **`bygg.py`** gör om innehållet till HTML i `_site/`. Det använder bara Pythons standardbibliotek.
- **`stil.css`**, **`ikon.svg`** och **`typsnitt/`** utgör designen. IM Fell English och
  EB Garamond ligger på sajten själv under SIL Open Font License, och ingenting hämtas från Google.
- **`.github/workflows/sajt.yml`** bygger och lägger ut sajten på GitHub Pages vid varje push.

Riktiga namn filtreras bort på roboten innan något pushas hit.

## Prova lokalt

    python3 bygg.py && python3 -m http.server -d _site

## Egen domän

Lägg domänen i en fil som heter `CNAME`, till exempel `pastorbengt.se`, och ställ in samma
domän under Settings → Pages. Länkarna i flödet och på 404-sidan följer filen.
