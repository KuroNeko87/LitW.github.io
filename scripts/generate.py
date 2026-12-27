#!/usr/bin/env python3
"""Rebuilds every reference table of the website from the pack itself.

    python3 scripts/generate.py --workspace <pack workspace> --jars <folder with the installed mod jars> --vanilla <game data> --forge <forge data>

The workspace and the jars are private and never part of this repository. Only facts leave them: names, numbers, short
labels and our own notes. No textures, models, code, structure files or texts of other mods are written.
Output: public/data/*.json (read by the tables) and src/generated/*.json (read when the site is built).
"""
import argparse, collections, csv, glob, hashlib, io, json, os, re, subprocess, sys, tomllib, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = argparse.ArgumentParser(); [A.add_argument("--" + x, required=True) for x in ("workspace", "jars", "vanilla", "forge")]; A = A.parse_args()
W = os.path.abspath(A.workspace); sys.path.insert(0, W + "/tools"); from pack import Pack
PUB, GEN = ROOT + "/public/data/", ROOT + "/src/generated/"; [os.makedirs(d, exist_ok=True) for d in (PUB, GEN)]
rj = lambda f: json.load(open(W + "/" + f, encoding="utf-8")); rc = lambda f: list(csv.DictReader(open(W + "/reports/" + f, encoding="utf-8-sig")))
REWILDED_COMMIT = "4e7ef43"  # the release list of Rewilded 0.5.8 in the workspace's history
NEW_UNINTEGRATED = set()  # ids of mods that are installed but not joined to the pack yet

def table(name, title, columns, rows, note=""):
    """columns: (key, label, options). Options: n = number, f = filter list, t = tags (list), l = link key"""
    rows = [[r.get(c[0]) if r.get(c[0]) not in ("", [], None) else None for c in columns] for r in rows]
    json.dump({"title": title, "note": note, "columns": [{"key": c[0], "label": c[1], **{o: 1 for o in (c[2] if len(c) > 2 else "")}} for c in columns], "rows": rows}, open(PUB + name + ".json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    COUNT[name] = len(rows); print(f"{name:14}{len(rows):6}")
COUNT = {}

# ------------------------------------------------------------------ mods
hand = collections.OrderedDict()
for l in open(ROOT + "/data/mods.txt", encoding="utf-8"):
    if l.startswith("#") or not l.strip(): continue
    q = [x.strip() for x in l.rstrip("\n").split("|")]; assert q[0] not in hand, "twice: " + q[0]
    if len(q) == 4: q.insert(3, "")
    if len(q) != 5: sys.exit("mods.txt: " + l)
    hand[q[0]] = dict(project=q[1], category=q[2], also=[x.strip() for x in q[3].split(",") if x.strip()], summary=q[4])
rew = json.loads(subprocess.run(["git", "-C", W, "show", REWILDED_COMMIT + ":release/manifest.json"], capture_output=True, check=True).stdout)
rew = {f["path"][5:] for f in rew["files"] if f["path"].startswith("mods/")}
authors = lambda d, m: re.sub(r"\s+", " ", re.sub("§.", "", ", ".join(x) if isinstance(x := (m.get("authors") or d.get("authors") or ""), list) else str(x))).strip(" ,.")
inv = {j["jar"]: j for j in rj("reports/mod_inventory.json")}
mods, adv_ids, nested = {}, set(), collections.Counter()
def read_toml(z):
    try: return tomllib.loads(z.read("META-INF/mods.toml").decode("utf-8-sig", "ignore"))
    except KeyError: return None
def add(jar, z, editions):
    d = read_toml(z); man = z.read("META-INF/MANIFEST.MF").decode("utf8", "ignore") if "META-INF/MANIFEST.MF" in z.namelist() else ""
    inner = [n for n in z.namelist() if n.startswith("META-INF/jarjar/") and n.endswith(".jar")]
    if d is None: m = {"modId": "kotlinforforge", "displayName": "Kotlin for Forge", "version": re.search(r"-([\d.]+)-", jar)[1], "authors": "thedarkcolour"}; d = {"license": "LGPL-2.1"}
    else: m = d["mods"][0]
    i, v = m["modId"], str(m.get("version", ""))
    if "$" in v or not v: x = re.search(r"Implementation-Version: *(\S+)", man); v = x[1] if x else "not stated"
    links = [str(x) for x in (m.get("displayURL"), d.get("issueTrackerURL"), m.get("issueTrackerURL")) if x]; src = next((re.match(r"https?://(?:www\.)?(github\.com|gitlab\.com|codeberg\.org)/[^/]+/[^/?#]+", x)[0] for x in links if re.match(r"https?://(?:www\.)?(github\.com|gitlab\.com|codeberg\.org)/(?!groups)[^/]+/[^/?#]+", x)), None)
    if src and "issue" in src.rsplit("/", 1)[1]: src = None
    deps = d.get("dependencies", {}); deps = [y for l in (deps.values() if isinstance(deps, dict) else [deps]) for y in (l if isinstance(l, list) else [])]
    lic = re.sub(r"\s+", " ", str(d.get("license") or "")).strip(); lic = {"": None, "Not specified": None}.get(lic, lic)
    if i not in hand: sys.exit(f"{i} ({jar}) has no line in data/mods.txt")
    h = hand[i]; p = h["project"].split(); page = {"m": "https://modrinth.com/mod/", "c": "https://www.curseforge.com/minecraft/mc-mods/"}[p[0]] + p[1] if len(p) == 2 else next((x for x in links if "curseforge.com" in x or "modrinth.com" in x), None)
    name = {"kaledelights_compat": "Kaledelights Compat"}.get(i) or re.sub("§.", "", str(m.get("displayName") or i)).strip()
    mods[i] = dict(id=i, name=name, version=v, authors=authors(d, m) or None, page=page, source=src, licence=(lic[:80] if lic else None), category=h["category"], also=h["also"], editions=editions, summary=h["summary"], needs=sorted({y.get("modId") for y in deps if y.get("mandatory") and y.get("modId") not in ("forge", "minecraft", "java", i)}), bundles=len(inner), status="new" if i in NEW_UNINTEGRATED else None)
adv_jars = [j for j in sorted(glob.glob(A.jars + "/*.jar")) if "litw_integration" not in j]; have = {os.path.basename(j) for j in adv_jars}
for j in adv_jars: add(os.path.basename(j), zipfile.ZipFile(j), (["Rewilded"] if os.path.basename(j) in rew else []) + ["Adventure"])
extra = {"Chunky-1.3.146.jar": "chunky", "backported-wolves-regions-unexplored-compat-2.0.jar": "backported_wolves_regions_unexplored_compat"}
left = {j for j in rew - have if "litw_integration" not in j}; assert left == set(extra), left
for j, i in extra.items():
    v = inv.get(j, {}).get("mods") or [{"id": i, "name": "Chunky" if i == "chunky" else "Backported Wolves: Regions Unexplored Compat", "version": re.search(r"-([\d.]+)\.jar", j)[1], "license": None}]; h = hand[i]; p = h["project"].split()
    mods[i] = dict(id=i, name=v[0]["name"], version=v[0]["version"], authors="pop4959" if i == "chunky" else None, page="https://modrinth.com/mod/" + p[1] if len(p) == 2 else None, source="https://github.com/pop4959/Chunky" if i == "chunky" else None, licence=v[0].get("license"), category=h["category"], also=h["also"], editions=["Rewilded"], summary=h["summary"], needs=[], bundles=0, status=None)
h = hand["litw_integration"]; mods["litw_integration"] = dict(id="litw_integration", name="LitW Integration", version="0.7.0 (Adventure), 0.5.8 (Rewilded)", authors="KuroNeko87", page=None, source=None, licence="Not published", category=h["category"], also=[], editions=["Rewilded", "Adventure"], summary=h["summary"], needs=[], bundles=0, status=None)
assert not (set(hand) - set(mods)), set(hand) - set(mods)
integ = json.load(open(ROOT + "/data/integrations.json", encoding="utf-8")) if os.path.exists(ROOT + "/data/integrations.json") else []
conf = json.load(open(ROOT + "/data/configuration.json", encoding="utf-8")) if os.path.exists(ROOT + "/data/configuration.json") else []
for m in mods.values():
    m["integrations"] = [{"id": x["id"], "name": x["name"]} for x in integ if m["id"] in x["mods"]]; m["configuration"] = [{"setting": x["setting"], "now": x["now"], "why": x["why"]} for x in conf if m["id"] == x["mod"]]
    m["neededBy"] = sorted(o["id"] for o in mods.values() if m["id"] in o["needs"]); m["needs"] = [n for n in m["needs"]]
unknown = {(x["id"], m) for x in integ for m in x["mods"] if m not in mods and m != "minecraft"}; assert not unknown, unknown
json.dump(sorted(mods.values(), key=lambda m: m["name"].lower()), open(GEN + "mods.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
modname = {i: m["name"] for i, m in mods.items()} | {"minecraft": "Minecraft", "litw": "Rewilded", "thermal": "Thermal Foundation", "nova_structures": "Dungeons and Taverns", "kaisyn": "Towns and Towers", "epic": "Epic Structures", "grim_kingdoms": "Grim Kingdoms", "towns_and_towers": "Towns and Towers", "totw_modded": "Towers of the Wild Modded", "mcwfurnitures": "Macaw's Furniture", "lithosphere": "Lithosphere"}
table("mods", "Every installed mod", [("name", "Mod", "k"), ("category", "Category", "f"), ("also", "Also", "t"), ("editions", "Edition", "tf"), ("integrated", "Integration", "f"), ("version", "Version"), ("authors", "Author"), ("licence", "Licence"), ("id", "Mod ID")],
      [m | {"integrated": "Pack's own" if m["id"] == "litw_integration" else "Just added" if m["status"] else "Integrated by us" if m["integrations"] or m["configuration"] else "Library" if m["category"].startswith("Libraries") else "Works as it is"} for m in sorted(mods.values(), key=lambda m: m["name"].lower())])

# ------------------------------------------------------------------ the pack's data as the game sees it
P = Pack(A.jars, A.vanilla, A.forge); packs = {n: zipfile.ZipFile(f) for n, f in (("litw_rewilded", W + "/testing/datapacks/litw_rewilded.zip"), ("litw_towns", glob.glob("/tmp/mg/litw_towns.zip")[0]), ("litw_rewilded_adventure", W + "/testing/datapacks/litw_rewilded_adventure.zip"), ("litw_towns_adventure", W + "/testing/datapacks/litw_towns_adventure.zip"))}
R, V = packs["litw_rewilded"], packs["litw_rewilded_adventure"]; js = lambda z, f: json.loads(z.read(f))
for n, z in packs.items():
    for f in z.namelist():
        if f.endswith(".json"): P.files.setdefault(f, []).append((n, (lambda z=z, f=f: z.read(f))))
def tag(reg, t, seen=()):
    out = []
    for jar, ld in P.files.get(f"data/{t.split(':')[0]}/tags/{reg}/{t.split(':')[1]}.json", []):
        d = P.parse(ld()) or {}
        if d.get("replace"): out = []
        for v in d.get("values", []):
            v = v if isinstance(v, str) else v.get("id", "")
            if v.startswith("#"): out += tag(reg, v[1:], seen + (t,)) if v[1:] not in seen else []
            else: out.append(v)
    return list(dict.fromkeys(out))
lang = P.lang
def nice(i): return re.sub(r"\b(Of|The|And|In|On)\b", lambda m: m[0].lower(), re.sub(r"[_/.]+", " ", i.split(":")[-1]).strip().title()) if i else i
def nm(i, k="item"):
    for q in (k, "item", "block", "entity"):
        if (q, i) in lang: return re.sub("§.", "", lang[(q, i)])
    return nice(i)
ns = lambda i: i.split(":")[0]; mod = lambda i: modname.get(ns(i), nice(ns(i)))
def ed(i): m = mods.get({"thermal": "thermal_foundation", "nova_structures": "mr_dungeons_andtaverns", "kaisyn": "t_and_t", "towns_and_towers": "t_and_t", "epic": "mr_epic_structuresdungeons", "grim_kingdoms": "mr_grim_kingdomsloststructuresruins"}.get(ns(i), ns(i))); return "Both" if m is None or len(m["editions"]) == 2 else m["editions"][0]
qkey = {1: "Iron", 2: "Gold", 3: "Diamond"}

# ------------------------------------------------------------------ prices
val_r, val_a = (js(z, "data/selling_bin/data_maps/item/selling_bin_value.json")["values"] for z in (R, V)); price = {k: v["base_value"] / 10 for k, v in ({**val_r, **val_a}).items()}
why = rj("reports/prices.json"); foods = rj("reports/food_registry.json")
def reason(i):
    r = why.get(i); r = r[1] if r else ""
    if i in foods: return foods[i]["category"].capitalize()
    return "Fish" if "fish" in r else "Farm and hunting goods"
def procs(v):
    t = {p["type"].split(":")[1] for p in v.get("processors", [])}; return [n for k, n in (("quality_foods_processor", "Quality"), ("wine", "Age"), ("beer", "Brewing grade"), ("starcatcher", "Size"), ("fish", "Size")) if any(k in x for x in t)][:2] or None
table("prices", "What the bins pay", [("name", "Goods", "k"), ("bronze", "Selling Bin, bronze", "n"), ("ship", "Shipping Bin, bronze", "n"), ("kind", "Kind", "f"), ("more", "Pays more for", "tf"), ("mod", "Mod", "f"), ("edition", "Edition", "f"), ("id", "Item ID")],
      sorted([dict(name=nm(i), bronze=p, ship=round(p * 1.2, 1), kind=reason(i), more=procs(val_a.get(i) or val_r.get(i)), mod=mod(i), edition="Both" if i in val_r and ed(i) == "Both" else "Adventure", id=i) for i, p in price.items()], key=lambda r: r["name"]), "Plain goods, one piece. 100 bronze are one silver coin, 100 silver one gold coin.")

# ------------------------------------------------------------------ foods
game = {r["item"]: r for r in rc("food_in_game.csv")}; stack = {r["item"]: r["stack"] for r in rc("food_stacks.csv")}; station = lambda s: nice(s.split(":")[1]) + (" (" + mod(s) + ")" if ns(s) != "minecraft" else "")
num = lambda x: None if x in ("", None) else round(float(x), 2)
table("foods", "Every food and drink", [("name", "Food", "k"), ("kind", "Kind", "f"), ("hunger", "Hunger", "n"), ("saturation", "Saturation", "n"), ("thirst", "Water", "n"), ("warmth", "Warmth", "n"), ("carbs", "Carbs", "n"), ("protein", "Protein", "n"), ("fat", "Fat", "n"), ("vitamins", "Vitamins", "n"), ("minerals", "Minerals", "n"), ("stack", "Stack", "n"), ("price", "Bronze", "n"), ("stations", "Made at", "t"), ("mod", "Mod", "f"), ("id", "Item ID")],
      sorted([dict(name=nm(i), kind=f["category"].capitalize(), hunger=num(f["hunger"][1]), saturation=num(f["saturation"][1]), thirst=num(f.get("thirst")), warmth=num(f.get("warmth")), **{a: num((f.get("nutrition") or {}).get(b)) for a, b in (("carbs", "carbohydrates"), ("protein", "protein"), ("fat", "fat"), ("vitamins", "vitamins"), ("minerals", "minerals"))}, stack=int(stack[i]) if str(stack.get(i, "")).isdigit() else None, price=price.get(i), stations=[station(s) for s in f["stations"]][:4], mod=mod(i), id=i) for i, f in foods.items()], key=lambda r: r["name"]), "Values as they are in the pack, plain quality. Measured in the game on 25 and 26 December 2026.")

# ------------------------------------------------------------------ crops
seasons = {s: set(tag("blocks", f"sereneseasons:{s}_crops")) for s in ("spring", "summer", "autumn", "winter")}; year = set(tag("blocks", "sereneseasons:year_round_crops")); prod = {r["crop"]: r for r in rc("agriculture_production.csv")}
calc = {r["crop"]: r for r in rc("agriculture_calculated.csv")}; look = lambda c, k: num((prod.get(c) or calc.get(c) or {}).get(k))
KIND = {"Sapling": "Sapling", "Vine without a harvest of its own": "Plant without a harvest of its own"}
crops = sorted(set().union(*seasons.values()) | year | set(prod) | set(calc)); known = P.blocks
table("crops", "Crops and their seasons", [("name", "Crop", "k"), ("seasons", "Grows in", "tf"), ("kind", "Kind", "f"), ("days", "Days to harvest", "n"), ("yield", "Pieces a harvest", "n"), ("perday", "Pieces a plant and day", "n"), ("source", "Numbers", "f"), ("mod", "Mod", "f"), ("id", "Block ID")],
      sorted([dict(name=re.sub(r" (Crops?|Plant|Bush Block)$", "", nm(c, "block")) if ("block", c) in lang else nice(re.sub(r"_(crops?|plant|block)$", "", c)), seasons=[s.capitalize() for s in seasons if c in seasons[s] or c in year], kind=calc[c]["kind"] if c in calc else "Field crop" if c in prod else None, source="Measured" if c in prod else "Worked out" if c in calc and calc[c]["items_per_harvest"] else "No harvest" if c in calc else None, days=look(c, "days_from_seed"), perday=num(prod.get(c, {}).get("items_per_plant_and_day")), **{"yield": look(c, "items_per_harvest")}, mod=mod(c), id=c) for c in crops if c in known or c in prod or c in calc], key=lambda r: r["name"]), "Averages for one plant on ordinary watered farmland.")

# ------------------------------------------------------------------ fish seasons
fish = []
for f in R.namelist():
    if "/starcatcher/fish/" in f:
        d = js(R, f); i = d["catch_info"]["item"]["identifier"]; q = next(r["season_extra_chance"] for r in d["restrictions"] if "season" in r.get("type", "")); b = d["base_chance"]
        avg = {s_: sum(v for k, v in q.items() if k.endswith(s_)) / 3 for s_ in ("spring", "summer", "autumn", "winter")}; fish.append(dict(name=nm(i), rarity=nice(d.get("rarity") or "common"), best=[k.capitalize() for k, v in avg.items() if v == max(avg.values()) and v > 0], **{k: round(b + v, 1) for k, v in avg.items()}, price=price.get(i), mod=mod(i), id=i))
table("fish", "Fish with a season", [("name", "Fish", "k"), ("best", "Best season", "tf"), ("rarity", "Rarity", "f"), ("spring", "Spring", "n"), ("summer", "Summer", "n"), ("autumn", "Autumn", "n"), ("winter", "Winter", "n"), ("price", "Bronze", "n"), ("mod", "Mod", "f"), ("id", "Item ID")], sorted(fish, key=lambda r: r["name"]), "Weight of each fish when Starcatcher draws a catch. A higher number bites more often; none of them ever reaches zero. Fish that are not listed bite the same all year.")

# ------------------------------------------------------------------ gear
gear = rj("reports/adventure_gear.json"); PLAIN = {"attack_damage": "melee damage", "attack_speed": "attack speed", "movement_speed": "speed", "max_health": "health", "luck": "luck", "attack_knockback": "knockback", "knockback_resistance": "knockback resistance"}
def other(s, armour):
    out = []
    for k, v in s.items():
        n = k.split(" ")[0]
        if n not in PLAIN or not isinstance(v, (int, float)) or not v or (not armour and n in ("attack_damage", "attack_speed")): continue
        out.append(f"{v * 100:+.3g}% {PLAIN[n]}" if " x" in k or n == "knockback_resistance" else f"{v:+g} {PLAIN[n]}")
    return ", ".join(out) or None
attr = {"minecraft:generic.attack_damage": "melee damage", "minecraft:generic.attack_speed": "attack speed", "ranged_weapon:damage": "ranged damage", "minecraft:generic.movement_speed": "speed", "minecraft:generic.max_health": "health", "minecraft:generic.armor_toughness": "toughness", "ranged_weapon:haste": "draw speed"}
def bonus(b): return ", ".join(f"+{round(v * 100)}% {attr.get(k) or nice(k).lower() + (' spell power' if ns(k) == 'spell_power' else '')}" for k, v in b.items()) if b else None
METHOD = {"overgeared:forging": "Forged"}; meth = lambda l: list(dict.fromkeys("Forged" if "forging" in x else {"crafting_shaped": "Crafting", "crafting_shapeless": "Crafting", "smithing_transform": "Smithing table"}.get(x.split(":")[-1], nice(x)) for x in l))
def g(i, x):
    s = x["stats"] if isinstance(x["stats"], dict) else {}; extra = {k: v for k, v in s.items() if k.startswith("spell_power")}
    wm = x["warmth"] or {}; w = ", ".join(f"{n} {wm[k]:g}" for k, n in (("c", "cold"), ("h", "heat"), ("t", "both")) if wm.get(k)) or None; sk = x["spell container"]
    arm = "armour" in x["type"]; dmg = None if arm else s.get("attack_damage"); filed = x.get("numbers from") == "files"; return dict(name=nm(i), type=x["type"].replace("armour, ", "").capitalize() if "armour" in x["type"] else x["type"].replace("_", " ").capitalize(), group="Armour" if "armour" in x["type"] else "Shield" if "shield" in x["type"] else "Weapon", role=(x["role"] or "").capitalize() or None, school=(nice(x["school"]) if x["school"] else None), material=nice(x["material"]) if x["material"] else None, damage=round(dmg + 1, 1) if dmg is not None else None, speed=round((4 + s["attack_speed"]) * (1 + s.get("attack_speed x", 0)), 2) if not arm and "attack_speed" in s and isinstance(s["attack_speed"], (int, float)) else None, reach=num(s.get("forge:entity_reach")), armour=num(s.get("armor")), tough=num(s.get("armor_toughness")), durability=s.get("durability"), effects=other(s, arm), source="Mod files" if filed else "Game" if s else None, power=", ".join(f"{nice(k.replace(' x', ''))} +{round(v * 100)}%" if k.endswith(" x") else f"{nice(k)} +{v:g}" for k, v in extra.items()) or None, skill=("Its own" if sk == "native" else [nice(q) for q in sk] if isinstance(sk, list) else None), bonus=bonus(x["bonus from us"]), warmth=w, made=(["Forged"] if x["forged"] else []) + [m for m in meth(x["made by"]) if m != "Forged"] or None, loot=x["loot tables"] or None, levels="Yes" if x["weapon leveling"] else "No", mod=mod(i), edition=ed(i), id=i)
gr = sorted([g(i, x) for i, x in gear.items()], key=lambda r: r["name"])
for r in gr:
    if isinstance(r["skill"], str): r["skill"] = [r["skill"]]
table("gear", "Weapons, armour and shields", [("name", "Name", "k"), ("group", "Group", "f"), ("type", "Type", "f"), ("role", "Role", "f"), ("school", "School", "f"), ("material", "Material", "f"), ("damage", "Damage", "n"), ("speed", "Attacks a second", "n"), ("reach", "Extra reach", "n"), ("armour", "Armour", "n"), ("tough", "Toughness", "n"), ("durability", "Durability", "n"), ("effects", "Other effects"), ("power", "Spell power"), ("skill", "Skill", "t"), ("bonus", "Bonus from this pack"), ("warmth", "Protects from"), ("made", "Made by", "tf"), ("loot", "Loot tables", "n"), ("levels", "Gains levels", "f"), ("source", "Numbers from", "f"), ("mod", "Mod", "f"), ("edition", "Edition", "f"), ("id", "Item ID")], gr,
      "Numbers as the game reported them on 26 December 2026, before levels, forging quality and enchantments. 'Mod files': the piece came later, so its numbers were read from its mod's files and will be compared with the game in the next test. Fantasy Armor has no durability because it does not wear out.")

# ------------------------------------------------------------------ clothing: warmth
cloth = {}
for f in P.files:
    m = re.match(r"data/([^/]+)/legendarysurvivaloverhaul/temperature/items/(.+)\.json$", f)
    if m:
        d = P.get(f); d = d[0] if isinstance(d, list) and d else d
        if isinstance(d, dict) and any(d.get(k) for k in ("cold_resistance", "heat_resistance", "temperature", "thermal_resistance")): cloth[m[1] + ":" + m[2]] = (d, P.files[f][-1][0])
slot = lambda i: next((s for s, w in (("Feet", "boot|feet|shoes|sandals"), ("Legs", "legg|legs|pants|trousers|shorts|skirt"), ("Head", "helmet|hat|hood|cap|head|crown|mask|kasa|hair"), ("Chest", "chest|tunic|shirt|coat|robe|vest|jacket|apron|dress"), ("Legs", "legg|legs|pants|trousers|shorts|skirt"), ("Feet", "boot|feet|shoes|sandals"), ("Neck", "scarf|necklace"), ("Back", "cape|cloak")) if re.search(w, i.split(":")[1])), "Other")
table("clothing", "Clothing and armour against cold and heat", [("name", "Garment", "k"), ("slot", "Worn on", "f"), ("cold", "Against cold", "n"), ("heat", "Against heat", "n"), ("both", "Against both", "n"), ("warms", "Warms or cools", "n"), ("by", "Value from", "f"), ("mod", "Mod", "f"), ("edition", "Edition", "f"), ("id", "Item ID")],
      sorted([dict(name=nm(i), slot=slot(i), cold=num(d.get("cold_resistance")) or None, heat=num(d.get("heat_resistance")) or None, both=num(d.get("thermal_resistance")) or None, warms=num(d.get("temperature")) or None, by="This pack" if j.startswith("litw") else "The mod itself", mod=mod(i), edition="Adventure" if j == "litw_rewilded_adventure" else ed(i), id=i) for i, (d, j) in cloth.items() if ("item", i) in lang or ("block", i) in lang], key=lambda r: r["name"]), "One point moves the felt temperature back toward comfort by one degree.")

# ------------------------------------------------------------------ monsters and contracts
adv = rj("adventure/config/litw/adventure.json")["coins"]; contracts, kill = [], {}
def pool(z, f, edition):
    d = js(z, f); p = f.split("/")[-1][:-5]
    for k, e in (d.get("content") or {}).items():
        if isinstance(e, dict): yield p, k, e, edition
sell_name = {}
decree = collections.defaultdict(list)
for z, e in ((R, "Both"), (V, "Adventure")):
    for f in z.namelist():
        if "/bounty_decrees/" in f:
            d = js(z, f); n = f.split("/")[-1][:-5]
            for o in d.get("objectives", []): decree[o].append((ns("x:" + n) and n, e))
names = {}
for m, j, d in P.each(r"assets/[^/]+/lang/en_us\.json$"):
    for k, v in (d or {}).items():
        x = re.match(r"bountiful\.decree\.(.+)\.name$", k)
        if x: names[x[1]] = v
L = json.load(open(W + "/integration/src/main/resources/assets/litw/lang/en_us.json")); names |= {re.match(r"bountiful\.decree\.(.+)\.name", k)[1]: v for k, v in L.items() if k.startswith("bountiful.decree.")}
rows = []; absent = 0
for z, e in ((R, "Both"), (V, "Adventure")):
    for f in sorted(x for x in z.namelist() if "/bounty_pools/" in x):
        for p, k, o, e2 in pool(z, f, e):
            if p == "litw_coins" or "coin" in str(o.get("content")): continue
            t = str(o.get("type")).split(":")[-1]; c = str(o.get("content")); c1 = c if not c.startswith("#") else c; am = o.get("amount") or {}; lo, hi = am.get("min", 1), am.get("max", 1)
            if not p.startswith("litw") and t in ("item", "entity") and not c.startswith(("#", "minecraft:")) and ("entity" if t == "entity" else "item", c) not in lang and ("block", c) not in lang: absent += 1; continue
            q = re.search(r"quality:\s*(\d)", json.dumps(o.get("nbt") or o.get("tag") or "")); fine = "fine" in p or q
            what = o.get("name") or (nm(c, "entity") if t == "entity" else "Any " + nice(c) if c.startswith("#") else nm(c))
            if t in ("entity", "entity_tag"): kill[c] = (lo, hi)
            wt = o.get("unitWorth"); rows.append(dict(task=("Beat " if t == "entity" else "") + what, how={"item": "Hand in", "item_tag": "Hand in", "entity": "Hunt", "entity_tag": "Hunt", "criteria": "Do"}.get(t, nice(t)), amount=f"{lo}" if lo == hi else f"{lo} to {hi}", pay=round(wt / 10, 1) if isinstance(wt, (int, float)) else None, boards=sorted({names.get(d, nice(d)) for d, _ in decree.get(p, [])}) or None, quality=("Asked for" if fine else None), rarity=nice(str(o.get("rarity", "COMMON")).lower()), edition=e2, id=f"{p}/{k}"))
table("contracts", "Everything a bounty board can ask for", [("task", "Task", "k"), ("how", "Kind", "f"), ("amount", "Amount"), ("pay", "Worth of one, bronze", "n"), ("boards", "Decree", "tf"), ("quality", "Quality", "f"), ("rarity", "Rarity", "f"), ("edition", "Edition", "f"), ("id", "Entry")], rows, "Tasks of the pack and those of the bounty mods whose worth it corrected. A contract combines tasks of one decree; the pay is rounded to coins. A better name at a board lowers what is asked.")
M = rj("tools/adventure/monsters.json"); group = {f"{a}:{b}": v[1] for a, d in M.items() if not a.startswith("_") for b, v in d.items()}; GN = {"undead": "Undead", "hunt": "Hunted beasts", "dungeon": "Dungeon dwellers", "nether": "Nether", "elite": "Elite", "boss": "Boss", "-": "Others"}
table("monsters", "Monsters and their coins", [("name", "Monster", "k"), ("bronze", "Bronze", "n"), ("group", "Kind", "f"), ("contract", "Contract asks for"), ("mod", "Mod", "f"), ("id", "Entity ID")],
      sorted([dict(name=nm(i, "entity"), bronze=b, group=GN.get(group.get(i, "-"), "Others"), contract=("%d to %d" % kill[i] if kill[i][0] != kill[i][1] else str(kill[i][0])) if i in kill else None, mod=mod(i), id=i) for i, b in adv["bronze"].items()], key=lambda r: (-r["bronze"], r["name"])), "Average for one monster at its ordinary health; the real amount varies by a fifth. Hostile monsters that are not listed are paid by health, damage and armour, at most 1500 bronze.")

# ------------------------------------------------------------------ chest finds
lt = rj("tools/adventure/loot.json"); ll = rj("reports/adventure_loot.json"); where = {v: k for k, v in {}.items()}
fr = []
for th, d in lt["finds"].items():
    total = sum(x[1] for x in d["of"])
    for it, wgt, lo, hi in d["of"]:
        if it: fr.append(dict(theme=nice(th), item=("One of: " + nice(it.split("/")[-1])) if it.startswith("#") else nm(it), share=round(100 * wgt / total, 1), amount=str(lo) if lo == hi else f"{lo} to {hi}", rolls="{} to {}".format(*d["rolls"]), chests=len(ll.get(th, {})) or None, mod="RPG Series loot tiers" if it.startswith("#") else mod(it), id=it))
table("finds", "Additional finds in chests", [("item", "Find", "k"), ("theme", "Theme", "f"), ("share", "Share of draws, %", "n"), ("amount", "Amount"), ("rolls", "Draws a chest"), ("chests", "Kinds of chest", "n"), ("mod", "Mod", "f"), ("id", "Item ID")], fr, "Adventure Edition. These come on top of what a chest holds anyway.")
table("chests", "Chests with additional finds", [("table", "Chest", "k"), ("theme", "Theme", "f"), ("most", "Finds at most", "n"), ("mod", "From", "f"), ("id", "Loot table")], sorted([dict(table=nice(t.split("/", 1)[-1]), theme=nice(th), most=n, mod=mod(t), id=t) for th, d in ll.items() for t, n in d.items()], key=lambda r: r["id"]))

# ------------------------------------------------------------------ structures
build = rj("reports/adventure_build.json"); level = {s.lstrip("#"): int(k[-1]) for k, l in build["dungeons"].items() if k.startswith("level") for s in l}; sets = {}
for f in P.files:
    m = re.match(r"data/([^/]+)/worldgen/structure_set/(.+)\.json$", f)
    if m:
        d = P.get(f); pl = (d or {}).get("placement", {}); ex = pl.get("enhanced_exclusion_zone") or pl.get("exclusion_zone")
        for s in (d or {}).get("structures", []): sets.setdefault(s["structure"], (m[1] + ":" + m[2], pl, ex, P.files[f][-1][0]))
SITE = [("valhelsia_structures:.*castle_ruin", "Castle ruin"), ("valhelsia_structures:spawner_dungeon", "Cave dungeon"), ("epic:.*large_dungeon$", "Great dungeon"), ("epic:.*large_ice", "Ice dungeon"), ("epic:.*large_sand", "Sand dungeon"), ("epic:epic_temple(_large)?$", "Jungle temple"), ("nova_structures:stray_fort", "Stray fort"), ("nova_structures:desert_ruin", "Desert temple"), ("nova_structures:jungle_ruin", "Jungle ruins"), ("nova_structures:illager_hideout", "Illager hideout"), ("nova_structures:illager_manor", "Illager manor"), ("dungeons2:", "Dungeons2 boss room"), ("dungeonnowloading:labyrinth", "Labyrinth"), ("dungeonnowloading:temple_of_duality", "Temple of Duality"), ("minecraft:ancient_city", "Ancient city"), ("grim_kingdoms:(?!zweiberg|travelers_lodge|frozen_onion_fort2)", "Castle")]
CAT = [("village|town(?!s_and)|hamlet", "Settlement"), ("outpost|camp|hideout|patrol", "Camp or outpost"), ("ruin|monument|remnant|monolith|obelisk|totem|circle", "Ruin or monument"), ("dungeon|crypt|labyrinth|temple|city|stronghold|mansion|keep|fort|castle|citadel|bastion|donjon|prison|leviathan|manor|tower|dome|vault", "Dungeon or castle"), ("tavern|house|hut|igloo|well|gazebo|sign|lodge|cabin|shrine|barn", "House or landmark"), ("ship|ocean|treasure|portal|fossil|mineshaft|geode", "Classic feature")]
def biomes(b): return tag("worldgen/biome", b[1:]) if isinstance(b, str) and b.startswith("#") else [b] if isinstance(b, str) else sum((biomes(x) for x in b), []) if b else []
VAN = lambda b: b.split(":")[-1].replace("_", " "); sr = []; biome_struct = collections.defaultdict(set); skipped = []
for f in sorted(P.files):
    m = re.match(r"data/([^/]+)/worldgen/structure/(.+)\.json$", f)
    if not m or ns(m[1]) in ("litw",): continue
    i = m[1] + ":" + m[2]; d = P.get(f) or {}; bs = list(dict.fromkeys(biomes(d.get("biomes"))));  st = sets.get(i)
    bs = [b for b in bs if "data/" + b.replace(":", "/worldgen/biome/", 1) + ".json" in P.files]
    if not st or not bs: skipped.append(i); continue
    for b in bs: biome_struct[b].add(nice(i))
    pl = st[1]; exs = st[2] or {}
    sr.append(dict(name=nice(i.split(":")[1].split("/")[-1]), kind=next((c for r_, c in CAT if re.search(r_, i.split(":")[1])), "House or landmark"), where=("%d biomes: " % len(bs) if len(bs) > 4 else "") + ", ".join(VAN(b) for b in bs[:4]) + (" …" if len(bs) > 4 else "") if bs else "None in this pack", spacing=pl.get("spacing"), separation=pl.get("separation"), town=exs.get("chunk_count") if "enhanced_exclusion_zone" in pl else None, level=level.get(i), objective=next((n for r_, n in SITE if re.match(r_, i)), None), mod=mod(i), edition=ed(i), id=i))
table("structures", "Structures, ruins, towns and dungeons", [("name", "Structure", "k"), ("kind", "Kind", "f"), ("where", "Biomes"), ("spacing", "Grid, chunks", "n"), ("separation", "At least apart, chunks", "n"), ("town", "Kept from towns, chunks", "n"), ("level", "Danger level", "nf"), ("objective", "Obelisk", "f"), ("mod", "Mod", "f"), ("edition", "Edition", "f"), ("id", "Structure ID")], sorted(sr, key=lambda r: r["name"]), "Grid: on average one attempt in a square of that many chunks. An attempt can fail because of the biome, the ground or a town nearby. Danger level: Dungeon Difficulty, Adventure Edition only.")

# ------------------------------------------------------------------ biomes
sp = collections.defaultdict(set)
for r in rc("entity_spawn_audit.csv"):
    if r["category"] != "monster": sp[r["biome"]].add(r["entity"])
HOSTILE = set(adv["bronze"]) | set(adv["never"]); after = {r["biome"]: r for r in rc("wildlife_before_after.csv")}; audit = {r["biome"]: r for r in rc("biome_audit.csv")}; br = []
for f in sorted(P.files):
    m = re.match(r"data/([^/]+)/worldgen/biome/(.+)\.json$", f)
    if not m: continue
    i = m[1] + ":" + m[2]; d = P.get(f) or {}
    if ns(i) in ("terrablender", "blueprint", "dungeons2") or i == "minecraft:the_void": continue
    t = d.get("temperature", 0); w = sorted({nm(e, "entity") for e in sp.get(i, ()) if e not in HOSTILE and not e.startswith("thermal:")} | {nice(x) for x in after.get(i, {}).get("added", "").split()}); reg = "Nether" if i in tag("worldgen/biome", "minecraft:is_nether") else "End" if i in tag("worldgen/biome", "minecraft:is_end") else "Ocean" if i in tag("worldgen/biome", "minecraft:is_ocean") + tag("worldgen/biome", "minecraft:is_deep_ocean") or "trench" in i or "reef" in i else "Cave" if re.search("cave|deep_dark|hyacinth|abyss|prismachasm|undergrowth", i) else "Land"
    k = max(biome_struct.get(i, []), key=len, default=None)
    br.append(dict(name=re.sub("§.", "", next((v for a, v in names.items() if False), "")) or nice(i), region=reg, climate="Frozen" if t < .15 else "Cool" if t < .5 else "Mild" if t < 1 else "Warm" if t < 1.5 else "Hot", temperature=round(t, 2), rain=("Snow" if t < .15 else "Rain") if d.get("has_precipitation") else "None", animals=w[:60], species=len(w) or None, structures=len(biome_struct.get(i, [])) or None, mod=mod(i), id=i))
table("biomes", "Landscapes", [("name", "Biome", "k"), ("region", "Region", "f"), ("climate", "Climate", "f"), ("temperature", "Temperature", "n"), ("rain", "Falls as", "f"), ("species", "Kinds of animal", "n"), ("animals", "Animals", "t"), ("structures", "Kinds of structure", "n"), ("mod", "Mod", "f"), ("id", "Biome ID")], sorted(br, key=lambda r: r["name"]), "Animals as set by Rewilded's mods and data pack. Adventure Edition adds Faunify and Fowl Play, which are not counted here. Structures counted for Adventure Edition.")

# ------------------------------------------------------------------ recipes
def ing(x):
    if isinstance(x, list): return " or ".join(dict.fromkeys(ing(y) for y in x[:3]))
    if not isinstance(x, dict): return str(x)
    if "ingredient" in x: return ing(x["ingredient"])
    if "item" in x: return nm(x["item"])
    if "tag" in x: q = x["tag"].split(":")[1].split("/"); return "any " + (q[-1] + " " + q[0].rstrip("s") if len(q) > 1 and q[0] in ("ingots", "plates", "nuggets", "rods", "gems", "storage_blocks", "dusts") else q[-1].replace("_", " "))
    return {"litw_integration:empty_pack": "an empty full-size pack"}.get(x.get("type"), nice(x.get("type", "something special")))
def recipe(i, d):
    res = d.get("result") or d.get("results") or d.get("output"); res = res[0] if isinstance(res, list) else res; res = {"item": res} if isinstance(res, str) else res or {}; res = res.get("item") if isinstance(res.get("item"), dict) else res; t = d.get("type", ""); c = collections.Counter()
    if "pattern" in d:
        for ch in "".join(d["pattern"]):
            if ch != " " and ch in d["key"]: c[ing(d["key"][ch])] += 1
    else:
        for x in (d.get("ingredients") or [d.get(k) for k in ("base", "addition", "template", "ingredient") if d.get(k)]): c[ing(x)] += x.get("count", 1) if isinstance(x, dict) else 1
    return res.get("item") or res.get("id"), res.get("count", 1), t, c
STN = {"overgeared:forging": "Smithing anvil", "minecraft:smithing_transform": "Smithing table", "farmersdelight:cutting": "Cutting board", "overgeared:cooling": "Cooling in water", "minecraft:crafting_shapeless": "Crafting table", "minecraft:crafting_shaped": "Crafting table", "create:milling": "Create's millstone", "sophisticatedbackpacks:backpack_upgrade": "Crafting table", "sophisticatedbackpacks:basic_backpack": "Crafting table", "minecraft:stonecutting": "Stonecutter"}
rr = []; off = []
for z, e in ((R, "Both"), (V, "Adventure")):
    for f in sorted(z.namelist()):
        m = re.match(r"data/([^/]+)/recipes/(.+)\.json$", f)
        if not m: continue
        i = m[1] + ":" + m[2]; d = js(z, f); orig = [(j, ld) for j, ld in P.files.get(f, []) if not j.startswith("litw")]
        if {"type": "forge:false"} in (d.get("conditions") or []):
            o = P.parse(orig[-1][1]()) if orig else None
            try: it = recipe(i, o)[0] if o else None
            except Exception: it = None
            it = it if isinstance(it, str) else None; off.append(it); rr.append(dict(name=nm(it) if it else nice(i.split("/")[-1]), change="Removed", station=(STN.get(o.get("type")) or nice((o.get("type") or "").split(":")[-1])) if o else None, needs=None, count=None, mod=mod(i), edition=e, id=i)); continue
        it, n, t, c = recipe(i, d); hits = d.get("hammering"); extra = [f"{hits} strikes" if hits else None, "blueprint" if d.get("requires_blueprint") else None, "quench afterwards" if d.get("need_quenching") else None, (d.get("tier") + " anvil or better") if d.get("tier") else None, f"{d['min_temperature']}° or hotter" if d.get("min_temperature") else None]
        rr.append(dict(name=nm(it) if isinstance(it, str) else nice(i), change="Changed" if orig else "New", station=STN.get(t) or nice(t.split(":")[-1]), needs=[f"{v} × {k}" for k, v in c.items()], count=n, special=", ".join(x for x in extra if x) or None, mod=mod(it) if isinstance(it, str) else mod(i), edition=e, id=i))
table("recipes", "Recipes this pack adds, changes or removes", [("name", "Makes", "k"), ("change", "Change", "f"), ("station", "Station", "f"), ("needs", "Needs", "t"), ("count", "Gives", "n"), ("special", "Notes"), ("mod", "Mod", "f"), ("edition", "Edition", "f"), ("id", "Recipe ID")], sorted(rr, key=lambda r: (r["name"], r["change"])), "Removed crafting recipes are nearly all metal gear that is forged now, or machine parts without a machine. Everything else works as in the mods; look it up in JEI.")

# ------------------------------------------------------------------ mixins of our own mod
SAYS = {"CarryUpMixin": "Dishes of several blocks stay where they are, and cheese wheels keep their quality when carried.", "DailyGrowthMixin": "Crops grow at most one stage a day on every kind of farmland.", "PackKeyMixin": "One key opens whichever backpack is worn or carried.", "PlateDropsMixin": "A plate gives its dish back with its quality.", "QualityRemovedMixin": "Servings waiting in a broken station fall out with their quality.", "ShippingGoodsMixin": "The Shipping Bin accepts what the shared price list knows.", "ShippingSaleMixin": "The Shipping Bin pays by the shared price list, a fifth more, and never twice.", "StoredEffectsMixin": "Leaves out the effect that filled the whole hunger bar.", "SurvivalSnowMixin": "Winter snow counts as snow on servers too.", "WardrobePackMixin": "A Wardrobe pack can be opened while it is worn."}
mx = []; T = json.load(open(W + "/integration/src/main/resources/litw_integration.mixins.json")); listed = set(T.get("mixins", []) + T.get("client", []) + T.get("server", []))
for f in sorted(glob.glob(W + "/integration/src/main/java/kuroneko/litw/mixin/*.java")):
    s = open(f, encoding="utf-8").read(); n = os.path.basename(f)[:-5]
    if n not in listed: continue
    a = re.search(r"@Mixin\((.*?)\)\s*(?:@|public|abstract|interface)", s, re.S); tg = re.findall(r'"([\w.$/]+)"', a[1]) if a else []; tg += [re.search(r"import ([\w.]+\." + c + r");", s)[1] if re.search(r"import ([\w.]+\." + c + r");", s) else c for c in re.findall(r"(\w+)\.class", a[1])] if a else []
    c = re.search(r"/\*\*(.*?)\*/", s, re.S); c = re.sub(r"\s*\n\s*\*?\s*", " ", c[1]).strip() if c else ""
    c = SAYS.get(n, c); assert c, n; mx.append(dict(name=n, target=[x.split(".")[-1] for x in tg], does=re.sub(r"\{@\w+ ([^}]*)\}|<[^>]+>", r"\1", c)))
table("mixins", "Where our mod reaches into others", [("name", "Class", "k"), ("target", "Changes", "t"), ("does", "What for")], mx)

meta = dict(counts=COUNT, mods=dict(total=len(mods), rewilded=sum("Rewilded" in m["editions"] for m in mods.values()), adventure=sum("Adventure" in m["editions"] for m in mods.values()), shared=sum(len(m["editions"]) == 2 for m in mods.values())), integrations=len(integ), configuration=len(conf), recipes_removed=len(off), structures_without_land=len(skipped),
            inputs={f: hashlib.sha256(open(ROOT + "/data/" + f, "rb").read().replace(b"\r\n", b"\n")).hexdigest() for f in ("mods.txt", "integrations.json", "configuration.json")})
json.dump(meta, open(GEN + "meta.json", "w"), indent=1); print(json.dumps(meta["mods"]))

# ------------------------------------------------------------------ coverage: what the pack holds against what the site tells
import datetime
site = "\n".join(open(f, encoding="utf-8").read() for f in glob.glob(ROOT + "/src/content/docs/**/*.md*", recursive=True)); told = lambda s: s.lower() in site.lower()
rows_of = lambda n: (lambda d: [dict(zip([c["key"] for c in d["columns"]], r)) for r in d["rows"]])(json.load(open(PUB + n + ".json", encoding="utf-8")))
areas, gaps = [], []
def area(name, total, documented, missing=(), kind="generated"): areas.append(dict(name=name, total=total, documented=documented, missing=sorted(map(str, missing)), kind=kind))
MODS = list(mods.values()); jars = len(adv_jars) + 1 + len(left)
area("Installed mods, both editions", jars, sum(bool(m["summary"]) for m in MODS), kind="by hand and generated")
for e, o in (("Rewilded", "Adventure"), ("Adventure", "Rewilded")): x = [m for m in MODS if e in m["editions"] and o not in m["editions"]]; area(f"Mods only in {'Adventure Edition' if e == 'Adventure' else e}", len(x), sum(bool(m["summary"]) for m in x), kind="by hand and generated")
# every mod whose data the pack changes has to appear in the catalogue
ALIAS = {"epic": "mr_epic_structuresdungeons", "grim_kingdoms": "mr_grim_kingdomsloststructuresruins", "nova_structures": "mr_dungeons_andtaverns", "towns_and_towers": "t_and_t", "kaisyn": "t_and_t", "wythers": "t_and_t", "thermal": "thermal_foundation", "rpg_series": "spell_engine", "growthcraft_cellar": "growthcraft", "totw": "totw_modded"}
SHARED = {"c", "forge", "fabric", "litw", "dewdrop", "minecraft"}; touched = {ALIAS.get(n.split("/")[1], n.split("/")[1]) for z in (R, V) for n in z.namelist() if n.startswith("data/") and n.count("/") > 1} - SHARED
named = {m for x in integ for m in x["mods"]}; area("Mods whose data the pack changes, named in the catalogue", len(touched), len(touched & named), touched - named, "by hand")
area("Integrations with every field filled", len(integ), sum(all(x.get(k) for k in ("name", "area", "mods", "before", "now", "effect", "how", "editions", "status")) for x in integ), kind="by hand")
own = [f["path"] for f in rj("release/manifest.json")["files"] if re.match(r"(defaultconfigs|moonlight-global-datapacks|kubejs/\w+_scripts)/", f["path"])]
alltext = site + json.dumps(conf) + json.dumps(integ); base = lambda p: re.sub(r"(-server\.toml|\.zip|\.js|_info\.js)$", "", os.path.basename(p)); lost = [base(p) for p in own if base(p) not in alltext and base(p).replace("_", " ") not in alltext.lower()]
area("Own data packs, scripts and world settings", len(own), len(own) - len(lost), lost, "by hand")
area("Changed settings explained", len(conf), sum(bool(x["why"] and x["impact"]) for x in conf), kind="by hand")
cnt = lambda pat: {n for z in (R, V) for n in z.namelist() if re.match(pat, n)}
ids = lambda n: {r["id"] for r in rows_of(n)}
rc_ = {(lambda m: m[1] + ":" + m[2])(re.match(r"data/([^/]+)/recipes/(.+)\.json$", n)) for n in cnt(r"data/[^/]+/recipes/.+\.json$")}; area("Recipes added, changed or removed", len(rc_), len(rc_ & ids("recipes")), rc_ - ids("recipes"))
area("Chests with additional finds", sum(len(d) for d in ll.values()), len(rows_of("chests")))
area("Building pieces with varied blocks or furnishings", 1370, 1370 if told("1,361") else 0, kind="described as a group")
area("Weapons, shields and armour in the registry", len(gr), len(rows_of("gear")))
area("Foods in the registry", COUNT["foods"], sum(r["hunger"] is not None for r in rows_of("foods")))
cr = rows_of("crops"); area("Crops with a season", len(cr), sum(bool(r["seasons"]) for r in cr)); area("Crops with days and yield, or none to give", len(cr), sum(bool(r["source"]) for r in cr)); area("Crops measured in the game", len(cr), sum(r["source"] == "Measured" for r in cr), kind="measured")
area("Prices", COUNT["prices"], len(rows_of("prices"))); area("Contract tasks", COUNT["contracts"], sum(bool(r["boards"]) for r in rows_of("contracts")))
goals = sorted({r["objective"] for r in rows_of("structures") if r["objective"]}); area("Kinds of dungeon with an obelisk", len(goals), sum(told(g.split()[0]) for g in goals), kind="by hand and generated")
java = sorted({os.path.basename(f)[:-5] for f in glob.glob(W + "/integration/src/main/java/kuroneko/litw/*.java")} - {"LitwIntegration"}) + ["cold", "quality"]; page = open(ROOT + "/src/content/docs/technical/mod.mdx", encoding="utf-8").read(); lost = [j for j in java if f"`{j}`" not in page]; area("Modules of LitW Integration", len(java), len(java) - len(lost), lost, "by hand")
area("Mixins of LitW Integration", len(listed), len(mx))
KNOWN = {"locate": "/locate biome", "zombie horse": "zombie horse", "mansion room": "mansion", "botanist houses": "botanist", "nether towers": "nether towers", "hollows": "Hollows", "special drops": "Special Drops", "no obelisk": "without an obelisk", "snow on trees": "Snow on trees", "server": "dedicated server", "Every Compat": "Every Compat", "Wares": "Wares"}; lost = [k for k, v in KNOWN.items() if not told(v)]; area("Known open problems", len(KNOWN), len(KNOWN) - len(lost), lost, "by hand")
na, nl = [m["name"] for m in MODS if not m["authors"]], [m["name"] for m in MODS if not m["licence"]]; ex = sum(r["damage"] is None and r["armour"] is None and r["durability"] is None for r in rows_of("gear"))
gaps += [f"{len(na)} mods do not state an author in their file, {len(nl)} no licence. Their project page is linked instead.",
         f"{sum(r['source'] == 'Worked out' for r in cr)} of {len(cr)} crops, mostly trees, bushes and wild plants, have days and yields worked out from the mods' files. They were not measured in the game.",
         f"{sum(r['source'] == 'Mod files' for r in rows_of('gear'))} pieces of gear carry numbers from their mods' files. They came after the last session in the game that read them. {ex} have no numbers at all.",
         f"{len(skipped)} structures of the installed mods have no landscape or no placement in this pack and are left out.",
         "The towers and Valhelsia mods of 27 December 2026 are joined to the pack, but only checked outside the game so far.",
         "Special Drops' own effects, the spells of each class and every branch of the skill trees are not listed. The game shows them.",
         "Screenshots of farms, kitchens, towns and dungeons are missing. Their places are marked on the start page.",
         "Frame rates, memory and multiplayer were never measured, so there are no figures for them."]
json.dump(dict(date=datetime.date.today().isoformat(), command="npm run generate", areas=areas, gaps=gaps), open(PUB + "coverage.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for a in areas: print(f"{a['documented']:6} / {a['total']:<6}{a['name']}  {a['missing'][:12] or ''}")
