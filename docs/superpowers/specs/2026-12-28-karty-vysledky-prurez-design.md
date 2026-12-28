# Karty Výsledky a Průřez: návrh

Stav: **návrh ke schválení, nic z toho není v programu.**
Klikací maketa: [2026-12-28-karty-vysledky-prurez-maketa.html](2026-12-28-karty-vysledky-prurez-maketa.html)

## Proč

BEAMER používají dva druhy lidí:

- jeden hledá na kartě **Výsledky**, kde má jaké VVÚ a reakce,
- druhý hledá na kartě **Průřez**, jak je průřez zatížený a jaké má RF.

Oba dnes dostanou víc, než chtějí, a to svoje musí lovit. Výsledky jsou
souvislý protokol. Průřez má čtyři tabulky, ve kterých síly v řezu chybí.

## Cíle

1. Reakce a extrémy M, V, N jsou na kartě Výsledky vidět bez posouvání.
2. Karta Průřez odpoví hned nahoře: RF, síly v řezu, napětí. Otevře se na
   kritickém řezu.
3. Klik do schématu nebo grafu ukáže VVÚ a zatížení průřezu v tom místě.
4. Čísla se dají označit myší a vložit do Excelu do správných buněk, bez exportu.

**Mimo rozsah:** zadávání, souhrn přes kombinace, automatický přepočet, solver,
formát projektu, vzhled a pořadí exportů TXT/DOCX/CSV/PNG.

**Selháním by bylo:** stávající uživatel nenajde údaj, který dřív viděl, nebo se
mu změní číslo a program neřekne proč.

## Zvažované cesty

| Cesta | Pro | Proti |
|---|---|---|
| **A. Karty zůstanou, změní se obsah** (doporučeno) | nikdo se nepřeučuje, dá se nasadit po krocích | pravý panel ubírá průřezu místo |
| B. Dva režimy přes celé okno | víc místa pro průřez | mění celé rozložení, pohledy nejsou vidět najednou |

## Karta Výsledky

Jedno textové okno jen pro čtení, sloupce oddělené tabulátorem:

1. **Reakce:** podpora, x, Rz; Rx, Ry a momenty jen když jsou nenulové.
2. **Extrémy:** M, V, N max a min s jednotkou a x, dále průhyb. Vy, Mz, Mk a
   u Vlasova B, Tsv, Tω jen nenulové. Nulové veličiny vypíše jeden řádek.
3. **V místě x:** M, V, N, průhyb, úsek, σ_red, RF. Kde se strany liší, jsou
   sloupce vlevo a vpravo.
4. **RF min** celého nosníku s místem a úsekem, pod ním největší σ, τ a σ_red
   na nosníku. Dnes jsou jen na kartě Průřez a jinde by se ztratily.

Přepínač **Přehled | Celý protokol** ponechá dnešní text se stejným obsahem a
pořadím. Velikost
písma jde měnit jako dosud.

## Karta Průřez a napjatost

- Předvolený je **kritický řez**, tedy místo s nejnižším RF na celém nosníku.
  Dnes se předvolí první úsek, i když je horší jiný.
- Řádek voleb: Kritický řez, nejhorší místo každého úseku s jeho RF, kontrolní
  body, ruční x, strana vlevo/vpravo.
- Klikací pruh s průběhem RF podél nosníku.
- Zvýrazněné RF: hodnota, vyhovuje/nevyhovuje, co rozhoduje, úsek, x, strana.
- Větší kresba průřezu a průběhy σ, τ, σ_red.
- Textové okno: zatížení řezu, napětí, RF (Re, Rm, lokální boulení, crippling).
  U složeného průřezu hodnoty pro každý materiál. Není-li posouzení dostupné,
  je tu důvod a žádné „vyhovuje“.
- Zachovají se i dnešní upozornění: poloha špiček σ a τ, že jsou v různých
  vláknech, konzervativní skládání napětí a selhání přesného výpočtu s důvodem.
- Charakteristiky průřezu (A, Iy, Iz, W…) jsou skryté za zaškrtnutím, včetně metody výpočtu IT/Iω.
- Extrémy a posouzení celého nosníku z této karty zmizí. Patří do Výsledků.

## Společný výběr místa

Oba pohledy sdílejí jeden výběr: **x a strana**. Klik, číslo, tlačítko i kontrolní
bod mění totéž a svislá čára ho ukazuje ve všech grafech. Klik se přichytí
k podpoře, síle, rozhraní úseků a extrému. Na skoku vybere horší stranu.
V axonometrii se do schématu neklikne, v grafech ano. Po přepočtu nebo změně
kombinace se výběr vrátí na kritický řez, pokud si uživatel nevybral místo sám.
Ruční výběr drží x a stranu; tlačítko úseku drží úsek a hledá v něm nové nejhorší
místo. Když místo nebo úsek po změně geometrie neexistuje, platí kritický řez.
Při shodném RF rozhodne vyšší σ_red, potom menší x. Ruční x má přesnost 0,1 mm.

## Když výsledek není

- **Změněné vstupy:** zneplatní se všechno spočítané najednou, tedy grafy, obě
  karty, výběr místa i kopírování. Dnes se vymažou jen dvě tabulky. Přepínače
  zobrazení nesmějí staré hodnoty vrátit.
- **Bez podpor nebo nestabilní nosník:** kreslí se jen geometrie a důvod. RF ani
  napětí se neukážou, nikdy ne jako nula.

## Kopírování do Excelu

- Oddělovač desetin se řídí nastavením Windows. Český Excel by hodnotu s tečkou
  vzal jako text, nebo jako datum (`1.5`).
- Myší se označují celé řádky textu. Samotný sloupec čísel tak označit nejde.
- Platí počet míst a formát čísel z Nastavení.
- Žádné oddělovače tisíců, obyčejné minus, jednotka ve vlastním sloupci.
- Do schránky jde jen prostý text. S formátovaným textem hrozí, že se vše vloží
  do jedné buňky.
- Vedle označení myší je i tlačítko Kopírovat vše.

## Co se nejdřív musí opravit ve výpočtu pro zobrazení

Nalezeno čtením kódu, zatím **neověřeno výpočtem**. Ke každému patří test,
který chybu nejdřív ukáže.

1. **RF na kartě Průřez vynechává Mz a Vy, u složených průřezů i teplotu**
   (`main_window.py`, `_render_selected_part`, obě volání `_assess`). Graf RF
   s nimi počítá. Karta tak může ukázat příznivější RF.
2. **Skoky:** `result.points` drží na společném uzlu jen levou stranu. Extrém V
   těsně vpravo od síly nebo podpory se proto může lišit od skutečného. Hodnoty
   se vezmou z konců prvků (`result.elements`), jak to už dělá výpočet RF.
3. **Rozhraní úseků:** oba sousední úseky dnes přebírají horší hodnotu z rozhraní
   (`critical_per_part`). Každý úsek má dostat RF ze své strany.

Doplnit chybějící vstupy nestačí. Graf RF a karta Průřez vzorkují průřez různě
hustě (50 a 80 bodů), takže by se hodnoty dál drobně lišily. Obě mají brát RF
z jednoho výpočtu.

Solver se nemění. Změní se jen to, která jeho hodnota se zobrazí.

**K rozhodnutí:** stejné extrémy a RF úseků tiskne i protokol a DOCX. Doporučuju
opravit je i tam, jinak by karta a protokol ukazovaly různá čísla. Vzhled
protokolu zůstane, u dotčených úloh se změní hodnoty.

## Opatrné nasazení

| Krok | Co uživatel pozná | Co zůstává |
|---|---|---|
| 1. Oprava zobrazených hodnot | RF na kartě Průřez souhlasí s grafem RF | celé rozložení |
| 2. Nový obsah obou karet a kopírování | přehled místo hledání | Celý protokol, karta Report |
| 3. Klikání do grafů a společné x | kliknu a vidím VVÚ i průřez | karta Report |
| 4. Odebrání karty Report | jedno místo místo dvou | jen když kroky 2 a 3 umí vše, co ona |

- Každý krok je samostatné vydání. Další začne, až na předchozím nejsou potíže.
- Kde se může změnit číslo (krok 1), napíše changelog, u jakých úloh a proč.
- Formát projektů ani vzhled exportů se nemění. Test porovná
  protokol před změnou a po ní; lišit se smějí jen hodnoty opravené v kroku 1.
- Po změně vstupů se staré hodnoty na kartách zneplatní, dokud neproběhne přepočet.
- Ověření: celá sada testů, čeština i angličtina, světlý i tmavý vzhled,
  měřítko Windows 100, 150, 200 a 300 %, vložení do českého i anglického Excelu.

Než zmizí Report, musí nová cesta umět: procházení špiček |V|, |M|, |Mk|, obě
strany rozhraní, natočení, osový posun, veličiny Vlasova, hodnoty pro materiály
složeného průřezu a poznámky k lokální stabilitě.

## Moje volby, které stojí za kontrolu

- Text ukazuje desetinný oddělovač Windows, tedy přesně to, co se zkopíruje.
  Grafy a exporty zůstanou s tečkou.
- Jednotky zůstávají N·mm. Přepínač na N·m může být samostatná změna.
- Klik do grafu nepřepíná kartu. Do průřezu vede tlačítko Průřez v tomto místě.

## Na staviteli

Názvy tříd, rozdělení souborů a způsob překreslování čáry výběru. Posouzení řezu
má mít jediné místo výpočtu, aby se karty nemohly znovu rozejít.
