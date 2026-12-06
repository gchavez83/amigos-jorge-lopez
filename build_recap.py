"""Genera recap/data.js a partir de la exportacion de WhatsApp.

Uso:  python build_recap.py [anio]
Lee el .zip (o .txt) mas reciente de esta carpeta. Solo publica agregados
(conteos, palabras top, apodos); el chat crudo nunca sale de tu maquina.
"""
import sys, re, json, glob, os, zipfile, unicodedata, math, calendar
from collections import Counter, defaultdict
from datetime import datetime, date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else 2026

# Apodo publico de cada quien (edita a gusto). Lo que no este aqui usa el primer nombre.
NICKS = {
    'Nico Eduardo Castillo Chab': 'Nico',
    'Biol. Santiago Manzanilla': 'Santiago',
    'Gonzalo Lopez': 'Gonzalo',
    'Mario Quiroz': 'Mario',
    'Adair Quijano': 'Adair',
    'Ramón Basulto': 'Ramón',
    'Raul Rosado': 'Raúl',
    'Guillermo': 'Guillermo',
    'Jorge Fatty López': 'Jorge',
    'Luis Carlos Rodriguez': 'Luis Carlos',
    'Jose Chochi Pineda': 'José P.',
    'Vladimir Zapata': 'Vladimir',
    'Azael Kutun': 'Azael',
    'Cheyo Rivero': 'Sergio R.',
    'Manuel López Febles': 'Manuel',
    'Marcus Pena': 'Marcus',
    'Rene Herrera': 'René',
    'Abraham Escalante Tamayo': 'Abraham',
    'Hary Basulto': 'Hary',
    'Ing Alan Manzanilla': 'Alan',
    'Mauricio Morris González': 'Mauricio',
}
SKIP_AUTHORS = {'Meta AI'}

STOP = set('''
a al algo algun alguna algunas alguno algunos alla alli ahi ahora ante antes aqui asi aun aunque
bien bueno cada casi como con contra cual cuando cosa cosas creo da dan dar de deja del desde dice dicen
dijo donde dos el ella ellas ellos en entonces entre era eran eres es esa esas ese eso esos esta estaba
estaban estamos estan estar estas este esto estos estoy fue fueron fui ha habia hace hacen hacer hacia han
has hasta hay he hizo hoy iba igual la las le les lo los luego mas me mejor menos mi mia mio mis mismo
mucho muy nada ni no nos nosotros nunca o otra otras otro otros para pero poco por porque pues puede
pueden puedo que quien quienes quiere quiero se sea ser si sido siempre sin sobre solo son soy su sus
tal tambien tan tanto te tenemos tener tenia tengo ti tiene tienen tienes toda todas todo todos tu tus
un una unas uno unos usted ustedes va vamos van vas ver vez voy ya yo the and for you
les nos dije digo decir sabe saber sabes van ves vio visto vi ese pa pal pos ps xq pq porq tmb tb
anda andan ando aca hacia era fuera sera seria sean esta estas estuvo todavia tampoco ahorita dia
ese cual cuales cuanto mero mera pura puro debe deben quedo queda salio sale salen viene vienen
dio dieron den dan haber hubo haya hayan estes parece creen cree dijeron dicen puso pone ponen
veo vea ven multimedia omitido mensaje elimino eliminaste edito archivo adjunto https http www com null
'''.split())

RX = re.compile(r'^(\d\d)/(\d\d)/(\d\d),? (\d{1,2}):(\d\d)\s?([ap])\.\s?m\. - ([^:]+?): (.*)$')
RX_SYS = re.compile(r'^\d\d/\d\d/\d\d,? \d{1,2}:\d\d\s?[ap]\.\s?m\. - ')
RX_MENTION = re.compile(r'@⁨[^⁩]*⁩')
RX_URL = re.compile(r'https?://\S+')
RX_WORD = re.compile(r'[a-záéíóúüñ]+')
RX_LAUGH = re.compile(r'\b(?:j+[aeiou]+){2,}j*\b|\b(?:ha){2,}h?\b|\bjaj\w*|\bjsj\w*|\bkaka\w*', re.I)
RX_EMOJI = re.compile('[\U0001F300-\U0001F3FA\U0001F400-\U0001FAFF☀-➿\U0001F1E6-\U0001F1FF]')
MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto',
         'septiembre', 'octubre', 'noviembre', 'diciembre']
MES3 = [m[:3] for m in MESES]
DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']


def strip_acc(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn' or c == '̃')


def load_lines():
    zips = sorted(glob.glob(os.path.join(HERE, '*.zip')), key=os.path.getmtime, reverse=True)
    txts = sorted(glob.glob(os.path.join(HERE, '*.txt')), key=os.path.getmtime, reverse=True)
    if zips and (not txts or os.path.getmtime(zips[0]) >= os.path.getmtime(txts[0])):
        z = zipfile.ZipFile(zips[0])
        name = max((i for i in z.infolist() if i.filename.lower().endswith('.txt')), key=lambda i: i.file_size)
        print('Fuente:', os.path.basename(zips[0]))
        return z.read(name).decode('utf-8', 'replace').splitlines()
    print('Fuente:', os.path.basename(txts[0]))
    return open(txts[0], encoding='utf-8', errors='replace').read().splitlines()


def parse():
    msgs = []
    for raw in load_lines():
        l = raw.replace(' ', ' ').replace('\xa0', ' ').replace('‎', '')
        m = RX.match(l)
        if m:
            d, mo, y, h, mi, ap, who, txt = m.groups()
            h = int(h) % 12 + (12 if ap == 'p' else 0)
            try:
                ts = datetime(2000 + int(y), int(mo), int(d), h, int(mi))
            except ValueError:
                continue
            msgs.append([ts, who.strip(), txt])
        elif RX_SYS.match(l):
            continue
        elif msgs:
            msgs[-1][2] += '\n' + l
    return [m for m in msgs if m[1] not in SKIP_AUTHORS]


def nick_of(a):
    if a in NICKS:
        return NICKS[a]
    if a.startswith('+'):
        return None
    parts = [p for p in a.split() if not p.endswith('.') and p.lower() not in ('ing', 'dr', 'lic')]
    return parts[0] if parts else a


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', strip_acc(s.lower()).replace('ñ', 'n')).strip('-')


def fmt_day(d):
    return f'{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}'


def fmt_week(start):
    end = start + timedelta(days=6)
    if start.month == end.month:
        return f'{start.day} al {end.day} de {MESES[end.month - 1]}'
    return f'{start.day} de {MES3[start.month - 1]} al {end.day} de {MES3[end.month - 1]}'


class Stats:
    def __init__(self):
        self.n = 0
        self.months = [0] * 12
        self.hours = [0] * 24
        self.wd = [0] * 7
        self.days = Counter()
        self.weeks = Counter()
        self.words = Counter()
        self.emojis = Counter()
        self.day_words = defaultdict(Counter)
        self.laughs = self.media = self.links = self.deleted = self.questions = self.caps = 0
        self.chars = self.textn = self.longest = self.starters = self.night = 0

    def add(self, ts, txt, starter):
        self.n += 1
        d = ts.date()
        self.months[ts.month - 1] += 1
        self.hours[ts.hour] += 1
        self.wd[ts.weekday()] += 1
        self.days[d] += 1
        self.weeks[d - timedelta(days=d.weekday())] += 1
        if starter:
            self.starters += 1
        if ts.hour < 5 or ts.hour >= 23:
            self.night += 1
        if '<Multimedia omitido>' in txt:
            self.media += 1
            return
        if 'Se eliminó este mensaje' in txt or 'Eliminaste este mensaje' in txt:
            self.deleted += 1
            return
        if '(archivo adjunto)' in txt:
            return
        txt = txt.replace('<Se editó este mensaje.>', '')
        if RX_URL.search(txt):
            self.links += 1
            txt = RX_URL.sub(' ', txt)
        txt = RX_MENTION.sub(' ', txt)
        self.textn += 1
        self.chars += len(txt)
        self.longest = max(self.longest, len(txt))
        if '?' in txt:
            self.questions += 1
        letters = [c for c in txt if c.isalpha()]
        if len(letters) >= 8 and sum(c.isupper() for c in letters) / len(letters) > .8:
            self.caps += 1
        if RX_LAUGH.search(txt):
            self.laughs += 1
        for e in RX_EMOJI.findall(txt):
            self.emojis[e] += 1
        for w in RX_WORD.findall(RX_LAUGH.sub(' ', txt.lower())):
            k = strip_acc(w)
            if len(k) < 3 or k in STOP:
                continue
            self.words[w] += 1
            self.day_words[d][w] += 1

    def streak(self):
        best = cur = 0
        prev = None
        for d in sorted(self.days):
            cur = cur + 1 if prev and (d - prev).days == 1 else 1
            best = max(best, cur)
            prev = d
        return best

    def cal(self):
        """Por mes, un digito por dia: 0 nada, 1 poco, 2 normal, 3 dia fuerte."""
        vals = sorted(self.days.values())
        p50, p90 = vals[len(vals) // 2], vals[int(len(vals) * .9)]
        lvl = lambda c: 0 if not c else 3 if c >= p90 and c > 1 else 2 if c >= p50 and c > 1 else 1
        return [''.join(str(lvl(self.days.get(date(YEAR, m, d), 0)))
                        for d in range(1, calendar.monthrange(YEAR, m)[1] + 1)) for m in range(1, 13)]

    def base(self):
        bm = max(range(12), key=lambda i: self.months[i])
        bw, bwn = self.weeks.most_common(1)[0]
        bd, bdn = self.days.most_common(1)[0]
        return {
            'n': self.n, 'months': self.months, 'hours': self.hours, 'wd': self.wd,
            'bestMonth': {'m': bm, 'name': MESES[bm], 'n': self.months[bm]},
            'bestWeek': {'label': fmt_week(bw), 'n': bwn},
            'bestDay': {'label': fmt_day(bd), 'n': bdn,
                        'words': [w for w, c in self.day_words[bd].most_common(5) if c > 1]},
            'topWd': DIAS[max(range(7), key=lambda i: self.wd[i])],
            'peakHour': max(range(24), key=lambda i: self.hours[i]),
            'words': self.words.most_common(12),
            'emojis': self.emojis.most_common(6),
            'laughs': self.laughs, 'media': self.media, 'links': self.links, 'deleted': self.deleted,
            'questions': self.questions, 'longest': self.longest,
            'avgLen': round(self.chars / self.textn) if self.textn else 0,
            'streak': self.streak(), 'activeDays': len(self.days), 'starters': self.starters,
            'night': self.night, 'cal': self.cal(),
        }


ARCHES = {
    'motor': ('El Motor del Chat', '🚂', 'Sin ti esto sería un grupo de avisos. Nadie escribió más que tú.'),
    'buho': ('El Búho', '🦉', 'Mientras todos duermen, tú sigues mandando mensajes de madrugada.'),
    'gallo': ('El Gallo', '🐓', 'Primero en dar los buenos días. El chat amanece contigo.'),
    'meme': ('El Meme Lord', '🖼️', 'Lo tuyo no son las palabras: stickers, fotos y memes a discreción.'),
    'risas': ('El Risas', '😂', 'Nadie se ríe tanto como tú. Tu "jajaja" es patrimonio del grupo.'),
    'novelista': ('El Novelista', '📜', 'Tú no mandas mensajes, mandas párrafos. Con introducción y desenlace.'),
    'chispa': ('La Chispa', '🔥', 'Cuando el chat está muerto, eres tú quien lo revive.'),
    'noticiero': ('El Noticiero', '📰', 'Link que existe, link que compartes. La fuente oficial del grupo.'),
    'pregunton': ('El Preguntón', '❓', '¿Quién? ¿Cuándo? ¿Dónde? Nadie pregunta tanto como tú.'),
    'griton': ('EL GRITÓN', '📢', 'EL BLOQ MAYÚS ES TU MEJOR AMIGO. SE TE ESCUCHA DESDE LEJOS.'),
    'arrepentido': ('El Arrepentido', '🫣', 'Escribes, lo piensas… y lo borras. Nadie eliminó tantos mensajes.'),
    'fantasma': ('El Fantasma', '👻', 'Lees todo, opinas poco. Pero cuando apareces, se nota.'),
    'constante': ('El Constante', '📆', 'Llueva, truene o relampaguee: tú siempre pasas lista.'),
}


def main():
    msgs = parse()
    print('Mensajes totales:', len(msgs), '| desde', msgs[0][0].date(), 'hasta', msgs[-1][0].date())
    hist_tot = Counter()
    hist_year = defaultdict(Counter)
    g_years = Counter()
    for ts, who, _ in msgs:
        hist_tot[who] += 1
        hist_year[who][ts.year] += 1
        g_years[ts.year] += 1
    hist_rank = {a: i + 1 for i, (a, _) in enumerate(hist_tot.most_common())}

    G = Stats()
    P = defaultdict(Stats)
    reply_to = defaultdict(Counter)   # yo -> a quien le contesto
    prev = None
    for ts, who, txt in msgs:
        if ts.year != YEAR:
            prev = (ts, who)
            continue
        starter = prev is None or (ts - prev[0]) >= timedelta(hours=3)
        G.add(ts, txt, starter)
        P[who].add(ts, txt, starter)
        if prev and prev[1] != who and (ts - prev[0]) <= timedelta(minutes=3):
            reply_to[who][prev[1]] += 1
        prev = (ts, who)

    authors = [a for a, _ in sorted(P.items(), key=lambda kv: -kv[1].n) if nick_of(a)]
    nick = {a: nick_of(a) for a in authors}
    last = max(G.days)
    span = (last - date(YEAR, 1, 1)).days + 1

    # palabra insignia: la que usas mucho mas que el resto
    def signature(a):
        s = P[a]
        nu, ng = sum(s.words.values()) or 1, sum(G.words.values()) or 1
        out = []
        for w, c in s.words.items():
            if c < 6 or len(w) < 4:
                continue
            rest = G.words[w] - c
            out.append((c / nu / ((rest + 2) / (ng - nu + 1)) * math.log(c), w, c))
        return [[w, c] for _, w, c in sorted(out, reverse=True)[:3]]

    # arquetipos por z-score entre los activos
    active = [a for a in authors if P[a].n >= 100]
    metr = {
        'buho': lambda s: s.night / s.n,
        'gallo': lambda s: sum(s.hours[5:8]) / s.n,
        'meme': lambda s: s.media / s.n,
        'risas': lambda s: s.laughs / max(s.textn, 1),
        'novelista': lambda s: s.chars / max(s.textn, 1),
        'chispa': lambda s: s.starters / s.n,
        'noticiero': lambda s: s.links / s.n,
        'pregunton': lambda s: s.questions / max(s.textn, 1),
        'griton': lambda s: s.caps / max(s.textn, 1),
        'arrepentido': lambda s: s.deleted / s.n,
        'constante': lambda s: len(s.days) / span,
    }
    z = defaultdict(dict)
    leaders = {}
    for k, f in metr.items():
        vals = {a: f(P[a]) for a in active}
        mu = sum(vals.values()) / len(vals)
        sd = (sum((v - mu) ** 2 for v in vals.values()) / len(vals)) ** .5 or 1
        for a, v in vals.items():
            z[a][k] = (v - mu) / sd
        leaders[k] = max(vals, key=vals.get)
    arche = {}
    taken = Counter()
    if authors:
        arche[authors[0]] = 'motor'
    for a in authors:
        if a in arche:
            continue
        if a not in active:
            arche[a] = 'fantasma'
            continue
        # prefiere arquetipos aun no repetidos
        k = max(z[a], key=lambda k: z[a][k] - 0.6 * taken[k])
        arche[a] = k
        taken[k] += 1

    people = []
    for i, a in enumerate(authors):
        s = P[a]
        d = s.base()
        to = [(b, c) for b, c in reply_to[a].most_common() if b in nick][:1]
        frm = sorted(((c[a], b) for b, c in reply_to.items() if b in nick and c[a]), reverse=True)[:1]
        k = arche[a]
        d.update({
            'id': slug(nick[a]), 'nick': nick[a], 'rank': i + 1,
            'pct': round(100 * s.n / G.n, 1), 'perDay': round(s.n / span, 1),
            'sig': signature(a),
            'buddyTo': [nick[to[0][0]], to[0][1]] if to else None,
            'buddyFrom': [nick[frm[0][1]], frm[0][0]] if frm else None,
            'arche': {'key': k, 'title': ARCHES[k][0], 'icon': ARCHES[k][1], 'text': ARCHES[k][2]},
            'hist': {'total': hist_tot[a], 'rank': hist_rank[a],
                     'years': {str(y): hist_year[a][y] for y in sorted(g_years)}},
        })
        people.append(d)

    def award(title, icon, f, fmt, pool=None):
        a = max(pool or authors, key=lambda a: f(P[a]))
        return {'title': title, 'icon': icon, 'nick': nick[a], 'value': fmt(P[a])}

    big = [a for a in authors if P[a].textn >= 300]
    awards = [
        award('El que más escribió', '🏆', lambda s: s.n, lambda s: f'{s.n:,} mensajes'),
        award('El más desvelado', '🦉', lambda s: s.night, lambda s: f'{s.night:,} mensajes de madrugada'),
        award('El más risueño', '😂', lambda s: s.laughs, lambda s: f'{s.laughs:,} mensajes con risa'),
        award('Rey del multimedia', '🖼️', lambda s: s.media, lambda s: f'{s.media:,} fotos, stickers y audios'),
        award('El que enciende el chat', '🔥', lambda s: s.starters, lambda s: f'{s.starters:,} pláticas iniciadas'),
        award('El de los testamentos', '📜', lambda s: s.chars / max(s.textn, 1),
              lambda s: f'{round(s.chars / max(s.textn, 1))} letras por mensaje', big),
        award('El que más borra', '🫣', lambda s: s.deleted, lambda s: f'{s.deleted:,} mensajes eliminados'),
        award('El más constante', '📆', lambda s: len(s.days), lambda s: f'{len(s.days)} días activo'),
    ]

    prev_order = sorted((a for a in hist_tot if nick_of(a) and hist_year[a][YEAR - 1]),
                        key=lambda a: -hist_year[a][YEAR - 1])
    prev_rank = {a: i + 1 for i, a in enumerate(prev_order)}

    g = G.base()
    g.update({
        'year': YEAR, 'people': len(authors), 'span': span,
        'lastLabel': f'{last.day} de {MESES[last.month - 1]}',
        'prev': g_years.get(YEAR - 1, 0),
        'ranking': [[nick[a], P[a].n, prev_rank.get(a)] for a in authors],
        'awards': awards,
        'words': G.words.most_common(24),
        'hist': {'total': len(msgs), 'since': msgs[0][0].year,
                 'years': {str(y): g_years[y] for y in sorted(g_years)}},
    })
    out = {'group': g, 'people': people}
    os.makedirs(os.path.join(HERE, 'recap'), exist_ok=True)
    with open(os.path.join(HERE, 'recap', 'data.js'), 'w', encoding='utf-8') as f:
        f.write('window.RECAP=' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f'{YEAR}: {G.n:,} mensajes, {len(authors)} personas -> recap/data.js')
    for p in people:
        print(f"  #{p['rank']:>2} {p['nick']:<12} {p['n']:>5}  {p['arche']['title']:<18} insignia={[w for w, _ in p['sig']]}")
    print('  top palabras:', [w for w, _ in g['words']])
    print('  mejor mes/semana/dia:', g['bestMonth'], g['bestWeek'], g['bestDay'])
    print('  premios:', [(a['title'], a['nick'], a['value']) for a in awards])


if __name__ == '__main__':
    main()
