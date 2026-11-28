from dataclasses import replace
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.domain.blueprint import LlmBeat, LlmBlueprint, blueprint_problems, blueprint_to_json
from media_house.modules.production_project.domain.facts import products
from media_house.modules.production_project.infrastructure.sqlite_store import SqliteProjectStore
from media_house.shared.filesystem.paths import AppPaths
home = AppPaths.for_user().data_dir
projects = ProjectCatalog(SqliteProjectStore(home / "production_project.db"), SystemClock())
pid = next(s.project_id for s in projects.list() if s.title == "Pyroteam-Store Bestell-Video")
def B(n, fn, covers, q, reveal, emo, inten, bridge, opens=(), closes=()):
    return LlmBeat(f"S{n:02d}", fn, tuple(covers), q, reveal, emo, inten, tuple(opens), tuple(closes), bridge)
beats = (
 B(1,"hook",["Albert Candy Mountain"],"Reichen 500 € für eine komplette Silvester-Show?","Allein der Albert Candy Mountain kostet 84,00 € netto; 29 Artikel in 37 Packungen warten im Warenkorb.","neugier",4,"Erst klären wir, wo bestellt wird und wie wir sparen.",("L1: Reichen 500 € für eine komplette Silvester-Show?","L2: Ist der Candy Mountain das Finale wert?")),
 B(2,"context",[],"Wo wird bestellt, und wie rechnet das Video?","Shop pyroteam-store.de, Abholung in Grevenbroich, alle Preise netto, Rabattcode 5MESCYT, Gesamtbetrag 505,75 € inklusive Steuern.","ernst",2,"Dann packen wir den Warenkorb aus, Artikel für Artikel."),
 B(3,"product",["Albert Alpha","Aeon","Aidos","Asoka"],"Was taugen Batterien für ein paar Euro?","Je ca. 3,32 € netto, 7 Schuss, ca. 0,47 € pro Schuss.","humor",3,"Ob billig auch gut ist, zeigen die nächsten Artikel.",("L3: Welche Artikel sind Geheimtipp, welche Falle?",)),
 B(4,"product",["Pyroland Schrreckschrauben","Pyroland Crackling Beam","Lesli Tweet Tweet Boom!","Blackboxx Pyrodrohne","Argento Rauchbombe Pink 38 mm","Blackboxx Tape Match 15 m"],"Welche Spaß-Artikel stecken im Warenkorb?","Die Namen sind selbst Comedy; kleine Beträge, die sich summieren; Tape Match als Zubehör.","humor",3,"Jetzt wird es laut und teuer."),
 B(5,"product",['Funke Superböller 2 Tiger Bomb "Schinken"'],"Ist der zweitgrößte Posten sein Geld wert?","62,98 € netto für 80 Böller; Candy Mountain und Superböller sind zusammen etwa ein Drittel des Budgets.","überraschung",3,"Was, wenn der Schinken zu wuchtig ist?"),
 B(6,"product",["Funke Honey Badger 5er","Funke Blauer Berber 20er","Argento Titanball groß 3er"],"Gibt es handlichere Knall-Artikel?","Drei kleinere Packungen mit Preis netto; der Titanball öffnet sich zu einer Funkenwolke.","skepsis",2,"Jetzt geht es vom Boden in die Luft."),
 B(7,"comparison",["Argento Shellrockets 38 mm"],"Lohnt sich ein Raketensortiment gegen Batterien?","Ca. 2,65 € pro Rakete: deutlich teurer als jede Batterie im Korb.","ernst",2,"Jetzt kommt das Mittelfeld der Show."),
 B(8,"product",["Argento Nobile","Smaragd","Agathia","Mephisto"],"Wie füllen wir die Show, ohne das Budget zu sprengen?","Zehn Schuss für unter sechs Euro netto; die Zehner-Batterien sind das Rückgrat der Setlist.","neugier",3,"Jetzt kommen die Dreizehner."),
 B(9,"product",["Argento Harlekin","Orchid","Hysteria","Medusa"],"Welche mittlere Batterie ist ihr Geld wert?","Gleiche Schusszahl, sehr verschiedene Preise; Hysteria ca. 1,29 € pro Schuss ist die teuerste mittlere Batterie.","skepsis",3,"Die Antwort kommt als Prognose am Ende."),
 B(10,"product",["Albert Cosmic Chicken","Blackboxx Nexus","Veronica"],"Was bringen die restlichen mittleren Batterien?","Cosmic Chicken (2×), Nexus mit Crackling, Veronica als dritte Dreizehner-Batterie.","humor",3,"Jetzt kommen die großen Batterien."),
 B(11,"product",["Argento Marina","Argento Nebula"],"Reichen 25 Schuss pro Batterie als Aufbau zum Finale?","Marina und Nebula mit je 25 Schuss als Vor-Höhepunkt.","spannung",4,"Jetzt kommt das Finale."),
 B(12,"product",["Albert Candy Mountain"],"Ist der Candy Mountain das Finale wert?","100 Schuss, ca. 0,84 € pro Schuss, der Artikel mit dem höchsten Preis im Warenkorb.","stolz",5,"Wie viel haben wir insgesamt ausgegeben?",(),("L2",)),
 B(13,"callback",[],"Wer ist Geheimtipp, wer Falle?","Prognose nach Preis pro Schuss: Albert-Minis gegen Hysteria und Shellrockets; als Prognose gekennzeichnet, nicht als Fakt.","skepsis",4,"Bevor die Show läuft, rechnen wir ab.",(),("L3",)),
 B(14,"comparison",[],"Reichen 500 € wirklich?","Fast: 505,75 € inklusive Steuern, 500,00 € Guthaben, 5,73 € offen laut Warenkorb.","überraschung",4,"Noch ein ernstes Wort, dann die Pflichtangaben.",(),("L1",)),
 B(15,"cta",[],"Wo gibt es das alles, und was ist zu beachten?","Sicherheit und Recht (Erwachsene, 29.–31.12. Verkauf, Abbrennen nur an Silvester/Neujahr), Shop-URL, Code 5MESCYT, Aufruf zum Kommentar.","ernst",2,""),
)
plan = LlmBlueprint(
 "Ich rechne nach, ob 500 € für eine komplette Silvester-Show reichen: 29 Artikel, 37 Packungen, ein Finale.",
 "Wer bis zum Ende bleibt, bekommt die ehrliche Endabrechnung: netto, mit Rabattcode, mit Steuern, und eine Prognose, die später überprüft wird.",
 "Reichen 500 € für eine komplette Silvester-Show?",
 "Setlist und Budget-Zähler: Jeder Artikel hat eine Rolle (Aufbau bis Finale Candy Mountain), alle Preise laufen netto mit; am Ende stehen die Endabrechnung und eine Prognose nach Preis pro Schuss.",
 "505,75 € inklusive Steuern bei 500 € Guthaben: Die Frage wird ehrlich mit „fast“ beantwortet, die Prognose wird in Teil 2 überprüft.",
 beats)
names = [r.name for r in products(projects.get(pid).value.facts)]
probs = blueprint_problems(plan, names)
print("problems:", probs)
if not probs:
    projects.update(pid, lambda p: replace(p, blueprint=blueprint_to_json(plan)), audit=("set_blueprint", "revised to match the final script"))
    print("blueprint stored:", len(beats), "scenes")
