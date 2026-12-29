"""Reference tables of the Minecraft 1.21.1 edition, public/data/1211-*.json.

Needs the dump of the pack's test server (audit.json, audit2.json), the pack's coin list (adventure.json) and the audit's own
lists (mods.json, integrations.json, coverage.json). Only the maintainer has them. Names and numbers only.
Run: python3 scripts/generate_1211.py --dump <folder> --coins <adventure.json> --audit <folder>
"""
import argparse, json, re
from pathlib import Path
p = argparse.ArgumentParser(); [p.add_argument(x, required=True, type=Path) for x in ('--dump', '--coins', '--audit')]; a = p.parse_args()
out = Path(__file__).parent.parent / 'public' / 'data'
load = lambda f: json.loads(f.read_text('utf8'))
D, D2, COINS, MODS = load(a.dump / 'audit.json'), load(a.dump / 'audit2.json'), load(a.coins)['coins'], load(a.audit / 'mods.json')
OURS = {'litw': 'This pack', 'rewilded_textiles': 'This pack', 'special_drops': 'Special Drops', 'minecraft': 'Minecraft', 'overgearedspartan_shld': 'This pack'}
NAME = {m['id']: m['name'] for m in MODS} | OURS
mod = lambda i: NAME.get(i.split(':')[0], i.split(':')[0].replace('_', ' ').title())
title = lambda i: re.sub(r'[/_.]+', ' ', i.split(':')[1]).strip().title()
r1 = lambda x: None if x in (None, 0) else round(x, 1)
OUT = {'villagerpatrols', 'harvestfall'}  # taken out of the 1.21.1 edition on 29 December 2026, but still in the dump of the 28th
N = 'Read from the running test server of the 1.21.1 edition on 28 December 2026.'
def save(name, head, note, cols, rows):
    rows = [r for r in rows if str(r[-1]).split(':')[0] not in OUT]; rows.sort(key=lambda r: str(r[0]).lower())
    cs = [dict(key=k, label=l, **{x: 1 for x in f}) for k, l, f in cols]
    (out / f'1211-{name}.json').write_text(json.dumps(dict(title=head, note=(N + ' ' + note).strip(), columns=cs, rows=rows), ensure_ascii=False, separators=(',', ':')) + '\n', 'utf8'); print(name, len(rows))
I = {k: v for k, v in D['items'].items() if v.get('name')}
def quality(v): return 'Yes' if v.get('quality') else None
save('foods', 'Food and drink, 1.21.1', 'Plain quality.', [('name', 'Food', 'k'), ('kind', 'Eaten or drunk', 'f'), ('hunger', 'Hunger', 'n'), ('saturation', 'Saturation', 'n'), ('thirst', 'Thirst', 'n'), ('price', 'Price, bronze', 'n'), ('stack', 'Stack', 'nf'), ('quality', 'Carries quality', 'f'), ('mod', 'Mod', 'f'), ('id', 'Id', '')],
     [[v['name'], 'Drink' if v['use'] == 'DRINK' else 'Food', v['food']['n'], round(v['food']['s'], 1), r1(v.get('hydration')), v.get('price'), v['stack'], quality(v), mod(k), k] for k, v in I.items() if 'food' in v])
SLOT = {'head': 'Head', 'chest': 'Body', 'legs': 'Legs', 'feet': 'Feet'}
w = []
for k, v in I.items():
    if v.get('warmth') and v.get('slot') in SLOT:
        t, c, h, b = map(float, v['warmth'].split('/')); w.append([v['name'], SLOT[v['slot']], r1(c), r1(h), r1(b), r1(t), mod(k), k])
save('clothing', 'Clothing and armour against cold and heat, 1.21.1', 'One point moves the felt temperature back toward comfort by one degree.', [('name', 'Garment', 'k'), ('slot', 'Worn on', 'f'), ('cold', 'Against cold', 'n'), ('heat', 'Against heat', 'n'), ('both', 'Against both', 'n'), ('warms', 'Warms by itself', 'n'), ('mod', 'Mod', 'f'), ('id', 'Id', '')], w)
g = []
for k, v in I.items():
    t = v.get('attr', {}); dmg = t.get('minecraft:generic.attack_damage'); arm = t.get('minecraft:generic.armor')
    if k.startswith('storagedrawers'): continue
    if v.get('slot') in SLOT and arm: typ = SLOT[v['slot']]
    elif dmg and dmg >= 1.5: typ = 'Weapon or tool'
    else: continue
    sp = v.get('spells') or []
    g.append([v['name'], typ, r1(dmg + 1) if typ[0] == 'W' else None, r1(4 + t.get('minecraft:generic.attack_speed', 0)) if typ[0] == 'W' else None, r1(arm), r1(t.get('minecraft:generic.armor_toughness')), v.get('wear'), ', '.join(sorted(title(s) for s in sp)) or None, 'Yes' if v.get('wl') else None, 'Yes' if v.get('class_bonus') or any(not x.startswith(('minecraft:', 'legendarysurvival')) for x in t) else None, mod(k), k])
save('gear', 'Weapons and armour, 1.21.1', 'Before levels, forging quality and enchantments.', [('name', 'Piece', 'k'), ('type', 'Type', 'f'), ('damage', 'Damage', 'n'), ('speed', 'Attacks a second', 'n'), ('armour', 'Armour', 'n'), ('tough', 'Toughness', 'n'), ('durability', 'Durability', 'n'), ('skill', 'Skill', ''), ('levels', 'Gains levels', 'f'), ('bonus', 'Leaning or bonus', 'f'), ('mod', 'Mod', 'f'), ('id', 'Id', '')], g)
save('prices', 'What the Selling Bin pays, 1.21.1', 'Plain goods, one piece. 100 bronze are one silver coin, 100 silver one gold coin.', [('name', 'Goods', 'k'), ('bronze', 'Bronze', 'n'), ('quality', 'Quality pays more', 'f'), ('mod', 'Mod', 'f'), ('id', 'Id', '')],
     [[v['name'], v['price'], quality(v), mod(k), k] for k, v in I.items() if v.get('price')])
mon = [[title(k), COINS['bronze'].get(k) or COINS['bronze'].get(COINS['same'].get(k)), mod(k), k] for k in D['mobs'] if k in COINS['bronze'] or k in COINS['same']]
save('monsters', 'Monsters and their coins, 1.21.1', 'The real amount varies by a fifth. Hostile monsters that are not listed are paid by health, damage and armour, at most 1500 bronze.', [('name', 'Monster', 'k'), ('bronze', 'Bronze', 'n'), ('mod', 'Mod', 'f'), ('id', 'Id', '')], [m for m in mon if m[1]])
S = ['spring', 'summer', 'autumn', 'winter']; crops = []
for k, v in D['blocks'].items():
    s = [x.title() for x in S if f'sereneseasons:{x}_crops' in v.get('tags', [])]
    if 'sereneseasons:year_round_crops' in v.get('tags', []): s = ['All year']
    if s: crops.append([v.get('name') or title(k), s, mod(k), k])
save('crops', 'Crops and their seasons, 1.21.1', '', [('name', 'Plant', 'k'), ('seasons', 'Grows in', 'f'), ('mod', 'Mod', 'f'), ('id', 'Id', '')], crops)
save('structures', 'Buildings and the landscapes they can stand in, 1.21.1', '', [('name', 'Building', 'k'), ('lands', 'Landscapes', 'n'), ('mod', 'Mod', 'f'), ('id', 'Id', '')], [[title(k), v['reachable'], mod(k), k] for k, v in D2['structures'].items() if v['sets'] and v['reachable']])
save('mods', 'Mods, 1.20.1 and 1.21.1', '', [('name', 'Mod', 'k'), ('old', '1.20.1', ''), ('new', '1.21.1', ''), ('status', 'What became of it', 'f'), ('kind', 'Kind', 'f'), ('note', 'Note', ''), ('id', 'Id', '')],
     [[m['name'], m['v1201'] or None, m['v1211'] or None, m['status'], m['kind'].title(), {'Jar lies in the folder, switched off': 'No version for 1.21.1 yet'}.get(m['note'], m['note'].replace('Your choice of mods, not reversed', '').replace('not in the 1.21.1 folder. ', 'Not taken along') or None), m['id']] for m in MODS])
LOOK = {'Preserved': 'Works on the test server', 'Migrated but unvalidated': 'Loads, needs a look in the game', 'Superseded by native compatibility': 'Not needed any more', 'No longer applicable': 'Its mod is gone'}
save('integrations', 'Integrations on 1.21.1', '', [('name', 'Integration', 'k'), ('area', 'Area', 'f'), ('status', 'On 1.21.1', 'f'), ('note', 'What was found or done', ''), ('id', 'Id', '')], [[i['name'], i['area'], LOOK[i['status_1.21.1']], i['note'], i['id']] for i in load(a.audit / 'integrations.json')])
c = load(a.audit / 'coverage.json'); src = Path(__file__).parent.parent / 'src' / 'generated' / 'edition1211.json'
src.write_text(json.dumps(dict(counts=c['counts'], systems=c['systems'], mods=load(a.audit / 'mod_counts.json')), ensure_ascii=False, indent=1) + '\n', 'utf8')
