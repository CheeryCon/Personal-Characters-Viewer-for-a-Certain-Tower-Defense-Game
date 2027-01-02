#!/usr/bin/env python3
"""Builds restore files for CheeryCon's Arknights wiki from the game's own data.
  python3 arknights_gen.py "Phantom" "Tragodia" [--layout layout.json] [--text-only] [--out file.json]
Needs: Python 3.9+, pillow, numpy, and raw.githubusercontent.com or github.com with git."""
import argparse, base64, difflib, gzip, io, json, os, re, subprocess, sys, urllib.error, urllib.request, zipfile
from urllib.parse import quote, unquote
import numpy as np
from PIL import Image

DATA = 'https://raw.githubusercontent.com/ArknightsAssets/ArknightsGamedata/master/en/gamedata/excel/'
ICON = 'https://raw.githubusercontent.com/ArknightsAssets/ArknightsAssets2/cn/assets/dyn/arts/'
ARTS = ['https://raw.githubusercontent.com/PuppiizSunniiz/Arknight-Images/main/characters/',
        'https://raw.githubusercontent.com/fexli/ArknightsResource/main/charpack/']
CHIBI = 'https://raw.githubusercontent.com/isHarryh/Ark-Models/main/models/'
LAYOUT = 'https://torappu.prts.wiki/assets/char_illust_layout/layout.json'
WIKI = 'https://raw.githubusercontent.com/CheeryCon/Personal-Characters-Viewer-for-a-Certain-Tower-Defense-Game/main/pics/text.json'
CACHE = os.environ.get('AK_CACHE', 'ak_cache')
USE_GIT = os.environ.get('AK_GIT') == '1'  # switches on by itself when the raw address is blocked
WARN = []
def warn(s):
    if s not in WARN: WARN.append(s)

def from_git(url):
    """the same file through github.com: a clone without contents, then only the files that are needed"""
    owner, repo, ref, path = unquote(url.split('raw.githubusercontent.com/')[1]).split('/', 3)
    d = os.path.join(CACHE, 'git_' + repo)
    if not os.path.isdir(d):
        p = subprocess.run(['git', 'clone', '-q', '--depth', '1', '--filter=blob:none', '--no-checkout', '-b', ref, f'https://github.com/{owner}/{repo}.git', d], capture_output=True, text=True, timeout=400)
        if p.returncode: sys.exit(f'STOP: github.com cannot be reached either, so no file can be made here. Tell me this.\n{p.stderr.strip()[-300:]}')
    p = subprocess.run(['git', '-C', d, 'show', f'HEAD:{path}'], capture_output=True, timeout=180)
    if p.returncode: raise FileNotFoundError(path)
    return p.stdout
def fetch(url):
    global USE_GIT
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, re.sub(r'[^\w.-]', '_', url.split('//')[1]))
    if not os.path.exists(f):
        b = None; raw = 'raw.githubusercontent.com/' in url
        if not (raw and USE_GIT):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=180) as r: b = r.read()
            except Exception as e:
                if not raw or isinstance(e, urllib.error.HTTPError) and e.code == 404: raise
                USE_GIT = True; print('raw.githubusercontent.com is blocked here, using github.com instead')
        if b is None: b = from_git(url)
        open(f, 'wb').write(b)
    return open(f, 'rb').read()
def table(n, *keys):
    d = json.loads(fetch(DATA + n + '.json'))
    for k in keys: d = d.get(k, d)
    return d
C = table('character_table', 'characters'); S = table('skill_table', 'skills'); U = table('uniequip_table')
BE = table('battle_equip_table', 'equips'); B = table('building_data'); R = table('range_table')
T = table('gamedata_const')['termDescriptionDict']; TEAM = table('handbook_team_table'); SKIN = table('skin_table', 'charSkins')
BRAND = {x['skinGroupId']: b['brandName'] for b in table('skin_table')['brandList'].values() for x in b.get('groupList') or []}

# ---------- text ----------
COLOUR = {'vup': 'blue', 'kw': 'blue', 'talpu': 'blue', 'vdown': 'red', 'rem': 'orange'}
def num(v, f=''):
    if f == ':0.0' and abs(v * 10 - round(v * 10)) < 1e-4: return f'{v:.1f}'  # the game shows 2.0 here, not 2
    return f"{round(v * 100 if '%' in f else v, 4):g}" + ('%' if '%' in f else '')
def fill(s, boards):
    """{key:0%} -> value, or a/b/c... when it changes with the skill rank"""
    boards = [{k.lower(): v for k, v in b.items()} for b in boards]
    def sub(m):
        neg, key, f = m[1], m[2].lower(), m[3] or ''
        if key not in boards[0]: warn(f'unknown value {{{m[2]}}}'); return m[0]
        v = [num(-b[key] if neg else b[key], f) for b in boards]
        if len(set(v)) == 1: return v[0]
        sign = '-' if all(x[0] == '-' for x in v) else ''  # -20/25/30, the sign once
        return sign + '/'.join(x.rstrip('%')[len(sign):] for x in v) + ('%' if '%' in f else '')
    return re.sub(r'(?<![:\w])\{(-?)([A-Za-z_][\w@.\[\]]*)(:[^}]*)?\}', sub, s)
TAG = re.compile(r'<([@$])([\w.]+)>((?:(?!<[@$]|</>).)*)</>', re.S)
# only real markup is removed: words the game itself writes in < >, such as <Support Devices> and <Substitute>, stay
MARKUP = re.compile(r'</>|<[@$][^<>]*>|</?(?:i|b|u|color|size)(?:=[^<>]*)?>')
def conv(s, underline, seen=()):
    """game tags -> wiki marks. Underlined terms are kept only when underline=True."""
    def sub(m):
        kind, tag, txt = m[1], m[2], m[3]
        if kind == '@':
            c = COLOUR.get(tag.split('.')[-1])
            if not c: warn(f'unknown colour tag {tag}')
            return '{' + c + ':' + txt + '}' if c else txt
        if not underline or tag in seen or tag not in T: return txt
        t = T[tag]
        gap = txt[len(txt.rstrip()):]; txt = txt.rstrip()
        return f"[[{txt}::{t['termName']}::{conv(t['description'], True, seen + (tag,))}]]" + gap
    s += '</>' * (len(re.findall(r'<[@$]', s)) - s.count('</>'))  # some game texts forget to close a tag
    while True:
        n = TAG.sub(sub, s)
        if n == s: break
        s = n
    return MARKUP.sub('', s).replace('\\n', '\n')
def strip_bonus(s):
    s = re.sub(r'<@ba\.talpu>([\d.]+%?) ?(\([^()<]*\))</>', r'\1 <@ba.talpu>\2</>', s)  # the new number can sit inside the tag too
    return re.sub(r'\s*<@ba\.talpu>.*?</>( ?)', lambda m: m[1], s).strip()
def board(x): return {b['key']: b['value'] for b in x or []}
def per_rank(v):
    v = [f'{x:g}' for x in v]
    return v[0] if len(set(v)) == 1 else '/'.join(v)
LIST = re.compile(r'(?<![\w./])\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?){2,9}%?')
def outside(s, pattern, f):
    """apply f to matches that are not inside { }"""
    def g(m): h = s[:m.start()]; return f(m) if h.count('{') == h.count('}') else m[0]
    return pattern.sub(g, s)
EXACT = {}
def skill_text(lv, name):
    t = _skill_text(lv, name)
    return t if name in EXACT else outside(t, LIST, lambda m: '{' + m[0] + '}')  # the wiki only reads a rank list inside { }
def _skill_text(lv, name):
    ds = [l['description'] or '' for l in lv]; bb = [{**board(l['blackboard']), 'duration': board(l['blackboard']).get('duration', l['duration'])} for l in lv]
    if len(set(ds)) == 1: return conv(fill(ds[0], bb), False)
    # the wording itself changes with rank: {colour:first|second|...}
    parts = [re.split(r'(<@[\w.]+>.*?</>)', d) for d in ds]
    if len({len(p) for p in parts}) == 1:
        out = ''
        for i in range(len(parts[0])):
            seg = [p[i] for p in parts]
            if len(set(seg)) == 1: out += fill(seg[0], bb); continue
            one = [re.fullmatch(r'<@([\w.]+)>(.*?)</>', x, re.S) for x in seg]
            if all(one) and len({o[1] for o in one}) == 1:
                out += f'<@{one[0][1]}>' + '|'.join(fill(o[2], [b]) for o, b in zip(one, bb)) + '</>'; continue
            break
        else: return conv(out, False)
    EXACT[name] = [conv(fill(d, [b]), False) for d, b in zip(ds, bb)]; return EXACT[name][-1]

# ---------- potential and module-stage bonuses ----------
NUM = re.compile(r'(?<![\d.#])(\d+(?:\.\d+)?)(?!\d|\.\d)')
def swaps(a, b):
    """'10>13, 10#2>12' turning text a into b, or None if more than numbers changed. Counts numbers inside popups too, as the wiki does."""
    if re.sub(r'\s+', '', NUM.sub('#', a)) != re.sub(r'\s+', '', NUM.sub('#', b)): return None
    x, y = NUM.findall(a), NUM.findall(b); out = []; seen = {}
    for p, q in zip(x, y):
        seen[p] = seen.get(p, 0) + 1
        if p != q: out.append(f'{p}>{q}' if x.count(p) == 1 else f'{p}#{seen[p]}>{q}')
    return ', '.join(out)
def stage_merge(a, b):
    """stage 2 and stage 3 text -> (tdesc, tdesc3)"""
    if a == b: return a, ''
    t = lambda s: re.findall(r'\d+(?:\.\d+)?|\w+|\s+|[^\w\s]', s)
    x, y = t(a), t(b); out = []; extra = ''
    for op, i, j, k, l in difflib.SequenceMatcher(None, x, y, False).get_opcodes():
        p, q = ''.join(x[i:j]), ''.join(y[k:l])
        if op == 'equal': out.append(p)
        elif op == 'replace' and not re.search(r'[{}|\[\]]', p + q): out.append('{|' + p + '|' + q + '}')
        elif op == 'insert' and not extra: out.append('[+]'); extra = q
        else: return None
    s = ''.join(out)
    if extra:  # the wiki adds the spaces around [+] itself
        s = re.sub(r'(?<=\S)\[\+\](?=\S)', ' [+] ', s) if extra[0].isspace() and extra[-1].isspace() else s
    return s, extra.strip() if extra else ''
def stage_text(tdesc, tdesc3, n):
    s = re.sub(r'\{\|([^{}|]*)\|([^{}|]*)\}', lambda m: m[n - 1], tdesc)
    if '[+]' in s: s = s.replace('[+]', tdesc3 if n == 3 else '')
    elif n == 3 and tdesc3: s += ' ' + tdesc3
    return s
squash = lambda s: re.sub(r'\s+([,.;:/)%])', r'\1', re.sub(r'\s+', ' ', s)).strip()

# ---------- pictures, ranges, positions ----------
def places(path):
    """the same picture can be one folder higher or lower, or spelled in small letters"""
    d, n = path.rsplit('/', 1); out = [d]
    if d == 'charavatars': out.append('charavatars/elite')
    if d == 'charavatars/elite': out.append('charavatars')
    if d == 'camplogo': out.append('camplogo/linkage')
    return list(dict.fromkeys(f'{x}/{y}' for y in (n, n.lower()) for x in out))
def pic(path, required=True):
    for q in places(path):
        try: return 'data:image/png;base64,' + base64.b64encode(fetch(ICON + quote(q))).decode()
        except Exception: pass
    if required: warn(f'picture not found: {path}')
    return ''
def portrait(k, n):
    v = pic(f'charportraits/{k}_{n}.png', False)
    if not v: warn(f'no Elite {0 if n == 1 else 2} library portrait for {k}')
    return v
def art_file(name):
    for a in ARTS:
        try: return fetch(a + quote(name) + '.png')
        except Exception: pass
    warn(f'art not found: {name}'); return None
def grid(rid, who=''):
    """7x7 grid, numbered by row. The operator stands on 24 (or on o21-o23 for long ranges)."""
    return grid_of([(q['row'], q['col']) for q in R[rid]['grids']], who, rid)
def grid_of(g, who='', rid=''):
    off = max(0, max(c for _, c in g) - 3); o = 24 - off
    if max(abs(r) for r, _ in g) > 3 or min(c for _, c in g) + 3 - off < 0: warn(f'{who}: range {rid} is larger than the 7x7 grid; draw it by hand')
    g = [(r, c) for r, c in g if abs(r) <= 3 and 0 <= c + 3 - off <= 6]
    return (f'o{o},' if off else '') + ','.join(map(str, sorted(o + r * 7 + c for r, c in g if (r, c) != (0, 0))))
def place(png, pos, size):
    """game position -> wiki [x, y, size], measured on the visible part of the art"""
    a = np.asarray(Image.open(io.BytesIO(png)).convert('RGBA').resize((200, 200), Image.BILINEAR))[:, :, 3] > 40
    ys, xs = np.where(a.any(1))[0], np.where(a.any(0))[0]
    l, r, t, b = xs[0] / 200, (xs[-1] + 1) / 200, ys[0] / 200, (ys[-1] + 1) / 200
    cx = pos[0] - 9.6 + ((l + r) / 2 - .5) * size[0]; cy = pos[1] - 98.5 - ((t + b) / 2 - .5) * size[1]
    return [round(float(v), 4) for v in (cx / 1512, -cy / 720, (b - t) * size[1] / 720)]

# ---------- the entry ----------
CLS = {'PIONEER': 'Vanguard', 'WARRIOR': 'Guard', 'TANK': 'Defender', 'SNIPER': 'Sniper', 'CASTER': 'Caster', 'MEDIC': 'Medic', 'SUPPORT': 'Supporter', 'SPECIAL': 'Specialist'}
GLOW = {'grey': '#bfbfbf', 'red': '#6a2a1e', 'blue': '#1e4a8a', 'yellow': '#8a6d0f', 'green': '#1e6a34', 'purple': '#a98fe0'}
ROOM = {'CONTROL': 'Control Center', 'TRADING': 'Trading Post', 'MANUFACTURE': 'Factory', 'POWER': 'Power Plant', 'DORMITORY': 'Dormitory', 'WORKSHOP': 'Workshop', 'HIRE': 'HR Office', 'TRAINING': 'Training Room', 'MEETING': 'Reception Room'}
STAT = {'max_hp': 'hp', 'atk': 'atk', 'def': 'def', 'attack_speed': 'aspd', 'magic_resistance': 'res', 'cost': 'cost', 'respawn_time': 'redeploy', 'block_cnt': 'block'}
SPTYPE = {'INCREASE_WITH_TIME': 'Auto recovery', 'INCREASE_WHEN_ATTACK': 'Offensive recovery', 'INCREASE_WHEN_TAKEN_DAMAGE': 'Defensive recovery'}
elite = lambda cond: {'0': '', '1': '1', '2': '2'}[cond['phase'][-1]]
redeploy_label = lambda s: 'Fast' if s < 20 else 'Average' if s < 60 else 'Slow' if s <= 80 else 'Very Slow'
aspd_label = lambda s: 'Very Fast' if s < .8 else 'Fast' if s <= 1 else 'Average' if s <= 1.2 else 'Slightly Slow' if s <= 1.6 else 'Slow'

def stats(k, plus=None):
    """_min0 = E0 Lv1, '' = E0 max, 1 = E1 max, 2 = E2 max"""
    p = C[k]['phases']; o = {}; plus = plus or {}
    at = lambda i, j, a: p[i]['attributesKeyFrames'][j]['data'][a]
    for n, a in (('hp', 'maxHp'), ('atk', 'atk'), ('def', 'def')):
        o[n + '_min0'] = f'{at(0, 0, a):g}'
        for i in range(len(p)):
            lo, hi = at(i, 0, a), at(i, -1, a); x = plus.get(a, 0) if i == 2 else 0
            if plus.get(a) and len(p) < 3 and i == len(p) - 1: x = plus[a]
            jump = i and (lo != at(i - 1, -1, a) or x)
            o[n + ('' if not i else str(i))] = f'{lo + x:g}~{hi + x:g}' if jump and lo != hi else f'{hi + x:g}'
    for n, a in (('cost', 'cost'), ('block', 'blockCnt'), ('res', 'magicResistance')):
        for i in range(len(p)): o[n + ('' if not i else str(i))] = f"{at(i, -1, a) + (plus.get(a, 0) if i == len(p) - 1 else 0):g}"
    d = p[0]['attributesKeyFrames'][0]['data']
    o.update(redeploy=redeploy_label(d['respawnTime']), redeploy_val=f"{d['respawnTime']:g}", aspd=aspd_label(d['baseAttackTime']), aspd_val=f"{d['baseAttackTime']:g}")
    return o
def trait_parts(c):
    t = [x for x in ((c.get('trait') or {}).get('candidates') or [])]
    return (t[0].get('overrideDescripton') if t else None) or c['description'] or '', board(t[0]['blackboard']) if t else {}
def talents(c):
    out = []
    for t in c['talents'] or []:
        cs = [x for x in t['candidates'] or [] if x['description'] and not x.get('isHideTalent')]
        if not cs: continue
        vers = []
        groups = {}
        for x in cs: groups.setdefault((x['unlockCondition']['phase'], x['unlockCondition']['level']), []).append(x)
        for (_, lvl), g in groups.items():
            g.sort(key=lambda x: x['requiredPotentialRank']); base = g[0]; d = conv(base['description'], True)
            v = dict(name=base['name'], reqE=elite(base['unlockCondition']), reqL=str(lvl) if lvl > 1 else '', reqP='', desc=d, tpot='', tswap='')
            vers.append(v)
            if base['requiredPotentialRank']: v['reqP'] = str(base['requiredPotentialRank'] + 1)
            for x in g[1:]:
                s = swaps(d, conv(strip_bonus(x['description']), True)); p = str(x['requiredPotentialRank'] + 1)
                # the wiki shows a swap as "13% (+3%)", so it is only right when the game's text has such a bonus and the name stays the same
                if s and not v['tswap'] and x['name'] == base['name'] and '<@ba.talpu>' in x['description']: v.update(tpot=p, tswap=s)
                elif s != '' or x['name'] != base['name']: vers.append({**v, 'name': x['name'], 'reqP': p, 'desc': conv(x['description'], True), 'tpot': '', 'tswap': ''})
        o = vers[0]; o['alts'] = []
        for v in vers[1:]:
            if v['name'] != o['name']: v['rename'] = v['name']
            del v['name']
            if o['tswap'] and not v['tswap']: v['tswap'] = '-'
            o['alts'].append(v)
        if not o['alts']: del o['alts']
        out.append(o)
    return out
def skills(c):
    out = []
    for a in c['skills'] or []:
        if not a['skillId']: continue
        s = S[a['skillId']]; lv = s['levels']; passive = lv[0]['skillType'] == 'PASSIVE'
        o = dict(name=lv[0]['name'], rec='' if passive else SPTYPE.get(lv[0]['spData']['spType'], ''), act=lv[0]['skillType'].capitalize(),
                 init='' if passive else per_rank([l['spData']['initSp'] for l in lv]), sp='' if passive else per_rank([l['spData']['spCost'] for l in lv]),
                 dur='' if max(l['duration'] for l in lv) <= 0 else per_rank([l['duration'] for l in lv]),
                 desc=skill_text(lv, lv[0]['name']), reqE=elite(a['unlockCond']), reqP='', tags='', icon=pic(f"skills/skill_icon_{s.get('iconId') or a['skillId']}.png"))
        if lv[0]['name'] in EXACT: o['ranks'] = {'of': o['desc'], 't': EXACT.pop(lv[0]['name'])}
        rs = {l['rangeId'] for l in lv} - {None}
        if rs: o['rangeGrid'] = grid(lv[-1]['rangeId'] or sorted(rs)[-1], lv[0]['name'])
        if len(rs) > 1 or rs and any(not l['rangeId'] for l in lv): o['ranges'] = {'of': o['rangeGrid'], 't': [grid(l['rangeId'], lv[0]['name']) if l['rangeId'] else '' for l in lv]}
        out.append(o)
    return out
def module_range(k, q, name):
    """a module that always makes the operator's own range bigger -> {'rangeS1': grid}; S2 if it starts at stage 2"""
    base = C[k]['phases'][-1]['rangeId']; had = (trait_parts(C[k])[0] or '').lower(); out = {}; last = None
    for p in BE[q]['phases']:
        lv = p['equipLevel']; new = None; n = 0; said = []; hidden = None
        for part in p['parts']:
            if part['isToken']: continue
            for b in ('overrideTraitDataBundle', 'addOrOverrideTalentDataBundle'):
                for x in ((part[b] or {}).get('candidates') or [])[:1]:
                    d = conv(x.get('additionalDescription') or x.get('overrideDescripton') or x.get('upgradeDescription') or '', False); d = re.sub(r'\{\w+:([^{}]*)\}', r'\1', d)
                    if not d and x.get('rangeId'): hidden = x['rangeId']
                    m = re.search(r'range (expand|extend|\+\d)|(expand|extend)\w* (the )?(attack )?range', d, re.I)
                    if not m or 'extended</> attack range' in had and 'extended attack range' in d.lower(): continue
                    said.append(d); e = board(x['blackboard']).get('ability_range_forward_extend')
                    if re.match(r'attack range \+\d', d, re.I) and e: n = int(e)
                    elif re.match(r'range expands', d, re.I) and x.get('rangeId'): new = x['rangeId']
        if any(re.search(r'(^|[/\n.;] ?)attack range expands$', d, re.I) for d in said) and hidden: new = hidden
        if new: g = grid(new, name)
        elif n and len({c['row'] for c in R[base]['grids']}) == 1:  # one straight row: the same row, n tiles longer
            far = max(c['col'] for c in R[base]['grids']); g = ','.join([grid(base, name)] + [str(24 + far + i + 1) for i in range(n)]) if far + n <= 3 else ''
            if not g: warn(f'{name}: its longer range does not fit the 7x7 grid; draw it by hand')
        else:
            if said and not any(w.startswith(name + ': this text is about range') for w in WARN): warn(f'{name}: this text is about range, but not a range that is always bigger, so it is not drawn: {said[0]}')
            continue
        if g and g != last: out[f'rangeS{lv}'] = g; last = g
    if out: warn(f"{name}: the module makes the attack range bigger, and the script added it ({', '.join(out)}); ask me to check the shape in my game")
    return out
def mod_id(q): return 'm' + q.replace('uniequip_', '').replace('_', '')
def modules(k):
    c = C[k]; out = []; raw, tb = trait_parts(c); trait = conv(fill(raw, [tb]), False)
    for q in U['charEquip'].get(k, []):
        e = U['equipDict'][q]
        if e['type'] == 'INITIAL' or q not in BE:
            out.append(dict(name=e['uniEquipName'], meta='', stage='', talent='', mtrait=trait, tdesc='', reqE='2', reqP='', desc='', icon='')); continue
        ph = BE[q]['phases']; t2 = e['typeName2'] or ''; greek = {'A': 'α', 'B': 'β', 'D': 'Δ'}.get(t2)
        o = dict(name=e['uniEquipName'], meta=f"{e['typeName1']} {greek}" if greek else f"{e['typeName1']}-{t2}", stage='3', talent='', mtrait=trait, tdesc='', reqE='2', reqP='', desc='',
                 icon=pic(f"ui/uniequiptype/{e['typeIcon']}.png"), glow=GLOW.get(e['equipShiningColor'], GLOW['grey']), mid=mod_id(q))
        for p in ph[0]['parts']:  # trait: replaced, extended, or only its numbers changed
            if p['isToken']:
                continue
            for x in ((p['overrideTraitDataBundle'] or {}).get('candidates') or [])[:1]:
                bb = {**tb, **board(x['blackboard'])}
                if x.get('overrideDescripton'): o['mtrait'] = conv(fill(x['overrideDescripton'], [bb]), True)
                elif p['target'] == 'TRAIT_DATA_ONLY': o['mtrait'] = conv(fill(raw, [bb]), True)
                if x.get('additionalDescription'): o['mtrait'] += '\n' + conv(fill(x['additionalDescription'], [bb]), True)
        o.update(module_range(k, q, o['name']))
        st = {}
        for p in ph:
            for b in p['attributeBlackboard']:
                if b['key'] in STAT: o[f"{STAT[b['key']]}_s{p['equipLevel']}"] = f"{b['value']:g}"
                else: warn(f"{o['name']}: unknown module stat {b['key']}")
            for part in p['parts']:
                for x in ((part['addOrOverrideTalentDataBundle'] or {}).get('candidates') or []):
                    d = x.get('upgradeDescription')
                    if not d: continue
                    if part['isToken']: continue
                    st.setdefault(x['name'], {}).setdefault(p['equipLevel'], {})[x['requiredPotentialRank']] = d
        for n, (name, lv) in enumerate(st.items()):
            if n: warn(f"{o['name']} also upgrades {name}; only the first talent fits, add the rest by hand"); break
            txt = {s: conv(v[min(v)], True) for s, v in lv.items()}; m = stage_merge(txt.get(2, txt.get(3)), txt.get(3, txt.get(2)))
            if 2 not in txt: warn(f"{o['name']}: {name} is only upgraded at stage 3")
            odd = not m or any(swaps(txt[s], conv(strip_bonus(v[r]), True)) is None for s, v in lv.items() for r in sorted(v)[1:])
            if odd:  # the wiki gets the game's whole text for each stage and potential
                last = txt[max(txt)]; o.update(talent=name, tdesc=last); e = o['exact'] = {}
                for s in (2, 3):
                    v = lv.get(s)
                    if not v: continue
                    rs = sorted(v); e[str(s)] = conv(v[rs[0]], True)
                    for r in rs[1:]: e['pot'] = str(r + 1); e[f'{s}p'] = conv(v[r], True)
                    if len(rs) > 2: warn(f"{o['name']} stage {s}: more than one potential changes it; only the last is kept")
                continue
            o.update(talent=name, tdesc=m[0]);
            if m[1]: o['tdesc3'] = m[1]
            for s, v in lv.items():
                for r in sorted(v)[1:]:
                    w = swaps(txt[s], conv(strip_bonus(v[r]), True))
                    if w: o['tpot'] = str(r + 1); o['tswap'] = ''; o[f'tswap{s}'] = w
        if 'exact' in o: [o.pop(x, None) for x in ('tdesc3', 'tswap', 'tswap2', 'tswap3')]; o['tpot'] = '-'; o['exact']['of'] = o['tdesc']
        if o['tdesc'] and not any('tswap' + s in o for s in '23'): o['tpot'] = '-'  # otherwise the wiki adds the normal talent's bonus
        out.append(o)
    return out
def bases(k):
    out = []
    for s in B['chars'].get(k, {}).get('buffChar', []):
        for j, x in enumerate(s['buffData']):
            b = B['buffs'][x['buffId']]
            out.append(dict(name=b['buffName'], meta=ROOM.get(b['roomType'], b['roomType']), reqE=elite(x['cond']), desc=conv(b['description'], True),
                            replaces=B['buffs'][s['buffData'][j - 1]['buffId']]['buffName'] if j else '', reqL='', reqP='', icon=pic(f"building/skills/{b['skillIcon']}.png")))
            if x['cond']['level'] > 1: out[-1]['reqL'] = str(x['cond']['level'])
    return out
def summon_skills(tk):
    """the summon's own skills; `follows` is the operator skill (1 to 3) whose level it uses"""
    c = C[tk]; out = []; seen = set()
    own = next((v['skills'] or [] for k, v in C.items() if k.startswith('char_') and tk in (v.get('displayTokenDict') or {})), [])
    ids = [a['skillId'] for a in c['skills'] or []]
    for i, a in enumerate(c['skills'] or []):
        q = a['skillId']
        if not q or q in seen: continue
        seen.add(q); name = S[q]['levels'][0]['name']
        if not any(l['description'] for l in S[q]['levels']): warn(f"{c['name']}: its skill {name} has no text in the game files, so it is left out"); continue
        at = i
        if ids.count(q) > 1: at = next((n for n, x in enumerate(own) if x.get('overrideTokenKey') == tk), i)  # one skill for every slot
        o = skills({'skills': [a]})[0]; o.pop('tags'); o.pop('reqP')
        o['reqE'] = max(o['reqE'] or '0', elite(own[at]['unlockCond']) or '0' if at < len(own) else '0').replace('0', '')
        o['follows'] = '' if at == len(out) else str(at + 1); o['sid'] = q; out.append(o)
    return out
def bonus(a, b):
    """what a potential changes in a summon's text: '10>13', or '10% DEF>13% DEF' when the game shows the bonus after a word. None = more than numbers changed"""
    x = conv(a, True); w = swaps(x, conv(strip_bonus(b), True))
    if not w: return w
    new = conv(strip_bonus(b), True); m = re.findall(r'(?<![\d.])(\d+(?:\.\d+)?)(%?)( [A-Za-z]+) ?<@ba\.talpu>\(', b); out = []
    for z in w.split(', '):
        o, n = z.split('>'); o = o.split('#')[0]
        t = next((u + k for v, u, k in m if v == n and x.count(o + u + k) == 1), '')
        out.append(f'{o}{t}>{n}{t}' if t else z)
    return ', '.join(out)
def seen_talents(c):
    """a summon's visible talents: [(name, {(elite, potential): text})]"""
    out = []
    for t in c['talents'] or []:
        v = {(int(elite(x['unlockCondition']) or 0), x['requiredPotentialRank']): x['description'] for x in t['candidates'] or [] if x['name'] and x['description'] not in (None, '', '-') and not x.get('isHideTalent')}
        if v: out.append((next(x['name'] for x in t['candidates'] if x['name'] and x['description'] not in (None, '', '-')), v))
    return out
def joined(ts, e, p):
    """the text shown at this elite and potential; a second talent gets its own line with its name"""
    out = []
    for i, (n, v) in enumerate(ts):
        k = [x for x in v if x[0] <= e and x[1] <= p]
        if k: out.append((n + ': ' if i else '') + v[max(k)])
    return '\n'.join(out)
def talent_fields(ts, elites):
    """tdesc (first text), tdesc1 / tdesc2 (only if the text changes), tpot, tswap..., and tfull... when a potential changes more than numbers"""
    o = {}; last = None
    for e in elites:
        d = joined(ts, e, 0); n = '' if last is None else str(e); w = full = ''
        for p in sorted({p for _, v in ts for _, p in v if p}):
            x = joined(ts, e, p)
            if x == d: continue
            z = bonus(d, x) if d else None; o['tpot'] = str(p + 1)
            if z is None: full = conv(x, True); w = ''
            elif z: w = z
        t = conv(d, True)
        if (t, w, full) != last:
            o['tdesc' + n] = t
            if w: o['tswap' + n] = w
            elif n and o.get('tswap'): o['tswap' + n] = '-'  # the first text's numbers don't apply here
            if full: o['tfull' + n] = full
        last = (t, w, full)
    return o
def summon_talent(c):
    ts = seen_talents(c)
    if not ts: return {}, 0
    es = sorted({e for _, v in ts for e, _ in v})
    return {'tname': ts[0][0], **talent_fields(ts, es)}, min(es)
TOKSTAT = {'max_hp': 'maxHp', 'atk': 'atk', 'def': 'def', 'cost': 'cost'}
def summon_versions(k, base):
    """one complete entry for each module stage that changes a summon"""
    c = C[k]; out = []; toks = [t for t in c.get('displayTokenDict') or {} if t in C]
    for q in U['charEquip'].get(k, []):
        if q not in BE or not toks: continue
        name = U['equipDict'][q]['uniEquipName']; over = {t: {} for t in toks}; extra = {t: {} for t in toks}; plus = {t: {} for t in toks}; slow = {}
        for p in BE[q]['phases']:
            lv = p['equipLevel']; hit = set()
            for a in p['parts']:
                if not a['isToken']: continue
                for x in ((a['overrideTraitDataBundle'] or {}).get('candidates') or [])[:1]:
                    for t in toks:
                        raw, tb = trait_parts(C[t]); bb = {**tb, **board(x['blackboard'])}
                        if x.get('overrideDescripton'): extra[t]['desc'] = conv(fill(x['overrideDescripton'], [bb]), True); hit.add(t)
                        elif x.get('additionalDescription'): extra[t]['desc'] = (conv(fill(raw, [tb]), True) + '\n' + conv(fill(x['additionalDescription'], [bb]), True)).strip(); hit.add(t)
                for x in ((a['addOrOverrideTalentDataBundle'] or {}).get('candidates') or []):
                    d = x.get('upgradeDescription')
                    if not d: continue
                    at = [x['tokenKey']] if x.get('tokenKey') in toks else [t for t in toks if any(n == x.get('name') for n, _ in seen_talents(C[t]))] or (toks if len(toks) == 1 else [])
                    if not at: warn(f"{name} stage {lv} changes a summon's talent ({x.get('name')}), but not which summon; add it by hand")
                    for t in at:
                        if over[t].get('lv', {}).get(x['name']) != lv: over[t].setdefault('t', {})[x['name']] = {}; over[t].setdefault('lv', {})[x['name']] = lv
                        over[t]['t'][x['name']][(2, x['requiredPotentialRank'])] = d; hit.add(t)
            for t, v in (p.get('tokenAttributeBlackboard') or {}).items():
                if t not in toks: continue
                for key, val in board(v).items():
                    if key in TOKSTAT: plus[t][TOKSTAT[key]] = val; hit.add(t)
                    elif key == 'respawn_time': slow[t] = val; hit.add(t)
                    elif key == 'attack_speed': warn(f"{name} stage {lv} gives {C[t]['name']} ASPD {val:+g}; the wiki only shows its attack interval, so this is not shown")
            for t in toks:
                if t not in hit: continue
                ts = [(n, over[t].get('t', {}).get(n) or v) for n, v in seen_talents(C[t])]; ts += [(n, v) for n, v in over[t].get('t', {}).items() if n not in [x for x, _ in ts]]
                f = {**talent_fields(ts, [2]), 'tname': ts[0][0]} if ts else {}
                if slow.get(t): f['redeploy_val'] = f"{C[t]['phases'][0]['attributesKeyFrames'][0]['data']['respawnTime'] + slow[t]:g}"
                b = next((x for x in base if x['name'] == C[t]['name']), {})
                out.append(summon(t, b.get('reqE', ''), mod_id(q), str(lv) if lv > 1 else '', plus[t], **{'tdesc': '', **f, **extra[t]}))
    return out
def summon(tk, reqE='', mod='', modFrom='', plus=None, **over):
    """one summon; pass mod=<module mid>, modFrom='2' or '3' for a version tied to a module stage"""
    c = C[tk]; o = dict(name=c['name'], spot='Melee tiles' if c['position'] == 'MELEE' else 'Ranged tiles' if c['position'] == 'RANGED' else 'All deployment spots', icon=pic(f'charavatars/{tk}.png', False), reqE=reqE, mod=mod, modFrom=modFrom,
                        desc=conv(fill(*(lambda a, b: (a, [b]))(*trait_parts(c))), True), rangeGrid=grid(c['phases'][-1]['rangeId'], c['name']) if c['phases'][-1]['rangeId'] else '', **stats(tk, plus))
    t = [x for x in talents(c) if x['name'] and x['desc'] != '-']
    w, first = summon_talent(c)
    if over.get('tdesc'): w = {}  # a version with its own text brings all of it
    elif 'tdesc' in over: over.pop('tdesc')
    o.update(w)
    if w and first > int(reqE or 0): o['tname'] += f' (Elite {first})'
    if not o['icon']: warn(f"no icon for summon {c['name']}")
    k = summon_skills(tk)
    if k: o['skills'] = k
    o.update(over); return o
def summons(k):
    c = C[k]; out = []
    for tk in c.get('displayTokenDict') or {}:
        if tk not in C: warn(f'summon {tk} is not in the game data'); continue
        req = [elite(a['unlockCond']) for a in c['skills'] if a.get('overrideTokenKey') == tk] + [elite(x['unlockCondition']) for t in c['talents'] or [] for x in t['candidates'] or [] if x.get('tokenKey') == tk]
        o = summon(tk, min(req) if req else ''); out.append(o)
        # a summon that only one of the operator's skills brings is shown with that skill
        sk = [a for a in c['skills'] or [] if a['skillId']]; at = [i + 1 for i, a in enumerate(sk) if a.get('overrideTokenKey') == tk]
        if not at or len(at) == len(sk) or any(x.get('tokenKey') == tk for t in c['talents'] or [] for x in t['candidates'] or []): continue
        if k == 'char_391_rosmon': warn(f"{o['name']} is left untied on purpose; ask me to check its Summon button in my game")
        elif len(at) == 1: o['skill'] = str(at[0]); warn(f"{o['name']} is shown only with skill {at[0]}; ask me to check it in my game")
        else: warn(f"{o['name']} comes with skills {at}, but only one can be set; tell me")
    return out
def find(name):
    if name in C: return name
    m = [k for k, v in C.items() if k.startswith('char_') and v['name'].lower() == name.lower() and not v.get('isNotObtainable')]
    if len(m) != 1: sys.exit(f'{name}: found {m or "nothing"}. Use the exact English name or the char_ id. Close: ' + ', '.join(sorted({v["name"] for k, v in C.items() if k.startswith("char_") and name.lower() in v["name"].lower()})))
    return m[0]
def artists(k, two):
    """illustrators: artist1 (Elite 0 art), artist2 (Elite 2 art)"""
    who = lambda q: '、'.join(((SKIN.get(q) or {}).get('displaySkin') or {}).get('drawerList') or [])
    o = {'artist1': who(k + '#1')}
    if two: o['artist2'] = who(k + '#2')
    if who(k + '#1+'): o['artist3'] = who(k + '#1+')  # a separate Elite 1 art, as Amiya has
    for a, v in o.items():
        if not v: warn(f'no illustrator in the game data for {k} ({a})')
    return {a: v for a, v in o.items() if v}
def operator(name, layout=None, pictures=True):
    k = find(name); c = C[k]; raw, tb = trait_parts(c); ph = c['phases']; f = (c.get('favorKeyFrames') or [{'data': {}}])[-1]['data']
    o = dict(id=1798700000000 + int(k.split('_')[1]), name=c['name'], rarity=str(c['rarity'])[-1], cls=CLS[c['profession']], sub=U['subProfDict'][c['subProfessionId']]['subProfessionName'], range='',
             attack='Melee' if c['position'] == 'MELEE' else 'Ranged', tags=', '.join(c['tagList'] or []), art1='', art2='', art3='', icon='')
    for n in '12'[:2 if len(ph) > 2 else 1]:
        a = art_file(f'{k}_{n}'); spot = (layout or {}).get(f'illust_{k}_{n}')
        if a: o['art' + n] = 'data:image/png;base64,' + base64.b64encode(a).decode()
        if a and spot: o['pos' + n] = place(a, spot['pos'], spot['size'])
        elif a: warn(f"no position for illust_{k}_{n}: look it up in {LAYOUT} and pass it with --layout")
    camp = c.get('teamId') or c.get('groupId') or c.get('nationId')
    o.update(portrait1=portrait(k, 1), portrait=portrait(k, 2) if len(ph) > 2 else '', icon=pic(f'charavatars/{k}.png'), icon2=pic(f'charavatars/elite/{k}_2.png') if len(ph) > 2 else '',
             clsIcon='', subIcon=pic(f"ui/subprofessionicon/sub_{c['subProfessionId']}_icon.png"),
             faction=pic(f'camplogo/logo_{camp}.png') if camp else '', defMod=-1, trait=conv(fill(raw, [tb]), False), **stats(k))
    if camp in TEAM and camp != 'none': o['facName'] = TEAM[camp]['powerName']  # also for operators with a title
    o.update(artists(k, len(ph) > 2))
    r = [p['rangeId'] for p in ph]; last = None
    for i, x in enumerate(r): o['rangeGrid' + ('' if not i else str(i))] = grid(x, c['name']) if x and x != last else ''; last = x
    for n, a in (('trust_hp', 'maxHp'), ('trust_atk', 'atk'), ('trust_def', 'def')):
        if f.get(a): o[n] = f'{f[a]:g}'
    for i, p in enumerate(c['potentialRanks'] or []): o[f'pot{i + 2}'] = p['description']
    o.update(skills=skills(c), talents=talents(c), modules=modules(k), base=bases(k), summons=summons(k), skins=[])
    o['summons'] += summon_versions(k, o['summons'])
    used = {v.get('tswap') for t in o['talents'] for v in [t] + t.get('alts', [])}
    for m in o['modules']:  # the wiki ignores a module bonus written exactly like the talent's, so write it as 8#1>9
        for s in ('tswap2', 'tswap3'):
            if m.get(s) in used: m[s] = re.sub(r'(^|, )([\d.]+)>', r'\1\2#1>', m[s])
    check(k, o); return o

# ---------- self-check: read the entry back the way the wiki does and compare with the game ----------
def plain(s):
    while True:
        n = re.sub(r'\[\[((?:(?!\[\[|\]\]|::).)*)::(?:(?!\[\[|\]\]).)*\]\]', r'\1', s, flags=re.S)
        if n == s: break
        s = n
    return squash(re.sub(r'\{\w+:|[{}]', '', s))
def wiki_pot(s, sw, tags=True):
    m = dict(re.fullmatch(r'\s*(.+?)>(.+?)\s*', x).groups() for x in sw.split(',') if '>' in x); seen = {}
    def f(x):
        v = x[1]; seen[v] = seen.get(v, 0) + 1; return m.get(f'{v}#{seen[v]}', m.get(v, v))
    return NUM.sub(f, s)
def check(k, o):
    c = C[k]; bad = 0; n = 0
    def eq(w, a, b):
        nonlocal bad, n; n += 1
        if re.sub(r'\s+', '', a) != re.sub(r'\s+', '', b): bad += 1; warn(f'CHECK FAILED {w}\n    wiki: {squash(a)[:300]}\n    game: {squash(b)[:300]}')
    todo = [(a['skillId'], s) for a, s in zip([a for a in c['skills'] or [] if a['skillId']], o['skills'])]
    todo += [(s['sid'], s) for x in o['summons'] for s in x.get('skills', [])]
    for q, s in todo:
        for i, l in enumerate(S[q]['levels']):
            bb = {**board(l['blackboard'])}; bb.setdefault('duration', l['duration'])
            one = re.sub(r'\{(\w+):([^{}]*\|[^{}]*)\}', lambda m: m[2].split('|')[i], s['desc'])
            one = re.sub(r'(?<![\w.])\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?){2,9}', lambda m: m[0].split('/')[min(i, m[0].count('/'))] if one[:m.start()].count('{') > one[:m.start()].count('}') else m[0], one)
            if 'ranks' in s: one = s['ranks']['t'][i]
            eq(f"{s['name']} rank {i + 1}", plain(one), plain(conv(fill(l['description'] or '', [bb]), False)))
    for t, s in zip([t for t in c['talents'] or [] if any(x['description'] and not x.get('isHideTalent') for x in t['candidates'] or [])], o['talents']):
        vs = [s] + [{**s, **{a: b for a, b in v.items() if b != ''}} for v in s.get('alts', [])]
        for x in t['candidates']:
            if not x['description'] or x.get('isHideTalent'): continue
            p = x['requiredPotentialRank'] + 1; e = elite(x['unlockCondition']) or '0'
            z = [v for v in vs if (v['reqE'] or '0') == e and int(v.get('reqP') or 1) <= p and (v.get('reqL') or '1') == str(x['unlockCondition']['level'])]
            if not z: continue
            v = max(z, key=lambda v: int(v.get('reqP') or 1)); d = v['desc']
            if v['tpot'] and p >= int(v['tpot']): d = wiki_pot(d, v['tswap'])
            eq(f"{s['name']} E{e} potential {p}: name", v.get('rename') or s['name'], x['name'])
            eq(f"{s['name']} E{e} potential {p}", plain(d), plain(conv(x['description'] if v.get('reqP') else strip_bonus(x['description']), True)))
    for x in o['summons']:  # each summon's talent at every promotion and potential
        for tk in c.get('displayTokenDict') or {}:
            if x.get('mod') or tk not in C or C[tk]['name'] != x['name'] or 'tdesc' not in x or len(seen_talents(C[tk])) > 1 or any(y.startswith('tfull') for y in x): continue
            named = [[z for z in t['candidates'] or [] if z['name'] == x['tname'].split(' (Elite')[0] and z['description'] not in (None, '', '-')] for t in C[tk]['talents'] or []]
            for z in next((t for t in named if t), []):
                e = int(elite(z['unlockCondition']) or 0); k2 = next((m for m in ('2', '1') if int(m) <= e and x.get('tdesc' + m)), ''); d = x['tdesc' + k2]
                if z['requiredPotentialRank'] + 1 >= int(x.get('tpot') or 9):
                    for y in (x.get('tswap' + k2) or x.get('tswap') or '').split(', '):
                        if re.match(r'[\d.]+%? [A-Za-z]', y): d = d.replace(*y.split('>'), 1)
                    d = wiki_pot(d, ', '.join(y for y in (x.get('tswap' + k2) or x.get('tswap') or '').split(', ') if not re.match(r'[\d.]+%? [A-Za-z]', y)))
                eq(f"{x['name']} E{e} potential {z['requiredPotentialRank'] + 1}", plain(d), plain(conv(strip_bonus(z['description']), True)))
    print(f"{o['name']}: {n - bad} of {n} text checks match the game")

def chibi(o, folder='chibi'):
    """chibi/<number>.js: the operator's normal chibi and the one of every outfit, loaded by the outfit page"""
    n = o['id'] - 1798700000000; k = next((k for k in C if k.startswith(f'char_{n:03d}_')), None); looks = {}
    uri = lambda m, b: f'data:{m};base64,' + base64.b64encode(b).decode(); pack = lambda b: uri('application/gzip', gzip.compress(b, 9, mtime=0))
    todo = [('base', k)] + [(v['displaySkin']['skinName'], v['avatarId']) for q, v in SKIN.items() if v['charId'] == k and '@' in q and v['displaySkin'].get('skinName')]
    for name, a in todo:
        d = a.replace('char_', '', 1).lower(); got = None
        for stem in ('build_' + a, 'build_' + a.lower(), a):  # a few models are named in small letters or without build_
            try: got = {e: fetch(f'{CHIBI}{quote(d)}/{quote(stem)}.{e}') for e in ('skel', 'atlas', 'png')}; break
            except Exception: pass
        if not got: warn(f"{o['name']}: no chibi files for {'the normal look' if name == 'base' else name}"); continue
        im = io.BytesIO(); Image.open(io.BytesIO(got['png'])).convert('RGBA').save(im, 'WEBP', quality=88, method=5, exact=True, alpha_quality=100)
        looks[name.strip().lower().replace('\u2018', "'").replace('\u2019', "'")] = dict(skel=pack(got['skel']), atlas=pack(got['atlas']), tex=uri('image/webp', im.getvalue()))
    if 'base' not in looks: return None  # the wiki needs the normal one
    os.makedirs(folder, exist_ok=True); p = os.path.join(folder, f'{n}.js')
    open(p, 'w', encoding='utf-8').write(f'akChibi({n},' + json.dumps(looks, separators=(',', ':'), ensure_ascii=False) + ');')
    print('saved', p, f'{os.path.getsize(p) / 1e6:.1f} MB,', len(looks), 'chibis:', ', '.join(looks)); return p
def chibi_zip(ops, path='chibi.zip'):
    """packs the chibi files of these operators, inside their chibi folder"""
    made = [p for p in (chibi(o) for o in ops) if p]
    if not made: return
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in made: z.write(p, 'chibi/' + os.path.basename(p))
    print('saved', path, 'with', ', '.join('chibi/' + os.path.basename(p) for p in made))
def already(keys):
    """operators that are in my public wiki already, with their outfits"""
    try: have = {o['id']: o for o in json.loads(fetch(WIKI))['ops']}
    except Exception: warn('my public wiki could not be checked; ask me whether I already have these operators'); return []
    out = []
    for k in keys:
        o = have.get(1798700000000 + int(k.split('_')[1])) or next((x for x in have.values() if x['name'].lower() == C[k]['name'].lower()), None)
        if o: out.append(o['name'] + (' with outfits: ' + ', '.join(s.get('name', '') for s in o['skins']) if o.get('skins') else ''))
    return out
# ---------- skins ----------
LOGO = 'https://raw.githubusercontent.com/ArknightsAssets/ArknightsAssets2/cn/assets/dyn/ui/skin/'
def skin_list(k):
    """released skins of an operator, oldest first"""
    return sorted((v for q, v in SKIN.items() if v['charId'] == k and '@' in q and v['displaySkin'].get('skinName') and v.get('tmplId') in (None, '', k)), key=lambda v: v['displaySkin'].get('getTime') or 0)
def logos(d):
    """the series logo and the banner for the small card, as the game has them: [logo, banner], or nothing"""
    base = d['skinGroupName'].split('/')[0]; near = sorted({v['displaySkin']['skinGroupId'] for v in SKIN.values() if (v['displaySkin'].get('skinGroupName') or '').split('/')[0] == base and '@' in v['skinId']} - {d['skinGroupId']})
    out = []
    for end in ('', '_deco'):
        got = ''
        for i in [d['skinGroupId']] + near[:4]:
            for n in dict.fromkeys((i, i.lower())):
                try: im = Image.open(io.BytesIO(fetch(LOGO + quote(n + end) + '.png'))).convert('RGBA')
                except Exception: continue
                b = io.BytesIO(); im.crop(im.getbbox()).save(b, 'WEBP', quality=90, method=6); got = 'data:image/webp;base64,' + base64.b64encode(b.getvalue()).decode(); break
            if got: break
        out.append(got)
    return out if any(out) else None
def skin(v, layout, known=()):
    """one skin for the wiki; known = the series whose logos the wiki already has"""
    d = v['displaySkin']; f = v['avatarId']; name = d['skinName'].strip(); a = art_file(f); spot = (layout or {}).get(v['illustId']); text = lambda x: MARKUP.sub('', re.sub(r'</?color[^<>]*>', '', d.get(x) or '')).replace('\\n', '\n').strip()
    if not a or not spot: return None
    icon = pic(f'charavatars/skins/{f}.png', False) or pic(f'charavatars/skins/{f.lower()}.png', False); tall = pic(f'charportraits/skins/{f}.png', False) or pic(f'charportraits/skins/{f.lower()}.png', False)
    if not icon: warn(f'{name}: no head icon in the game files')
    if not tall: warn(f'{name}: no library portrait in the game files, so the wiki shows the head icon there')
    s = dict(name=name, art='data:image/png;base64,' + base64.b64encode(a).decode(), pos=place(a, spot['pos'], spot['size']), icon=icon, portrait=tall, artist='、'.join(d.get('drawerList') or []), brand=BRAND.get(d['skinGroupId'], ''),
             series=d.get('skinGroupName') or '', desc=text('dialog'), quote=text('description'), obtain=d.get('obtainApproach') or '')
    c = (d.get('colorList') or [])[:5]
    if len(c) == 5 and all(c): s['colors'] = c
    if s['series'] and s['series'].lower() not in known and s['series'].split('/')[0].lower() not in known:
        g = logos(d)
        if g: s['logos'] = g
    for a, n in (('artist', 'illustrator'), ('series', 'series'), ('desc', 'description')):
        if not s[a]: warn(f'{name}: no {n} in the game data')
    if v.get('spIllustId'): warn(f'{name}: this skin has a second art with a switch button in the game; only the first one is added')
    return s

def load_layout(path):
    """PRTS list: {"illust_char_250_phatom_1": {"pos": [x, y], "size": [w, h]}, ...}"""
    if path: return json.load(open(path))
    try: return json.loads(fetch(LAYOUT))
    except Exception: return None
def save(ops, path, text_only=False):
    for o in ops:
        for x in o['summons']:
            for y in x.get('skills', []): y.pop('sid', None)
    if text_only:
        for o in ops:
            for k in ('art1', 'art2', 'portrait1', 'portrait', 'icon', 'icon2', 'clsIcon', 'subIcon', 'faction'): o[k] = ''
            for k in ('skills', 'modules', 'base', 'summons'):
                for x in o[k]:
                    x['icon'] = ''
                    for y in x.get('skills', []): y['icon'] = ''
    d = {'updatedAt': 1798786800000, **({'textOnly': True} if text_only else {}), 'ops': ops}
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print('saved', path, f'{os.path.getsize(path) / 1e6:.1f} MB')
def report():
    print('\nLOOK AT THESE:' if WARN else '\nNo warnings.'); [print(' -', w) for w in WARN]
if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('names', nargs='+'); a.add_argument('--layout'); a.add_argument('--text-only', action='store_true'); a.add_argument('--replace', action='store_true'); a.add_argument('--out')
    a = a.parse_args(); got = already([find(n) for n in a.names])
    if got and not a.replace: sys.exit('STOP, ask me first. Already in my wiki: ' + '; '.join(got) + '. Run again with --replace only if I say yes.')
    lay = load_layout(a.layout); ops = [operator(n, lay) for n in a.names]
    save(ops, a.out or 'arknights-wiki-data_' + '-and-'.join(re.sub(r'\W+', '-', o['name']).strip('-') for o in ops) + '.json', a.text_only)
    if not a.text_only: chibi_zip(ops)
    report()
