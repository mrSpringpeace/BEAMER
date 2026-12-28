"""Lokalizace CS/EN. Překládají se řetězce s českými slovy; symbolové a
jednotkové popisky (A [mm²], x [mm], σ [MPa]…) zůstávají shodné.

Použití: ``tr("Nosník")`` → "Beam" při EN, jinak "Nosník".
Anglické termíny dle standardní inženýrské terminologie (EN 1993, Pilkey).
"""
from __future__ import annotations

from .settings import SETTINGS

EN = {
    # skupiny / panely
    "Nosník": "Beam",
    "Materiál": "Material",
    "Podpory": "Supports",
    "Klouby": "Hinges",
    "Zatížení": "Loads",
    "Součinitele (letecké)": "Factors (aerospace)",
    # nosník
    "Délka L:": "Length L:",
    "Celková délka L:": "Total length L:",
    "Teorie:": "Theory:",
    # úseky
    "Úseky nosníku": "Beam segments",
    "Každý úsek má délku, materiál a průřez (vč. náběhu).":
        "Each segment has a length, material and cross-section (incl. taper).",
    "Délka:": "Length:",
    "Materiál:": "Material:",
    "Průřez": "Cross-section",
    "Smazat úsek": "Delete segment",
    "Smazat zatížení": "Delete load",
    "Materiály (knihovna)": "Materials (library)",
    "Úsek:": "Segment:",
    "kritický řez": "critical section",
    # materiál
    "Volba:": "Selection:",
    "+ Vlastní": "+ Custom",
    "Vlastní materiál": "Custom material",
    " (vlastní)": " (custom)",
    "Název:": "Name:",
    "Re (mez kluzu)": "Re (yield strength)",
    "Rm (pevnost)": "Rm (ultimate strength)",
    "Smazat tento materiál": "Delete this material",
    # typy průřezů
    "Obdélník": "Rectangle",
    "Dutý obdélník (RHS)": "Rectangular hollow section (RHS)",
    "Kruh": "Circle",
    "Trubka (CHS)": "Tube (CHS)",
    "I-profil": "I-section",
    "T-profil": "T-section",
    "L-profil": "Angle (L)",
    "U/C-profil": "Channel (U/C)",
    "Vlastní (polygon)": "Custom (polygon)",
    "Import z Ministatiku (.rez)…": "Import from Ministatik (.rez)…",
    "Import z textu (y,z)…": "Import from text (y,z)…",
    "Import z IGES/IGS křivky…": "Import from IGES/IGS curve…",
    "Načíst průřez (.rez)": "Load cross-section (.rez)",
    "Načíst průřez z textu": "Load cross-section from text",
    "Načíst průřez z IGES/IGS": "Load cross-section from IGES/IGS",
    "Textové souřadnice": "Text coordinates",
    "Všechny soubory": "All files",
    "Nelze načíst geometrii průřezu:\n": "Cannot load cross-section geometry:\n",
    "těleso/těles.": "body/bodies",
    # rozměry průřezu
    "šířka b": "width b",
    "výška h": "height h",
    "šířka B": "width B",
    "tl. stěny tw": "wall thickness tw",
    "průměr D": "diameter D",
    "vnější ⌀ Do": "outer dia. Do",
    "tloušťka t": "thickness t",
    "stojina tw": "web tw",
    "horní pásnice bf1": "top flange bf1",
    "tl. tf1": "thk. tf1",
    "dolní pásnice bf2": "bottom flange bf2",
    "tl. tf2": "thk. tf2",
    "pásnice b": "flange b",
    "pásnice tf": "flange tf",
    # průřez – ovládání
    "Proměnný průřez podél nosníku (úseky / náběh)":
        "Variable cross-section along beam (segments / taper)",
    "✎  Editovat v okně…": "✎  Edit in window…",
    "Úseky nosníku (mm). Náběh = plynulá změna průřezu mezi A a B (stejný typ).":
        "Beam segments (mm). Taper = smooth change between A and B (same type).",
    "+ Přidat úsek": "+ Add segment",
    "Úsek": "Segment",
    "Náběh (tapered) → průřez B": "Taper → cross-section B",
    "Průřez A": "Cross-section A",
    "Průřez B": "Cross-section B",
    # podpory
    "x [mm]": "x [mm]",
    "typ": "type",
    "úhel [°]": "angle [°]",
    "kloub": "pin",
    "rolna": "roller",
    "vetknutí": "fixed",
    "+ Přidat podporu": "+ Add support",
    "+ Přidat kloub": "+ Add hinge",
    # zatížení
    "+ Síla": "+ Force",
    "+ Spojité": "+ Distributed",
    "+ Moment": "+ Moment",
    "+ Krut": "+ Torque",
    "Bodová síla": "Point force",
    "Spojité": "Distributed load",
    "Ohyb. moment": "Bending moment",
    "Krut": "Torque",
    "popisek zatížení": "load label",
    "Fz (+nahoru):": "Fz (+up):",
    "excentricita:": "eccentricity:",
    # součinitel
    "Součinitel": "Factor",
    "Dodatečný součinitel:": "Additional factor:",
    "Zatížení se zadává jako početní (ultimate) síla.":
        "Loads are entered as design (ultimate) force.",
    "Využít součinitel plasticity (RF_ultimate)":
        "Use plastic shape factor (RF_ultimate)",
    "Metoda α_pl:": "α_pl method:",
    "analyticky (W_pl/W_el)": "analytic (W_pl/W_el)",
    "tabulkově (známé profily)": "tabular (known profiles)",
    # výsledky
    "Veličina": "Quantity",
    "Hodnota": "Value",
    "— Průřez —": "— Cross-section —",
    "— Průřez (uprostřed) —": "— Cross-section (midspan) —",
    "metoda IT/Iω": "IT/Iω method",
    "FEM (přesné)": "FEM (exact)",
    "scanline": "scanline",
    "střed smyku z_SC [mm]": "shear centre z_SC [mm]",
    "κ (Timoshenko)": "κ (Timoshenko)",
    "— VVÚ (extrémy) —": "— Internal forces (extremes) —",
    "— Posouzení —": "— Assessment —",
    "Reakce": "Reaction",
    "Průřez (kritický x=": "Cross-section (critical x=",
    "Průřez (uprostřed)": "Cross-section (midspan)",
    "neplatný průřez": "invalid cross-section",
    "— VVÚ / posouzení —": "— Internal forces / assessment —",
    "stiskněte Spočítat": "press Calculate",
    # hlavní okno
    "BEAMER – statická analýza nosníku": "BEAMER – beam static analysis",
    "▶  Spočítat  (F5)": "▶  Calculate  (F5)",
    "● změněno – stiskněte Spočítat": "● changed – press Calculate",
    "Počítám…": "Calculating…",
    "Přepočítáno.": "Recalculated.",
    "&Soubor": "&File",
    "Nový": "New",
    "Otevřít…": "Open…",
    "Uložit jako…": "Save as…",
    "Konec": "Quit",
    "Demo nosník": "Demo beam",
    "Nastavení…": "Settings…",
    "O programu": "About",
    "Statická analýza přímého nosníku a posouzení napjatosti po průřezu. "
    "Letecké konstrukční výpočty (VVÚ, průhyb, RF).":
        "Static analysis of a straight beam and cross-section stress assessment. "
        "Aerospace structural calculations (internal forces, deflection, RF).",
    "Otevřít projekt": "Open project",
    "Uložit projekt": "Save project",
    "Soubor už existuje. Přepsat?": "The file already exists. Overwrite it?",
    "Export protokolu": "Export report",
    "Export VVÚ": "Export diagrams",
    "Export protokolu (TXT)…": "Export report (TXT)…",
    "Export VVÚ (PNG)…": "Export diagrams (PNG)…",
    "Export křivek (CSV)…": "Export curves (CSV)…",
    "Rozlišení exportu": "Export resolution",
    "Počet bodů (max = plné rozlišení):": "Number of points (max = full resolution):",
    "Nejsou k dispozici výsledky.": "No results available.",
    "Křivky uloženy: ": "Curves saved: ",
    "bodů": "points",
    # ochrana neuložené práce
    "Neuložené změny": "Unsaved changes",
    "Projekt obsahuje neuložené změny. Chcete je uložit?":
        "The project has unsaved changes. Do you want to save them?",
    "Uložit": "Save",
    "Zavřít bez uložení": "Don't save",
    "Storno": "Cancel",
    # sdílená knihovna
    "Sdílená knihovna (materiály a profily)": "Shared library (materials and profiles)",
    "(nenastaveno – jen uživatelská knihovna)": "(not set – user library only)",
    "Procházet…": "Browse…",
    "Vymazat": "Clear",
    "Společná složka (např. síťový disk). Knihovny se pak "
    "načítají ze sdílené i uživatelské; zápis jde do "
    "uživatelské, do sdílené jen přes „Publikovat“.":
        "A common folder (e.g. a network drive). Libraries are then loaded from "
        "both the shared and the user library; saving writes to the user "
        "library, the shared one only via “Publish”.",
    "Vyberte složku sdílené knihovny": "Select shared library folder",
    "💾 Do knihovny ▾": "💾 To library ▾",
    "Uložit do uživatelské knihovny": "Save to user library",
    "Publikovat do sdílené knihovny…": "Publish to shared library…",
    "Materiál uložen do uživatelské knihovny: ": "Material saved to user library: ",
    "Sdílená knihovna": "Shared library",
    "Nejprve nastavte složku sdílené knihovny v Nastavení.":
        "First set the shared library folder in Settings.",
    "Publikovat do sdílené": "Publish to shared",
    "Publikovat materiál „%s“ do SDÍLENÉ knihovny pro všechny uživatele?":
        "Publish material “%s” to the SHARED library for all users?",
    "Potvrdit publikaci": "Confirm publish",
    "Sdílená knihovna je společná pro celý tým. Opravdu zapsat?":
        "The shared library is common to the whole team. Really write?",
    "Materiál publikován do sdílené knihovny: ": "Material published to shared library: ",
    "Publikace selhala (zkontrolujte cestu a práva).":
        "Publish failed (check the path and permissions).",
    "Sdílená": "Shared",
    "Uživatelská": "User",
    "💾 Uložit profil ▾": "💾 Save profile ▾",
    "Publikovat profil": "Publish profile",
    "Publikovat profil „%s“ do SDÍLENÉ knihovny pro všechny uživatele?":
        "Publish profile “%s” to the SHARED library for all users?",
    "RF k:": "RF to:",
    "Kontrolní bod": "Control point",
    "Vlastnosti (PID)": "Properties (PID)",
    "Pojmenované {materiál + průřez} pod číslem; úsek si pak "
    "jen vybere PID. Změna PID se propíše do všech úseků.":
        "Named {material + cross-section} under a number; a segment then just "
        "picks a PID. Editing a PID propagates to all segments.",
    "+ Přidat PID": "+ Add PID",
    "název vlastnosti": "property name",
    "Smazat PID": "Delete PID",
    "Vlastnost": "Property",
    "PID:": "PID:",
    "(inline – vlastní)": "(inline – custom)",
    "Materiál i průřez řídí zvolený PID (uprav v sekci Vlastnosti).":
        "Material and cross-section come from the selected PID (edit in Properties).",
    "vlevo": "left",
    "vpravo": "right",
    "v kritickém řezu (RF_min):": "at the critical section (RF_min):",
    "Těžiště ve vstupní soustavě:": "Centroid in the input coordinate system:",
    "těžiště yT [mm]": "centroid yT [mm]",
    "těžiště zT [mm]": "centroid zT [mm]",
    "— Napětí v tomto řezu —": "— Stress at this section —",
    "— Posouzení (celý nosník) —": "— Assessment (whole beam) —",
    # Load Case Builder
    "⊞ Load Cases": "⊞ Load Cases",
    "Load Case Builder": "Load Case Builder",
    "Zatěžovací stavy": "Load cases",
    "Název stavu": "Case name",
    "Již faktorované ULS": "Already factored ULS",
    "+ Přidat stav": "+ Add case",
    "Musí zůstat aspoň jeden stav.": "At least one case must remain.",
    "Stav obsahuje zatížení. Nejprve je přesuňte do jiného stavu nebo smažte.":
        "The case contains loads. Move them to another case or delete them first.",
    "Stav": "Case",
    "Kombinace (Σ faktor × stav)": "Combinations (Σ factor × case)",
    "Kombinace (Σ faktor × zatěžovací stav)": "Combinations (Σ factor × load case)",
    "Řádek = kombinace. U každého zatěžovacího stavu zadej faktor "
    "(0 = nepoužito, 1 = plně, např. 1.35 / 1.5).":
        "Each row is a combination. Enter a factor for every load case "
        "(0 = excluded, 1 = full, e.g. 1.35 / 1.5).",
    "Zapnuto: dodatečný součinitel projektu se na tento stav znovu nepoužije.":
        "Enabled: the project additional factor is not applied to this case again.",
    "Název kombinace": "Combination name",
    "+ Kombinace": "+ Combination",
    "+ Stavy ×1 (auto)": "+ Cases ×1 (auto)",
    "Kombinace": "Combination",
    "↻ Přepočítat tabulku": "↻ Recompute table",
    "⤒ Export CSV…": "⤒ Export CSV…",
    "⧉ Kopírovat (Excel)": "⧉ Copy (Excel)",
    "Zobrazit vybranou v hlavním okně": "Show selected in main window",
    "Tabulka zkopírována do schránky (vložte do Excelu).":
        "Table copied to clipboard (paste into Excel).",
    "Vyberte řádek (kombinaci) v tabulce.": "Select a row (combination) in the table.",
    "Export CSV…": "Export CSV…",
    "Stav (LC):": "Case (LC):",
    "stav": "status",
    "NESTABILNÍ": "UNSTABLE",
    "Obálka je neúplná. Nevyhodnocené kombinace: ":
        "The envelope is incomplete. Unevaluated combinations: ",
    "NEÚPLNÁ": "INCOMPLETE",
    "Výsledky nejsou aktuální": "Results are out of date",
    "Po změně vstupů nejprve stiskněte Spočítat. Export byl zrušen.":
        "After changing the inputs, run the calculation first. Export was cancelled.",
    "vstupy se během výpočtu změnily – přepočítejte":
        "inputs changed during the calculation — recalculate",
    "Výsledek nebyl převzat, protože se během výpočtu změnily vstupy.":
        "The result was discarded because the inputs changed during the calculation.",
    "VAROVÁNÍ: obálka je neúplná; nevyhodnocené kombinace: ":
        "WARNING: the envelope is incomplete; unevaluated combinations: ",
    "min RF podél nosníku (obálka přes %d kombinací)":
        "minimum RF along beam (envelope of %d combinations)",
    "min(Re,Rm)": "min(Re,Rm)",
    "Velikost písma:": "Font size:",
    "Tip: opakovaný klik na Max cykluje mezi špičkami veličiny.":
        "Tip: repeated clicks on Max cycle through the peaks of the quantity.",
    "špička %d/%d |%s|": "peak %d/%d |%s|",
    "Profil uložen do uživatelské knihovny: ": "Profile saved to user library: ",
    "Profil publikován do sdílené knihovny: ": "Profile published to shared library: ",
    # kontrolní body
    "Kontrolní body": "Control points",
    "Volitelné řezy, ve kterých se vypíšou výsledky "
    "(karta Výsledky + export). Nemění výpočet.":
        "Optional sections where results are reported "
        "(Results tab + export). They do not change the analysis.",
    "název": "name",
    "(volitelné)": "(optional)",
    "+ Přidat bod": "+ Add point",
    # textový protokol (report.py)
    "BEAMER – PROTOKOL STATICKÉ ANALÝZY NOSNÍKU": "BEAMER – BEAM STATIC ANALYSIS REPORT",
    "NOSNÍK": "BEAM",
    "Délka L": "Length L",
    "Teorie": "Theory",
    "Dodatečný součinitel": "Additional factor",
    "zatížení = početní/ultimate": "loads = ultimate",
    "Podpory:": "Supports:",
    "úhel": "angle",
    "Klouby:": "Hinges:",
    "Zatížení:": "Loads:",
    "ÚSEKY NOSNÍKU": "BEAM SEGMENTS",
    "délka": "length",
    "Průřez:": "Cross-section:",
    "Kritický řez": "Critical section",
    "VNITŘNÍ ÚČINKY (extrémy)": "INTERNAL FORCES (extremes)",
    "REAKCE": "REACTIONS",
    "POSOUZENÍ (RF = reserve factor, ≥ 1 vyhovuje)":
        "ASSESSMENT (RF = reserve factor, ≥ 1 passes)",
    "Plasticita: ZAP": "Plasticity: ON",
    "celý nosník": "whole beam",
    "KONTROLNÍ BODY": "CONTROL POINTS",
    "Chyba": "Error",
    "VVÚ v jednom grafu": "Diagrams in one chart",
    "Průřez a napjatost": "Cross-section & stress",
    "Posouzení (RF)": "Assessment (RF)",
    # karta Report (hodnoty ve zvoleném řezu)
    "Report": "Report",
    "Souřadnice x [mm]:": "Coordinate x [mm]:",
    "Zobrazit": "Show",
    "Max |V|": "Max |V|",
    "Max |M|": "Max |M|",
    "Max |Mk|": "Max |Mk|",
    "Kritický (min RF)": "Critical (min RF)",
    "Spusťte výpočet (Spočítat) a zvolte řez.":
        "Run the analysis (Calculate) and pick a section.",
    "Výsledek není k dispozici (nosník nestabilní?).":
        "No result available (unstable beam?).",
    "Výsledek není k dispozici.": "No result available.",
    "Řez": "Section",
    "— Vnitřní účinky —": "— Internal forces —",
    "— Průřez v řezu —": "— Cross-section at x —",
    "— Napětí —": "— Stress —",
    "— Materiál / posouzení —": "— Material / assessment —",
    "materiál": "material",
    "w (průhyb) [mm]": "w (deflection) [mm]",
    "φ (ohyb. pootočení) [°]": "φ (bending rotation) [°]",
    "θ (torzní pootočení) [°]": "θ (torsional rotation) [°]",
    "změněno – stiskněte Spočítat": "changed – press Calculate",
    "Nelze načíst: ": "Cannot load: ",
    "Importovat Ministatik (*.nos)…": "Import Ministatik (*.nos)…",
    "Importováno z Ministatik: ": "Imported from Ministatik: ",
    "Nelze uložit: ": "Cannot save: ",
    "Nelze exportovat: ": "Cannot export: ",
    "Uloženo: ": "Saved: ",
    "Protokol uložen: ": "Report saved: ",
    "Obrázek uložen: ": "Image saved: ",
    # plots
    "Schéma nosníku": "Beam scheme",
    "axonometrie": "axonometry",
    "Axonometrie": "Axonometry",
    "Prostorové (axonometrické) schéma – ukáže obě ohybové roviny naráz "
    "(svislé Fz/q i vodorovné Fy/Mz, krut) a 3D deformovaný tvar.\n"
    "Vhodné pro biaxiální (mimorovinné) zatížení; boční pohled zůstává "
    "přesnější pro čistě svislé úlohy.":
        "Spatial (axonometric) scheme – shows both bending planes at once "
        "(vertical Fz/q and horizontal Fy/Mz, torsion) and the 3D deformed shape.\n"
        "Suited to biaxial (out-of-plane) loading; the side view stays more "
        "accurate for purely vertical problems.",
    "N – osová síla [N]": "N – axial force [N]",
    "V – posouvající síla [N]": "V – shear force [N]",
    "M – ohybový moment [N·mm]": "M – bending moment [N·mm]",
    "Mk – kroutící moment [N·mm]": "Mk – torsional moment [N·mm]",
    "w – průhyb [mm]": "w – deflection [mm]",
    "φ – pootočení [rad]": "φ – rotation [rad]",
    "Bez výsledku": "No result",
    "Náhled zadání – stiskněte Spočítat pro VVÚ":
        "Input preview – press Calculate for diagrams",
    "Neplatný průřez": "Invalid cross-section",
    "střed smyku": "shear centre",
    "Bez průřezu": "No cross-section",
    "z [mm od těžiště]": "z [mm from centroid]",
    "Napjatost": "Stress",
    "Bez dat": "No data",
    "Rezervní faktor podél nosníku": "Reserve factor along beam",
    "  (osa oříznuta)": "  (axis clipped)",
    "RF (ořez 10)": "RF (clipped 10)",
    "Vnitřní účinky": "Internal forces",
    "Síly [N]": "Forces [N]",
    "Momenty [N·mm]": "Moments [N·mm]",
    "Průhyb w [mm]": "Deflection w [mm]",
    "Pootočení φ [rad]": "Rotation φ [rad]",
    # dialog průřezu
    "Editor průřezu": "Cross-section editor",
    "Typ a rozměry": "Type and dimensions",
    "Neplatný průřez:": "Invalid cross-section:",
    "Spočítat (FEM)": "Compute (FEM)",
    "FEM přepočteno (přesné IT, Iω, střed smyku).":
        "FEM recomputed (exact IT, Iω, shear centre).",
    "Předběžné (scanline). Stiskněte Spočítat (FEM) pro přesné hodnoty.":
        "Preliminary (scanline). Press Compute (FEM) for exact values.",
    # poly editor
    "Snap na mřížku 5 mm": "Snap to 5 mm grid",
    "Vymazat vše": "Clear all",
    "L-klik: přidat/táhnout bod · P-klik: smazat bod":
        "L-click: add/drag point · R-click: delete point",
    # nastavení
    "Nastavení": "Settings",
    "Jazyk / Language": "Jazyk / Language",
    "Čeština": "Čeština",
    "English": "English",
    "Formát čísel": "Number format",
    "Fixed (pevný)": "Fixed",
    "Scientific (vědecký)": "Scientific",
    "Desetinná místa:": "Decimal places:",
    "Zavřít": "Close",
    "Změna jazyka se projeví v celém rozhraní.":
        "Language change applies across the whole interface.",
    # knihovna / profily / materiály
    "💾 Do knihovny": "💾 To library",
    "📂 Z knihovny": "📂 From library",
    "💾 Uložit profil": "💾 Save profile",
    "⤓ Import": "⤓ Import",
    "⤒ Export": "⤒ Export",
    "Knihovna": "Library",
    "Materiál uložen do knihovny: ": "Material saved to library: ",
    "(knihovna je prázdná)": "(library is empty)",
    "Uložit profil": "Save profile",
    "Název profilu:": "Profile name:",
    "Profil uložen: ": "Profile saved: ",
    "Import profilu": "Import profile",
    "Export profilu": "Export profile",
    "Nelze importovat: ": "Cannot import: ",
    # knihovna materiálů (živá comba + správce)
    "Projekt": "Project",
    "knihovna": "library",
    "🗂 Knihovna…": "🗂 Library…",
    "Správa knihovny materiálů: nový, duplikovat, upravit, smazat, pořadí":
        "Manage the material library: new, duplicate, edit, delete, reorder",
    "Knihovna materiálů": "Material library",
    "Uživatelská knihovna": "User library",
    "Duplikovat": "Duplicate",
    "Smazat": "Delete",
    "Přidat nový materiál do knihovny": "Add a new material to the library",
    "Kopie vybraného (pak uprav)": "Copy of the selected one (then edit)",
    "Smaže jen z knihovny – projekty mají vlastní kopie":
        "Deletes from the library only – projects keep their own copies",
    "Výš": "Up",
    "Níž": "Down",
    "Posunout v seznamu nahoru (pořadí se ukládá – seskup si např. oceli k sobě)":
        "Move up in the list (the order is saved – e.g. group steels together)",
    "⤓ Převzít z projektu": "⤓ Take from project",
    "Uloží materiál z otevřeného projektu do knihovny":
        "Saves a material from the open project into the library",
    "Publikovat do sdílené…": "Publish to shared…",
    "Změny se ukládají hned. Úprava knihovny nemění materiály už zkopírované "
    "do projektů.":
        "Changes are saved immediately. Editing the library does not change "
        "materials already copied into projects.",
    "Sdílená knihovna (jen pro čtení)": "Shared library (read-only)",
    "Zkopírovat vybraný do uživatelské": "Copy selected to user library",
    "Smazat z knihovny": "Delete from library",
    "Smazat materiál „%s“ z uživatelské knihovny?\nProjekty, které ho už "
    "používají, mají vlastní kopii a nezmění se.":
        "Delete material “%s” from the user library?\nProjects already using "
        "it keep their own copy and will not change.",
    "Nový materiál": "New material",
    " (kopie)": " (copy)",
    "(projekt nemá materiály)": "(project has no materials)",
    "(knihovna je prázdná – přidej „Nový“)": "(library is empty – press “New”)",
    "α (roztažnost):": "α (expansion):",
    "Fcy (tlaková mez kluzu):": "Fcy (compressive yield):",
    "Fsu (mez ve smyku):": "Fsu (shear ultimate):",
    "0 = nezadáno → použije se Re": "0 = not set → Re is used",
    "0 = nezadáno → von Mises z Rm": "0 = not set → von Mises from Rm",
    "Zdroj:": "Source:",
    "Báze hodnot:": "Allowables basis:",
    "původ dat / specifikace": "data origin / specification",
    # knihovna profilů
    "Knihovna profilů": "Profile library",
    "Správa knihovny profilů: nový, duplikovat, upravit, smazat, pořadí":
        "Manage the profile library: new, duplicate, edit, delete, reorder",
    "Nový profil (obdélník – pak uprav)": "New profile (rectangle – then edit)",
    "Otevře editor průřezu": "Opens the cross-section editor",
    "Posunout v seznamu nahoru (pořadí se ukládá – seskup si např. trubky k sobě)":
        "Move up in the list (the order is saved – e.g. group tubes together)",
    "Uloží průřez z otevřeného projektu do knihovny":
        "Saves a cross-section from the open project into the library",
    "Změny se ukládají hned. Úprava knihovny nemění průřezy už zkopírované "
    "do projektů.":
        "Changes are saved immediately. Editing the library does not change "
        "cross-sections already copied into projects.",
    "Smazat profil „%s“ z uživatelské knihovny?\nProjekty, které ho už "
    "používají, mají vlastní kopii a nezmění se.":
        "Delete profile “%s” from the user library?\nProjects already using "
        "it keep their own copy and will not change.",
    "Nový profil": "New profile",
    "(projekt nemá průřezy)": "(project has no cross-sections)",
    "Upravit…": "Edit…",
    "(kopie)": "(copy)",
    "název profilu": "profile name",
    # osový posun / prodloužení
    "u – osový posun (prodloužení) [mm]": "u – axial displacement (elongation) [mm]",
    "u (osový posun) [mm]": "u (axial displacement) [mm]",
    "  celkové prodloužení ΔL: ": "  total elongation ΔL: ",
    # plasticita – vysvětlení
    "  α_pl v řídicím řezu: zadaná %s, uplatněná %s":
        "  α_pl at the critical section: entered %s, applied %s",
    "    (snížena interakcí se smykem / osovou silou – viz THEORY.md)":
        "    (reduced by shear / axial force interaction – see THEORY.md)",
    "    pozn.: řídí mez kluzu – α_pl ovlivňuje jen RF_ultimate":
        "    note: yield governs – α_pl affects RF_ultimate only",
    # varování na nulovou kombinaci
    "Kombinace „%s“ nezahrnuje žádné zatížení (všechny faktory 0) "
    "– otevři ⊞ Load Cases a nastav faktory.":
        "Combination “%s” includes no load (all factors are 0) – open "
        "⊞ Load Cases and set the factors.",
    # obálka – vodorovná rovina (biaxiál)
    "M_z – ohybový moment vodorovný [N·mm] (obálka)":
        "M_z – horizontal bending moment [N·mm] (envelope)",
    "V_y – posouvající síla vodorovná [N] (obálka)":
        "V_y – horizontal shear force [N] (envelope)",
    # vodorovné spojité zatížení
    "q1 (svislé, +nahoru):": "q1 (vertical, +up):",
    "q2 (svislé):": "q2 (vertical):",
    "qy1 (vodorovné, +y):": "qy1 (horizontal, +y):",
    "qy2 (vodorovné):": "qy2 (horizontal):",
    # etapa B: presny smykovy tok + zaobleni koutu
    "τ:": "τ:",
    "konzervativní (|τV|+|τt|)": "conservative (|τV|+|τt|)",
    "přesné 2D pole (FEM)": "exact 2D field (FEM)",
    "zaoblení koutů r": "fillet radius r",
    "  Smyk: přesné 2D pole (Pilkey Ψ/Φ, vektorové skládání s torzí)":
        "  Shear: exact 2D field (Pilkey Ψ/Φ, vector combination with torsion)",
    "  Smyk: konzervativní (Žuravskij, |τ_V|+|τ_t|)":
        "  Shear: conservative (Zhuravskii, |τ_V|+|τ_t|)",
    "    ⚠ Profil má ostrý vnitřní kout (r=0): špička τ v koutě je singulární a závisí na síti – zadej zaoblení r.":
        "    ⚠ The profile has a sharp re-entrant corner (r=0): the τ peak there is singular and mesh-dependent – enter a fillet radius r.",
    # záložka výsledky + zobrazení
    "Výsledky": "Results",
    "Schéma (zadání + reakce)": "Scheme (input + reactions)",
    "Zobrazit průhyb a pootočení": "Show deflection and rotation",
    "deformovaný tvar": "deformed shape",
    "Všechny veličiny jsou nulové": "All quantities are zero",
    # etapa D: lokální boulení a crippling
    "Pole boulení a:": "Buckling bay a:",
    "dlouhá deska": "long plate",
    "Rozteč příčných podpor stěny pro lokální boulení; 0 = konzervativní dlouhá deska.":
        "Spacing of transverse wall supports for local buckling; "
        "0 = conservative long plate.",
    "Lokální stabilita": "Local stability",
    "  Lokální boulení: klasická desková teorie; crippling: empirická metoda "
    "Needham/Gerard, jen pro známou topologii.":
        "  Local buckling: classical plate theory; crippling: empirical "
        "Needham/Gerard method, known topology only.",
    "Lokální boulení: klasická desková teorie; crippling: empirická metoda "
    "Needham/Gerard, jen pro známou topologii.":
        "Local buckling: classical plate theory; crippling: empirical "
        "Needham/Gerard method, known topology only.",
    # 1.43 – zatížení hmotností, měřítko rozhraní
    "+ Hmotnost": "+ Mass",
    "Hmotnost": "Mass",
    "Bodové břemeno zadané hmotností (Fz = −m·g)": "Point mass load (Fz = −m·g)",
    "hmotnost m (nebo):": "mass m (or):",
    "Hmotnost břemene: Fz = −m·g (g = 9.80665 m/s²). Přetížení n zadej faktorem zatěžovacího stavu.":
        "Mass of the item: Fz = −m·g (g = 9.80665 m/s²). Enter load factor n as the load-case factor.",
    "Hmotnost na metr délky: q = −m'·g (tíha dolů).": "Mass per metre of length: q = −m'·g (weight, downward).",
    "Celková hmotnost rozložená rovnoměrně na x1–x2 (q1 = q2 = −M·g/(x2−x1)). Přetížení n zadej faktorem zatěžovacího stavu.":
        "Total mass spread uniformly over x1–x2 (q1 = q2 = −M·g/(x2−x1)). Enter load factor n as the load-case factor.",
    "m'1 hmotnost (nebo):": "m'1 mass (or):",
    "m'2 hmotnost:": "m'2 mass:",
    "celková hmotnost M:": "total mass M:",
    "Měřítko rozhraní": "Interface scale",
    "Zvětší nebo zmenší celé rozhraní nad rámec měřítka Windows (Nastavení → Obrazovka → Měřítko). Projeví se po restartu aplikace.":
        "Enlarges or shrinks the whole interface on top of the Windows scale (Settings → Display → Scale). Takes effect after restart.",
    "Windows: %d %%, celkem: %d %%.": "Windows: %d %%, total: %d %%.",
    "Projeví se po restartu aplikace.": "Takes effect after restarting the application.",
    # vlastní tíha
    "+ Vlastní tíha": "+ Self-weight",
    "Vlastní tíha": "Self-weight",
    "G: vlastní tíha": "G: self-weight",
    "Vlastní tíha nosníku: q = −ρ·A·g po úsecích, z hustoty materiálu a plochy průřezu":
        "Beam self-weight: q = −ρ·A·g per segment, from material density and section area",
    "Hmotnost M = %.3f kg, tíha G = %.2f N": "Mass M = %.3f kg, weight G = %.2f N",
    "Vlastní tíhu nelze spočítat: ": "Self-weight cannot be evaluated: ",
    "q(x) = −ρ·A(x)·g svisle dolů, po úsecích z hustoty materiálu a plochy průřezu (náběh i složený PID). Přepočítá se při každé změně průřezu či materiálu. Přetížení n zadej faktorem zatěžovacího stavu.":
        "q(x) = −ρ·A(x)·g vertically downward, per segment from material density and section area (tapers and composite PIDs included). Re-evaluated on every section or material change. Enter load factor n as the load-case factor.",
    # 1.44 – doplnění chybějících překladů (karty, reporty, editory, DOCX)
    "Poskládej profily z knihovny. Poloha dy,dz je vzájemná mezi profily [mm]; náhled se vztahuje k těžišti sestavy.":
        "Assemble profiles from the library. Position dy,dz is relative between profiles [mm]; the preview refers to the assembly centroid.",
    "+ Přidat profil": "+ Add profile",
    "Poznámka: výpočet je zatím jednomateriálový (geometrie). Materiál částí se uloží pro budoucí vícemateriálový výpočet.":
        "Note: each part keeps its own material; stiffness and stresses are modulus-weighted per material.",
    "Skladba složeného průřezu": "Composite section assembly",
    "Profil": "Profile",
    "Nejdřív přidej průřez s geometrií do knihovny (Průřezy). Typ „přímé zadání“ skládat nejde.":
        "First add a section with geometry to the library (Sections). A “direct” section cannot be assembled.",
    "Přidej alespoň jeden profil.": "Add at least one profile.",
    "Chyba skladby: ": "Assembly error: ",
    "úhel°": "angle°",
    "◆ Graf obálky": "◆ Envelope plot",
    "+ Vše ×1": "+ All ×1",
    "Kopírovat (Excel)": "Copy (Excel)",
    "Řádek OBÁLKA je souhrn přes všechny kombinace, nelze ho zobrazit jako jednu.":
        "The ENVELOPE row summarizes all combinations and cannot be shown as a single one.",
    "Vše ×1": "All ×1",
    "Vytvořeno spojité zatížení.": "Distributed load created.",
    "Generátor spojitého zatížení ze síly": "Distributed load from force",
    "Zadání": "Input",
    "(ruční zadání)": "(manual input)",
    "Zdroj síly:": "Force source:",
    "Síla Fz (+nahoru):": "Force Fz (+up):",
    "Začátek úseku a:": "Range start a:",
    "Konec úseku b:": "Range end b:",
    "Poloha síly x_F:": "Force position x_F:",
    "Typ rozložení:": "Distribution type:",
    "Cílový stav (LC):": "Target load case:",
    "Odstranit původní sílu": "Remove the original force",
    "Generovat": "Generate",
    "Náhled q(x)": "Preview q(x)",
    "Hotovo": "Done",
    "Neplatný úsek: musí být b > a.": "Invalid range: b must be > a.",
    "ⓘ Konce mají opačné znaménko (vyvážení momentu).": "ⓘ The ends have opposite signs (moment balance).",
    "Úsek musí mít b > a.": "The range must have b > a.",
    "Původní síla odstraněna.": "Original force removed.",
    "⚠ Moment se nezachová: těžiště zatížení x̄=%s ≠ x_F=%s.":
        "⚠ Moment not preserved: load centroid x̄=%s ≠ x_F=%s.",
    "výslednice": "resultant",
    "cíl": "target",
    "Ponecháno bodové: ": "Kept as point load: ",
    "Síla": "Force",
    "těžiště": "centroid",
    "Zobrazit zatížení ve schématu": "Show loads in the scheme",
    "Zobrazit podpory a reakce ve schématu": "Show supports and reactions in the scheme",
    "napříč komb.": "all combos",
    "Zobrazit všechna zadaná zatížení bez ohledu na zobrazenou kombinaci (jinak schéma ukazuje jen zatížení z aktivní kombinace, škálovaná faktorem).":
        "Show all defined loads regardless of the displayed combination (otherwise the scheme shows only loads of the active combination, scaled by their factor).",
    "přesné max": "exact max",
    "konzervativní (σ⊕τ)": "conservative (σ⊕τ)",
    "přesné max = skutečné maximum von Mises po řezu (špička σ a τ obecně v různých vláknech)\nkonzervativní = √(σ_max²+3·τ_max²), špičky sečteny na povrchu – pro čepy/šrouby":
        "exact max = true von Mises maximum over the cut (σ and τ peaks generally at different fibres)\nconservative = √(σ_max²+3·τ_max²), peaks added at the surface – for pins/bolts",
    "konzervativní = Žuravskij V·Q/(I·b) a torze sečtené velikostmi\npřesné 2D pole = smykové funkce Ψ/Φ (Pilkey), vektorové skládání s torzí; přesnější u tenkostěnných otevřených profilů, ale vyžaduje FEM průřezu (první výpočet trvá jednotky sekund, pak se cachuje).\nPOZOR: u profilů s OSTRÝM vnitřním koutem (r=0) je špička v koutě singulární a závisí na síti – zadej zaoblení r.":
        "conservative = Zhuravskii V·Q/(I·b) and torsion added by magnitude\nexact 2D field = shear functions Ψ/Φ (Pilkey), vector combination with torsion; more accurate for thin-walled open sections but needs the section FEM (first run takes a few seconds, then it is cached).\nWARNING: for profiles with a SHARP re-entrant corner (r=0) the corner peak is singular and mesh-dependent – enter a fillet radius r.",
    "VVÚ": "Internal forces",
    "Napětí podél nosníku": "Stress along beam",
    "▶ Spočítat vzpěr": "▶ Compute buckling",
    "Vzpěr fáze 2 – stiskni „Spočítat vzpěr“.": "Buckling phase 2 – press “Compute buckling”.",
    "Vzpěr": "Buckling",
    "Naposledy otevřeno": "Recent files",
    "Export protokolu (DOCX)…": "Export report (DOCX)…",
    "(neuložený projekt)": "(unsaved project)",
    "Vymazat seznam": "Clear list",
    "Export protokolu (DOCX)": "Export report (DOCX)",
    "σ_red:": "σ_red:",
    "(žádné)": "(none)",
    "Soubor nenalezen": "File not found",
    "Zobrazená kombinace": "Displayed combination",
    "Nejdřív spočítej výsledky (F5).": "Calculate the results first (F5).",
    "Bez tlakové osové síly – vzpěr se neřeší.": "No compressive axial force – buckling is not evaluated.",
    "▶ (žádná kombinace)": "▶ (no combination)",
    "Vyber kombinaci v Load Cases → Zobrazit vybranou": "Pick a combination in Load Cases → Show selected",
    "Protokol (DOCX) uložen: ": "Report (DOCX) saved: ",
    "Nelze exportovat protokol: ": "Cannot export the report: ",
    "úsek": "segment",
    "Zobrazená kombinace: ": "Displayed combination: ",
    "Tvar vybočení": "Buckling mode shape",
    "Bez tlakové osové síly – vzpěr se neřeší.\n(Nutný tlačený prut; pak stiskni „Spočítat vzpěr“.)":
        "No compressive axial force – buckling is not evaluated.\n(A compressed member is required; then press “Compute buckling”.)",
    "V_z – posouvající síla svislá [N]": "V_z – vertical shear force [N]",
    "V_y – posouvající síla vodorovná [N]": "V_y – horizontal shear force [N]",
    "M_y – ohybový moment (svislá rovina) [N·mm]": "M_y – bending moment (vertical plane) [N·mm]",
    "M_z – ohybový moment (vodorovná rovina) [N·mm]": "M_z – bending moment (horizontal plane) [N·mm]",
    "Tsv – Saint-Venantův moment [N·mm]": "Tsv – Saint-Venant torque [N·mm]",
    "Tω – warpingový moment [N·mm]": "Tω – warping torque [N·mm]",
    "B – bimoment [N·mm²]": "B – bimoment [N·mm²]",
    "Bimoment [N·mm²]": "Bimoment [N·mm²]",
    "Bez výsledku – stiskněte Spočítat": "No result – press Calculate",
    "σ_red – redukované napětí (von Mises) [MPa]": "σ_red – equivalent stress (von Mises) [MPa]",
    "σ – normálové napětí [MPa]": "σ – normal stress [MPa]",
    "τ – smykové napětí [MPa]": "τ – shear stress [MPa]",
    "Žádné kombinace k obálce": "No combinations for the envelope",
    "M – ohybový moment [N·mm] (obálka)": "M – bending moment [N·mm] (envelope)",
    "V – posouvající síla [N] (obálka)": "V – shear force [N] (envelope)",
    "w – průhyb svislý [mm]": "w – vertical deflection [mm]",
    "v – průhyb vodorovný [mm]": "v – horizontal deflection [mm]",
    "θ – torzní pootočení [rad]": "θ – twist [rad]",
    "θ' – deplanace [1/mm]": "θ' – warping [1/mm]",
    "Torze θ [rad]": "Twist θ [rad]",
    "Průřez (kompozit, %d těles)": "Cross-section (composite, %d bodies)",
    "řídí": "governs",
    "L-klik: přidat/táhnout bod · P-klik: smazat · S-klik: posun plátna · kolečko: zoom":
        "Left-click: add/drag point · Right-click: delete · Middle-click: pan · wheel: zoom",
    "+ Tělo": "+ Body",
    "+ Díra": "+ Hole",
    "Smazat aktuální": "Delete current",
    "Vyfitnout pohled": "Fit view",
    "Vymazat aktuální": "Clear current",
    "＋ vloží nový bod na hranu za daný bod (pak ho lze posunout), ✕ bod smaže.":
        "＋ inserts a new point on the edge after the given point (it can then be moved), ✕ deletes the point.",
    "+ Přidat bod na konec": "+ Add point at end",
    "Editovat:": "Edit:",
    "vložit": "insert",
    "Tělo": "Body",
    "Vložit bod za tento (na hranu k dalšímu)": "Insert a point after this one (on the edge to the next)",
    "obrys": "outline",
    "díra": "hole",
    "aplikuje se pouze na ne-ULS zatěžovací stavy": "applied only to non-ULS load cases",
    "  Torze: Vlasov (7 DOF, bráněná/volná deplanace, σw=B·ω/Iω a sekundární τw zahrnuty)":
        "  Torsion: Vlasov (7 DOF, restrained/free warping, σw=B·ω/Iω and secondary τw included)",
    "vnucený posun": "prescribed settlement",
    "vůle": "clearance",
    "VZPĚRNÁ STABILITA (Johnson-Euler, tlačené úseky)": "COLUMN BUCKLING (Johnson-Euler, compressed segments)",
    "(slabá osa I_min, L_vzpěr=μ·L_úseku; fáze 1 – bez interakce s ohybem)":
        "(weak axis I_min, L_buckling=μ·L_segment; phase 1 – no interaction with bending)",
    "INTERAKCE TLAK + OHYB (beam-column, Bruhn)": "COMPRESSION + BENDING INTERACTION (beam-column, Bruhn)",
    "(R_c + R_b/(1−R_c) ≤ 1; RF = 1/R_int, MS = RF−1; jen tlačené úseky)":
        "(R_c + R_b/(1−R_c) ≤ 1; RF = 1/R_int, MS = RF−1; compressed segments only)",
    "VZPĚRNÁ STABILITA – FÁZE 2 (bifurkace soustavy, vlastní čísla)":
        "COLUMN BUCKLING – PHASE 2 (system bifurcation, eigenvalues)",
    "(slabá osa I_min; vzpěrná délka VYPLYNE z okrajových podmínek – bez ručního μ; osové pole z rovnováhy jedné kombinace; podpory drží příčný posun i v rovině vybočení; bez interakce s ohybem)":
        "(weak axis I_min; the buckling length FOLLOWS from the boundary conditions – no manual μ; axial field from the equilibrium of one combination; supports restrain transverse displacement in the buckling plane too; no interaction with bending)",
    "násobitel zatížení do vybočení": "load multiplier to buckling",
    "Teorie ohybu": "Bending theory",
    "Teorie torze": "Torsion theory",
    "bráněná": "restrained",
    "volná": "free",
    "obálka přes všechny kombinace": "envelope over all combinations",
    "zobrazená kombinace": "displayed combination",
    "deplanace": "warping",
    "silná osa I_max": "strong axis I_max",
    "řídí slabá osa": "weak axis governs",
    "BEAMER – Protokol statické analýzy nosníku": "BEAMER – Beam static analysis report",
    "1  Nosník a model": "1  Beam and model",
    "k / Δ": "k / Δ",
    "2  Úseky a průřezy": "2  Segments and sections",
    "popis": "description",
    "průřez": "section",
    "3  Vnitřní účinky (extrémy) a reakce": "3  Internal forces (extremes) and reactions",
    "4  Posouzení (RF = reserve factor, ≥ 1 vyhovuje)": "4  Assessment (RF = reserve factor, ≥ 1 passes)",
    "veličina": "quantity",
    "min": "min",
    "max": "max",
    "jednotka": "unit",
    "Vzpěrná délka vyplývá z okrajových podmínek (bez ručního μ); slabá osa I_min; osové pole z rovnováhy jedné kombinace.":
        "The buckling length follows from the boundary conditions (no manual μ); weak axis I_min; axial field from the equilibrium of one combination.",
    "Vzpěrná stabilita (Johnson-Euler, tlačené úseky)": "Column buckling (Johnson-Euler, compressed segments)",
    "Vzpěrná stabilita – fáze 2 (bifurkace soustavy, vlastní čísla)":
        "Column buckling – phase 2 (system bifurcation, eigenvalues)",
    "Interakce tlak + ohyb (beam-column, Bruhn)": "Compression + bending interaction (beam-column, Bruhn)",
    "R_c + R_b/(1−R_c) ≤ 1; RF = 1/R_int, MS = RF−1.": "R_c + R_b/(1−R_c) ≤ 1; RF = 1/R_int, MS = RF−1.",
    "Import": "Import",
    "Kompozit: %d těles – vyhodnocováno jako celek\n": "Composite: %d bodies – evaluated as a whole\n",
    "Chyba importu": "Import error",
    "Načteno": "Loaded",
    "Nelze načíst .rez:\n": "Cannot read .rez:\n",
    "Podle systému": "System",
    "Šedý": "Grey",
    "Tečka (1.5)": "Point (1.5)",
    "Čárka (1,5)": "Comma (1,5)",
    "Desetinný oddělovač": "Decimal separator",
    "Platí v programu, v kopírovaném textu i v uložených protokolech a obrázcích. CSV má vždy tečku. Do polí jde napsat obojí.":
        "Applies to the program, copied text and saved reports and pictures. CSV always uses a point. Either can be typed into fields.",
    "Světlý": "Light",
    "Tmavý": "Dark",
    "Vzhled": "Theme",
    "Tvary se skládají shora dolů. První tvar přidává, další upravují (sjednocení/rozdíl/průnik). Poloha y,z je poloha středu tvaru [mm] v soustavě náhledu: počátek (0,0) je osový kříž, těžiště výsledku je vyznačeno zvlášť (červený křížek). U obdélníku je navíc úhel.":
        "Shapes are combined top to bottom. The first shape adds, the others modify (union/difference/intersection). Position y,z is the shape centre [mm] in the preview frame: the origin (0,0) is the axis cross, the resulting centroid is marked separately (red cross). Rectangles also have an angle.",
    "＋ Obdélník": "＋ Rectangle",
    "＋ Kruh": "＋ Circle",
    "Tvar": "Shape",
    "Operace": "Operation",
    "š / ⌀": "w / ⌀",
    "v": "h",
    "(vlastní – inline)": "(custom – inline)",
    "Teorie ohybu:": "Bending theory:",
    "Saint-Venant zachovává dosavadní model GJ. Vlasov přidává deplanaci, bimoment a warpingové napětí; vyžaduje přesný FEM průřezu.":
        "Saint-Venant keeps the existing GJ model. Vlasov adds warping, bimoment and warping stress; it requires the exact section FEM.",
    "Teorie torze:": "Torsion theory:",
    "Průřezy (knihovna)": "Sections (library)",
    "Pojmenované průřezy k opakovanému použití. Úsek i PID je vybírají; úprava se propíše všude.":
        "Named sections for reuse. Segments and PIDs pick them; an edit propagates everywhere.",
    "+ Přidat průřez": "+ Add section",
    "název průřezu": "section name",
    "Natočení:": "Rotation:",
    "Složené z profilů (skladba)": "Composed of profiles (assembly)",
    "Součinitel vzpěrné délky μ: kloub-kloub 1.0, vetknutí-volný 2.0, vetknutí-kloub 0.7, vetknutí-vetknutí 0.5":
        "Buckling length factor μ: pinned-pinned 1.0, fixed-free 2.0, fixed-pinned 0.7, fixed-fixed 0.5",
    "Vzpěr μ:": "Buckling μ:",
    "Smazat podporu": "Delete support",
    "tuhá = drží na místě; vůle = volný pohyb ±hodnota, pak dosedne (kontakt); posun = vnucený pokles [mm]":
        "rigid = held in place; clearance = free movement ±value, then contact; settlement = prescribed displacement [mm]",
    "↦ Generovat spojité ze síly…": "↦ Generate distributed from force…",
    "↹ Spojité z křivky (text x,q)…": "↹ Distributed from curve (text x,q)…",
    "Spojité zatížení z křivky (x, q)": "Distributed load from curve (x, q)",
    "Křivka zatížení": "Load curve",
    "Vlastnosti průřezu": "Section properties",
    "Napětí v řezu": "Stress at the cut",
    "VVÚ (extrémy)": "Internal forces (extremes)",
    "Posouzení (celý nosník)": "Assessment (whole beam)",
    "Materiály": "Materials",
    "Průřezy": "Sections",
    "Podpory a klouby": "Supports and hinges",
    "Kontrolní body a součinitel": "Control points and factor",
    "(zatím prázdné – přidej průřez, nebo použij → knihovna u úseku)":
        "(empty so far – add a section, or use → library on a segment)",
    "Nelze smazat": "Cannot delete",
    "Tento průřez používá některý úsek nebo PID.": "This section is used by a segment or PID.",
    "→ knihovna": "→ library",
    "Přidat tento průřez do knihovny a odkázat na něj": "Add this section to the library and link to it",
    "Upravit skladbu…": "Edit assembly…",
    "Duplikovat PID": "Duplicate PID",
    "Duplikovat úsek": "Duplicate segment",
    "x:": "x:",
    "typ:": "type:",
    "Tuhost svislé pružiny k_z [N/mm] – měkčí = menší reakce": "Vertical spring stiffness k_z [N/mm] – softer = smaller reaction",
    "3D vazby:": "3D restraints:",
    "Soubor musí obsahovat aspoň 2 dvojice (x, q). Dvě čísla na řádek, oddělené mezerou/tab/středníkem (desetinná tečka i čárka); # nebo ; = komentář.":
        "The file must contain at least 2 (x, q) pairs. Two numbers per line separated by space/tab/semicolon (decimal point or comma); # or ; = comment.",
    "Načteno %d bodů → %d spojitých úseků.\nVýslednice R = %.1f N.":
        "Loaded %d points → %d distributed pieces.\nResultant R = %.1f N.",
    "Fz (svislá, +nahoru):": "Fz (vertical, +up):",
    "Fy (vodorovná):": "Fy (horizontal):",
    "Úhel příčné síly od svislé dolů (0° = dolů, 90° = ve směru +Fy). Velikost + úhel se přepočtou na Fy, Fz.":
        "Angle of the transverse force from vertical down (0° = down, 90° = towards +Fy). Magnitude + angle are converted to Fy, Fz.",
    "│F│ příčná (nebo):": "│F│ transverse (or):",
    "úhel od svislé [°]:": "angle from vertical [°]:",
    "↦ Nahradit spojitým…": "↦ Replace with distributed…",
    "Duplikovat zatížení": "Duplicate load",
    "Skladba: %d profil(ů) z knihovny. Materiál a polohu zadáš v okně skladby.":
        "Assembly: %d profile(s) from the library. Set material and position in the assembly window.",
    "úhel:": "angle:",
    "tuhost k_z:": "stiffness k_z:",
    "tuhost k_y:": "stiffness k_y:",
    "vazba:": "restraint:",
    "⚠ Posouzení není dostupné": "⚠ Assessment not available",
    "(stiskněte Spočítat)": "(press Calculate)",
    "Průřez B (konec náběhu):": "Section B (taper end):",
    "Nelze číst soubor: ": "Cannot read file: ",
    "My (kolem y):": "My (about y):",
    "Mz (kolem z):": "Mz (about z):",
    "Složený průřez – napětí per materiál (σ, τ, σ_red):": "Composite section – stress per material (σ, τ, σ_red):",
    "  — per materiál (σ / τ / σ_red) —": "  — per material (σ / τ / σ_red) —",
    "  ⚠ FEM pole selhalo – jen normálové σ (τ=0)!": "  ⚠ FEM field failed – normal σ only (τ=0)!",
    "  σ_red = konzervativní σ⊕τ (špičky sečteny)": "  σ_red = conservative σ⊕τ (peaks added)",
    "  Důvod": "  Reason",
    "  σ a τ jsou špičky v různých vláknech": "  σ and τ peaks are at different fibres",
    "ΔT [°C]:": "ΔT [°C]:",
    "gradient ΔT [°C]:": "gradient ΔT [°C]:",
    "ΔT = rovnoměrný ohřev → osová dilatace (pnutí jen při vazbě). Gradient = teplota horního vlákna − dolního → křivost/ohyb (napětí jen při vazbě; α z materiálu).":
        "ΔT = uniform heating → axial expansion (stress only when restrained). Gradient = top fibre minus bottom fibre temperature → curvature/bending (stress only when restrained; α from the material).",
    "stěna": "wall",
    "+ Teplota": "+ Thermal",
    "horní pásnice vlevo": "top flange left",
    "horní pásnice vpravo": "top flange right",
    "dolní pásnice vlevo": "bottom flange left",
    "dolní pásnice vpravo": "bottom flange right",
    "pásnice vlevo": "flange left",
    "pásnice vpravo": "flange right",
    "levá pásnice": "left flange",
    "pravá pásnice": "right flange",
    "stojina": "web",
    "spodní stojina": "bottom web",
    "svislé rameno": "vertical leg",
    "vodorovné rameno": "horizontal leg",
    "pružina": "spring",
    "tuhá": "rigid",
    "posun": "settlement",
    "Lichoběžník (zachovat moment)": "Trapezoid (preserve moment)",
    "Konstantní (jen výslednice)": "Uniform (resultant only)",
    "Trojúhelník (vrchol u síly)": "Triangle (peak at the force)",
    "Přímé zadání (A, Iy, Iz, IT)": "Direct input (A, Iy, Iz, IT)",
    "Konstrukční tvar (boolean)": "Constructed shape (boolean)",
    "LC1 – Provozní": "LC1 – Service",
    "Kombi 1": "Combo 1",
    "Spojité zatížení": "Distributed load",
    # karty Výsledky a Průřez
    "Teplota": "Thermal",
    "torze": "torsion",
    "Klik ukáže hodnoty v tomto místě na kartách Výsledky a Průřez.":
        "Click to show the values at this point on the Results and Section tabs.",
    "Nestabilní soustava (mechanismus / nedostatečné podepření).":
        "Unstable system (mechanism / insufficient supports).",
    "Nestabilní axiální mód: chybí axiální vazba.":
        "Unstable axial mode: axial restraint is missing.",
    "Nestabilní torzní mód: chybí torzní vazba.":
        "Unstable torsional mode: torsional restraint is missing.",
    "Nestabilní vodorovný ohybový mód: chybí 3D vazba podpory.":
        "Unstable lateral bending mode: 3D support restraint is missing.",
    "Neplatný průřez.": "Invalid cross-section.",
    "Přehled": "Overview",
    "Celý protokol": "Full report",
    "Kopírovat vše": "Copy all",
    "Průřez v tomto místě →": "Section at this point →",
    "i charakteristiky průřezu": "include section properties",
    "⚑ Kritický řez (celý nosník)": "⚑ Critical section (whole beam)",
    "Zadané místo": "Chosen point",
    "EXTRÉMY": "EXTREMES",
    "hodnota": "value",
    "nulové:": "zero:",
    "V MÍSTĚ x": "AT x",
    "CELÝ NOSNÍK": "WHOLE BEAM",
    "Podpora": "Support",
    "w (průhyb)": "w (deflection)",
    "v (vodorovně)": "v (horizontal)",
    "u (osově)": "u (axial)",
    "φ (pootočení)": "φ (rotation)",
    "θ (zkroucení)": "θ (twist)",
    "RF vzpěr": "RF buckling",
    "RF tlak + ohyb": "RF beam-column",
    "Posouzení není dostupné": "Assessment not available",
    "lokální boulení": "local buckling",
    "řez vyhovuje": "section passes",
    "řez nevyhovuje": "section FAILS",
    "rozhoduje": "governed by",
    "nejhorší místo nosníku": "worst point of the beam",
    "ZATÍŽENÍ ŘEZU": "SECTION LOADS",
    "NAPĚTÍ": "STRESS",
    "REZERVNÍ FAKTOR": "RESERVE FACTOR",
    "RF lokální boulení": "RF local buckling",
    "RF řídicí": "RF governing",
    "CHARAKTERISTIKY PRŮŘEZU": "SECTION PROPERTIES",
    "těžiště yT": "centroid yT",
    "těžiště zT": "centroid zT",
    "střed smyku z_SC": "shear centre z_SC",
}


def tr(s: str) -> str:
    if SETTINGS.language == "en":
        return EN.get(s, s)
    return s
