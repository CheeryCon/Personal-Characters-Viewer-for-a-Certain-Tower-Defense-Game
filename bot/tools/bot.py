#!/usr/bin/env python3
"""The wiki's bot. GitHub runs it (see .github/workflows/add-operators.yml).
It adds operators to bot/ops.json with their pictures, chibis and, if asked, their skins and animations (Live2D).
  NAMES="Phantom, Yu" SKINS=Yes LIVE="Make it for me to check" python3 bot/tools/bot.py"""
import base64, difflib, glob, hashlib, io, json, os, re, shutil, sys, time, traceback
ROOT = os.path.abspath(os.environ.get('SITE') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
SEND = os.path.abspath(os.environ.get('SEND') or os.path.join(ROOT, '..', 'download')); WORK = os.path.abspath(os.environ.get('WORK') or os.path.join(ROOT, '..', 'bot-work'))
os.environ.setdefault('AK_CACHE', os.path.join(WORK, 'cache')); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SITE_LIMIT = 950e6  # GitHub Pages allows a site of 1 GB
FIRST = 1798700000000
OK, NO = '✅', '❌'

class Refused(Exception): pass
class Nothing(Exception): pass
p = lambda *a: os.path.join(ROOT, *a)
def read(path, other):
    try: return json.load(open(path, encoding='utf-8'))
    except FileNotFoundError: return other
def write(path, text):
    """written in full or not at all"""
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path + '.new', 'w', encoding='utf-8').write(text); os.replace(path + '.new', path)
def site_size(): return sum(os.path.getsize(os.path.join(d, f)) for d, s, fs in os.walk(ROOT) if '.git' not in d.split(os.sep) for f in fs)

def own():
    """the operators of the wiki itself, from the newest text file it published"""
    best = {'updatedAt': -1, 'ops': []}
    for f in glob.glob(p('pics', 'text*.json')) + glob.glob(p('part *', 'pics', 'text*.json')):
        try: d = json.load(open(f, encoding='utf-8'))
        except Exception: continue
        if d.get('updatedAt', 0) > best['updatedAt']: best = d
    if not best['ops']: raise Refused("the wiki's own list of operators (pics/text.json) could not be read, so the bot can't tell what you already have")
    return best['ops']
low = lambda o: str(o.get('name') or '').strip().lower()

# ---------- what stops an operator, and what is only worth a look ----------
LOOK = [r'is shown only with skill', r'is left untied on purpose', r'has no text in the game files, so it is left out', r'is not in the game data$', r'the wiki only shows its attack interval',
        r'the module makes the attack range bigger, and the script added it', r'this text is about range, but not a range that is always bigger', r': no chibi files for (?!the normal look)',
        r': no (head icon|library portrait|illustrator|series|description) in the game', r': this skin has a second art with a switch button']
def sort_warnings(g):
    """anything the bot doesn't know stops the operator"""
    look, stop = [], []
    for w in g.WARN: (look if any(re.search(x, w) for x in LOOK) else stop).append(re.sub(r'; (ask me to check|tell me).*$', '', w))
    return look, stop

# ---------- pictures ----------
def pictures(o, num, out, place='pics'):
    """pictures inside the entry -> files in bot/<place>/<number>, and their addresses in the entry"""
    from PIL import Image
    big = {o.get(k) for k in ('art1', 'art2', 'art3', 'art')}; made = {}
    def one(v):
        if v in made: return made[v]
        raw = base64.b64decode(v.split(',', 1)[1]); im = Image.open(io.BytesIO(raw)); im = im.convert('RGBA') if im.mode not in ('RGB', 'RGBA') else im
        b = io.BytesIO(); im.save(b, 'WEBP', quality=92, method=6); b = b.getvalue(); ext = 'webp'
        if len(b) > len(raw) and v not in big and v.startswith('data:image/png'): b, ext = raw, 'png'
        name = f'{hashlib.sha256(b).hexdigest()[:16]}.{ext}'; os.makedirs(f'{out}/{num}', exist_ok=True); open(f'{out}/{num}/{name}', 'wb').write(b)
        made[v] = f'bot/{place}/{num}/{name}'; return made[v]
    walk = lambda v: one(v) if isinstance(v, str) and v.startswith('data:image/') else [walk(x) for x in v] if isinstance(v, list) else {k: x if k == 'logos' else walk(x) for k, x in v.items()} if isinstance(v, dict) else v
    return walk(o)

def positions(g):
    """where the game puts each art. PRTS first, then the copy the bot kept (or that you uploaded)"""
    keep = p('bot', 'layout.json')
    for wait in (0, 5, 20):
        time.sleep(wait)
        try:
            d = json.loads(g.fetch(g.LAYOUT))
            if len(d) > 300 and all(isinstance(v, dict) and 'pos' in v and 'size' in v for v in list(d.values())[:50]):
                d = {k: {'pos': v['pos'], 'size': v['size']} for k, v in sorted(d.items()) if isinstance(v, dict) and 'pos' in v and 'size' in v}
                text = json.dumps(d, separators=(',', ':'))
                if not os.path.exists(keep) or open(keep, encoding='utf-8').read() != text: write(keep, text)
                return d, ''
        except Exception as e: why = f'{type(e).__name__}: {e}'
    return read(keep, {}), f'PRTS, the site with the art positions, did not answer ({why[:120]}).'

# ---------- one operator ----------
def suggest(g, name):
    names = {v['name'] for k, v in g.C.items() if k.startswith('char_') and not v.get('isNotObtainable') and v['profession'] not in ('TOKEN', 'TRAP')}; by = {n.lower(): n for n in names}
    near = [by[x] for x in difflib.get_close_matches(name.lower(), by, 4, .6)] + sorted(n for n in names if name.lower() in n.lower())[:4]
    return ', '.join(dict.fromkeys(near))
def find(g, name):
    plain = lambda s: re.sub(r'[\s\u2010-\u2015\u2212-]+', ' ', re.sub(r'[‘’`]', "'", s)).strip().lower()  # a dash, a space and a long dash count as the same
    hit = [k for k, v in g.C.items() if k.startswith('char_') and plain(v['name']) == plain(name) and not v.get('isNotObtainable')]
    if name in g.C and name.startswith('char_'): hit = [name]
    if len(hit) == 1: return hit[0]
    near = suggest(g, name); raise Refused('this name is not in the English game data.' + (f' Did you mean: {near}?' if near else ' New operators appear there after they reach the English server.'))

def add(g, k, layout, no_prts):
    """makes the entry and its files in the work folder; they are only moved to the site when everything is right"""
    g.WARN.clear(); c = g.C[k]; num = int(k.split('_')[1]); tmp = f'{WORK}/new/{num}'; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    want = [f'illust_{k}_{n}' for n in '12'[:2 if len(c['phases']) > 2 else 1]]; lost = [x for x in want if x not in layout]
    if lost: raise Refused((no_prts + ' ' if no_prts else '') + f"there is no art position for {', '.join(lost)}." + (' Open https://torappu.prts.wiki/assets/char_illust_layout/layout.json in your browser, save it as `layout.json`, upload it to the `bot` folder and run the bot again.' if no_prts else ''))
    o = g.operator(k, layout)
    for x in o['summons']:
        for y in x.get('skills', []): y.pop('sid', None)
    file = g.chibi(o, f'{tmp}/chibi') if not os.path.exists(p('chibi', f'{num}.js')) else 'kept'
    if not file: g.warn('no chibi was found for the normal look')
    look, stop = sort_warnings(g)
    if stop: raise Refused('the bot is not sure about this operator, so nothing was added. Ask Claude about: ' + ' · '.join(stop))
    o = pictures(o, num, f'{tmp}/pics'); o['bot'] = hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()[:10]
    empty = [n for n, x in (('art', o['art1']), ('head icon', o['icon']), ('library portrait', o['portrait1']), ('faction name', o.get('facName')), ('skills', o['skills'] or c['rarity'] in ('TIER_1', 'TIER_2', 1, 2))) if not x]
    if empty: raise Refused('missing: ' + ', '.join(empty))
    # everything is there: move it to the site
    shutil.rmtree(p('bot', 'pics', str(num)), ignore_errors=True); os.makedirs(p('bot', 'pics'), exist_ok=True); shutil.move(f'{tmp}/pics/{num}', p('bot', 'pics', str(num)))
    if file != 'kept': os.makedirs(p('chibi'), exist_ok=True); shutil.move(file, p('chibi', f'{num}.js'))
    return o, look + [f"check the labels in your game: redeploy {o['redeploy']} ({o['redeploy_val']}s), attack speed {o['aspd']} ({o['aspd_val']}s)"]

def moving(g, key, art, d):
    """lines an animation up with its still art: the wiki's animation fields, and what to look at. Leaves live-preview.jpg in d"""
    import ak_live
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); g.WARN.clear(); was = os.getcwd(); os.chdir(d)
    try: live = ak_live.live(key, 'data:image/png;base64,' + base64.b64encode(art).decode())
    except SystemExit as e:
        if 'have no animated' in str(e): raise Refused('not in the collection the bot uses yet')
        raise Refused(re.sub(r'\.? *(Tell me|Do not guess|Use the normal prompt)[^.]*(\.|$)|^STOP: ', '', str(e)).strip().rstrip('.;'))
    finally: os.chdir(was)
    return live, [re.sub(r' ?in live-preview\.jpg|; look at live-preview\.jpg carefully and tell me what is different', '', w) for w in g.WARN]
def live_files(live, folder, where):
    """the animation as files, and the fields with their addresses"""
    os.makedirs(folder, exist_ok=True); out = {}
    for f, v in live.items():
        if not isinstance(v, str): out[f] = v; continue
        b = base64.b64decode(v.split(',', 1)[1]); n = hashlib.sha256(b).hexdigest()[:16] + ('.webp' if f in ('tex', 'bg') else '.bin'); open(f'{folder}/{n}', 'wb').write(b); out[f] = f'{where}/{n}'
    return out
weight = lambda live: sum(len(v) for v in live.values() if isinstance(v, str)) * .75
slug = lambda *a: '-'.join(re.sub(r'\W+', '-', x).strip('-') for x in a)
short = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:10]
def room(n):
    if site_size() + n > SITE_LIMIT: raise Refused('the site is almost at the 1 GB GitHub allows, so this was not added')
def give(name, text):
    os.makedirs(SEND, exist_ok=True); open(f'{SEND}/{name}', 'w', encoding='utf-8').write(text)

def animate(g, k, data, publish):
    """the animated Elite 2 art: a preview and a file to try in the private wiki, or straight onto the page"""
    name = g.C[k]['name']; num = int(k.split('_')[1]); d = f'{WORK}/live/{num}'; skin = next((v for q, v in g.SKIN.items() if v['charId'] == k and q.endswith('#2') and '@' not in q), None) or {}
    if not skin.get('dynIllustId'): raise Nothing('Elite 2: no animation in the game')
    art = g.art_file(k + '_2')
    if not art: raise Refused('the Elite 2 art was not found')
    live, look = moving(g, k + '#2', art, d); os.makedirs(SEND, exist_ok=True); shutil.copy(f'{d}/live-preview.jpg', f"{SEND}/{slug(name, 'Elite-2')}-preview.jpg"); size = weight(live)
    if not publish: give(f"{slug(name, 'Elite-2')}-animation.json", json.dumps({'animated': {name: live}})); return f'Elite 2 made ({size / 1e6:.1f} MB), in the download for you to check', look
    room(size); new = f'{WORK}/new-live/{num}'; shutil.rmtree(new, ignore_errors=True); out = live_files(live, new, f'bot/live/{num}')
    shutil.rmtree(p('bot', 'live', str(num)), ignore_errors=True); os.makedirs(p('bot', 'live'), exist_ok=True); shutil.move(new, p('bot', 'live', str(num)))
    data['live'][str(FIRST + num)] = {'name': name, 'v': short(out), 'live2': out}
    return f'Elite 2 on the page ({size / 1e6:.1f} MB)', look

# ---------- skins ----------
same = lambda n: re.sub(r'[‘’`]', "'", str(n or '')).strip().lower()
def known_logos():
    """the series whose logos are built into the wiki"""
    try: t = open(p('index.html'), encoding='utf-8').read(); return set(json.JSONDecoder().raw_decode(t[t.index('const LOGOS=') + 12:])[0]['map'])
    except Exception: return set()
def outfits(g, k, mine, data, layout, no_prts, live, again):
    """the skins the wiki doesn't have yet, and the animations of skins that have none"""
    name = g.C[k]['name']; num = int(k.split('_')[1]); key = str(FIRST + num); own = {same(s.get('name')): s for s in (mine or {}).get('skins') or []}; old = {same(s['name']): s for s in (data['skins'].get(key) or {}).get('skins', [])}
    publish = live.startswith('Put'); tmp = f'{WORK}/new-skins/{num}'; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(f'{tmp}/{num}'); keep, added, lively, waits, bad, look, fresh = [], [], [], [], [], [], []; known = known_logos()
    for v in g.skin_list(k):
        n = v['displaySkin']['skinName'].strip(); has, was = own.get(same(n)), old.get(same(n)); moves = bool(v.get('dynIllustId')); due = moves and live != 'No' and not (has or {}).get('live')
        if was and not again:
            keep.append(was); s = None
            if was.get('live'): due = due and not publish
        elif has: s = None
        else:
            g.WARN.clear(); s = g.skin(v, layout, known)
            if not s:
                why = 'its art was not found' if not g.art_file(v['avatarId']) else f"there is no art position for {v['illustId']}"; bad.append(f'{n}: {why}'); continue
            look += sum(sort_warnings(g), []); keep.append(s); fresh.append(s); added.append(n)
        if not due:
            if moves and not (has or was or {}).get('live'): waits.append(n)
            continue
        art = g.art_file(v['avatarId']); full = s
        try: made, seen = moving(g, v['skinId'], art, f'{WORK}/live/{num}-skin')
        except Refused as e: bad.append(f'the animation of {n}: {e}'); waits.append(n); continue
        look += [f'{n}: {x}' for x in seen]; os.makedirs(SEND, exist_ok=True); shutil.copy(f'{WORK}/live/{num}-skin/live-preview.jpg', f'{SEND}/{slug(name, n)}-preview.jpg'); lively.append(n)
        if not publish: give(f'{slug(name, n)}-skin.json', json.dumps({'outfits': {name: [{**(full or {'name': n}), 'live': made}] if full or has else [{**g.skin(v, layout, known), 'live': made}]}}, ensure_ascii=False)); continue
        at = live_files(made, f'{tmp}/{num}', f'bot/skins/{num}')
        if s is not None: s['live'] = at
        elif was and not again: keep[-1] = {**was, 'live': at}
        else: keep.append({'name': n, 'live': at})   # your own skin: only the animation is added to it
    done = []
    for s in keep:
        s = pictures({a: b for a, b in s.items() if a != 'bot'}, num, tmp, 'skins') if s in fresh else {a: b for a, b in s.items() if a != 'bot'}
        done.append({**s, 'bot': f"{next(v['skinId'] for v in g.skin_list(k) if same(v['displaySkin']['skinName']) == same(s['name']))}:{short(s)}"})
    new = [f for f in os.listdir(f'{tmp}/{num}')]
    if new: room(sum(os.path.getsize(f'{tmp}/{num}/{f}') for f in new)); os.makedirs(p('bot', 'skins', str(num)), exist_ok=True)
    for f in new: shutil.move(f'{tmp}/{num}/{f}', p('bot', 'skins', str(num), f))
    if done: data['skins'][key] = {'name': name, 'v': short(done), 'skins': done}
    # the chibi file always holds every chibi, so a newer one can safely take its place
    c = p('chibi', f'{num}.js')
    if added:
        t = open(c, encoding='utf-8').read() if os.path.exists(c) else ''
        if any(json.dumps(same(n), ensure_ascii=False) + ':' not in t for n in added):
            g.WARN.clear(); f = g.chibi({'id': FIRST + num, 'name': name}, f'{WORK}/new/{num}/chibi')
            if f: os.makedirs(p('chibi'), exist_ok=True); shutil.move(f, c)
    return added, lively, waits, bad, look
def tidy(data, mine):
    """what the wiki has itself no longer needs the bot's copy; then files nobody uses are cleared away"""
    for o in mine:
        r = data['skins'].get(str(o['id']))
        if r:
            own = {same(s.get('name')): s for s in o.get('skins') or []}; r['skins'] = [s for s in r['skins'] if same(s['name']) not in own or s.get('live') and not own[same(s['name'])].get('live')]
            if r['skins']: r['v'] = short(r['skins'])
            else: del data['skins'][str(o['id'])]
    used = set(re.findall(r'bot/(?:pics|live|skins)/[\w./]+', json.dumps(data)))
    for f in glob.glob(p('bot', '*', '*', '*')):
        q = os.path.relpath(f, ROOT).replace(os.sep, '/')
        if re.match(r'bot/(pics|live|skins)/\d+/', q) and q not in used: os.remove(f)
    for d in glob.glob(p('bot', '*', '*')):
        if re.search(r'bot[/\\](pics|live|skins)[/\\]\d+$', d) and not os.listdir(d): os.rmdir(d)

def main():
    names = [x.strip() for x in re.split(r'[,;\n]+', os.environ.get('NAMES', '')) if x.strip()]; live = os.environ.get('LIVE', 'No'); skins = os.environ.get('SKINS', 'Yes') != 'No'; act = os.environ.get('DO', 'Add'); rows, bad, notes, no_prts = [], 0, [], ''
    publish = live.startswith('Put')
    try:
        if not names: raise Refused('no name was given')
        if len(names) > 10: raise Refused('10 operators at most in one run')
        mine = own(); have = {str(o['id']) for o in mine} | {low(o) for o in mine}; data = read(p('bot', 'ops.json'), {'ops': []}); bot = data['ops']; data.setdefault('live', {}); data.setdefault('skins', {})
        before = json.dumps([bot, data['live'], data['skins']])
        drop = lambda what, id_: shutil.rmtree(p('bot', what, str(int(id_) - FIRST)), ignore_errors=True)
        # operators the wiki has taken over no longer need the bot's copy
        for o in [o for o in bot if str(o['id']) in have or low(o) in have]:
            bot.remove(o); drop('pics', o['id']); notes.append(f"{o['name']} is in your own list now, so the bot's copy was cleared away.")
        for o in mine:
            if o.get('live2') and data['live'].pop(str(o['id']), None): drop('live', o['id']); notes.append(f"The animation of {o['name']} is in your own list now, so the bot's copy was cleared away.")
        import arknights_gen as g
        layout = None; seen = set()
        for name in names:
            row = dict(name=name, text='', skins='', live='', look=[]); rows.append(row)
            try:
                k = find(g, name); row['name'] = g.C[k]['name']; id_ = FIRST + int(k.split('_')[1]); old = next((o for o in bot if o['id'] == id_), None)
                if k in seen: rows.pop(); continue
                seen.add(k)
                if act.startswith('Remove'):
                    gone = [w for w, x in (('operator', old), ('animation', data['live'].pop(str(id_), None)), ('skins', data['skins'].pop(str(id_), None))) if x]
                    if not gone: raise Refused('the bot has no copy of this operator')
                    if old: bot.remove(old); drop('pics', id_)
                    drop('live', id_); row['text'] = f"{OK} the bot's copy was removed ({' and '.join(gone)})"; continue
                owned = str(id_) in have or g.C[k]['name'].lower() in have; again = act.startswith('Make')
                more = skins or live != 'No'
                if layout is None and (skins or not owned): layout, no_prts = positions(g)
                if owned or old and not again:
                    row['text'] = f"{OK if more else NO} already in your wiki, so it was left as it is" if owned else f"{OK if more else NO} the bot added it before; choose “Make again” to replace that copy"
                    if not more: bad += 1; continue
                else:
                    o, row['look'] = add(g, k, layout, no_prts)
                    if old: bot.remove(old)
                    bot.append(o); row['text'] = f'{OK} added'
            except (Refused, SystemExit) as e: row['text'] = f'{NO} {e}'; bad += 1; continue
            except Exception as e: traceback.print_exc(); row['text'] = f'{NO} something broke ({type(e).__name__}: {str(e)[:150]}), so nothing was added'; bad += 1; continue
            yours = next((o for o in mine if o['id'] == id_ or low(o) == g.C[k]['name'].lower()), None)
            if skins:
                try:
                    a, l, w, b, look = outfits(g, k, yours, data, layout, no_prts, live, again); row['look'] += look; bad += bool(b)
                    row['skins'] = f'{OK} ' + (', '.join(a) + ' added' if a else 'none missing') + (('; Live2D ' + ('on the page' if publish else 'in the download for you to check') + ': ' + ', '.join(l)) if l else '') + (f"; still picture for now: {', '.join(w)}" if w else '') + ''.join(f'<br>{NO} {x}' for x in b)
                except Refused as e: row['skins'] = f'{NO} {e}'; bad += 1
                except Exception as e: traceback.print_exc(); row['skins'] = f'{NO} something broke ({type(e).__name__}: {str(e)[:150]})'; bad += 1
            if live == 'No': continue
            if (yours or {}).get('live2'): row['live'] = f'{OK} your own animation is there already, so it was left as it is'; continue
            try: made, look = animate(g, k, data, publish); row['live'] = f'{OK} {made}'; row['look'] += look
            except Nothing as e: row['live'] = f'– {e}'
            except Refused as e: row['live'] = f'{NO} {e}'; bad += 1
            except Exception as e: traceback.print_exc(); row['live'] = f'{NO} something broke ({type(e).__name__}: {str(e)[:150]})'; bad += 1
        tidy(data, mine); bot.sort(key=low); now = json.dumps([bot, data['live'], data['skins']])
        if now != before: write(p('bot', 'ops.json'), json.dumps({'updatedAt': int(time.time() * 1000), 'ops': bot, 'live': data['live'], 'skins': data['skins']}, ensure_ascii=False, separators=(',', ':')))
    except Refused as e: rows.append(dict(name='', text=f'{NO} {e}', skins='', live='', look=[])); bad += 1
    cell = lambda s: str(s).replace('|', '\\|').replace('\n', ' ')
    cols = [('Operator', 'name'), ('Result', 'text')] + [('Skins', 'skins')] * skins + [('Animated Elite 2 art', 'live')] * (live != 'No')
    out = ['| ' + ' | '.join(c for c, _ in cols) + ' |', '|' + '---|' * len(cols)] + ['| ' + ' | '.join(cell(r[x] or '–') for _, x in cols) + ' |' for r in rows]
    for r in rows:
        if r['look']: out += ['', f"**Look at these for {r['name']}:**", ''] + [f'- {cell(x)}' for x in r['look']]
    if notes: out += [''] + notes
    size = site_size()
    if size > .7 * SITE_LIMIT: out += ['', f'The site is {size / 1e6:.0f} MB. GitHub allows 1 GB.']
    text = '\n'.join(out) + '\n'; print(text)
    if os.environ.get('GITHUB_STEP_SUMMARY'): open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8').write(text)
    if os.environ.get('GITHUB_OUTPUT'): open(os.environ['GITHUB_OUTPUT'], 'a').write(f'failed={bad}\n')
if __name__ == '__main__': main()
