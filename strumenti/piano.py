#!/usr/bin/env python3
"""Piano di un anno: 52 settimane = 13 blocchi da 4 settimane, ogni giorno 10 minuti esatti.

Fasi:  Base (blocco 1, uguale ai video) → Costruzione (2-4) → Forza (5-8) → Potenza (9-13).
Nei blocchi 2-13 il tempo di lavoro cresce (40/20, 45/15, 50/10) e la 4ª settimana è di scarico (30/30) con il test.
Gli esercizi restano uguali per tutto il blocco (così si migliora) e cambiano al blocco successivo.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video as V

FASI = [(1, 1, 'Base'), (2, 4, 'Costruzione'), (5, 8, 'Forza'), (9, 13, 'Potenza')]
TEMPI = [(40, 20), (45, 15), (50, 10), (30, 20)]   # settimane 1-4 di ogni blocco dal 2° in poi

# Due categorie:
#  - "fisico": esercizi a ripetizioni, nei giri a tempo con la pausa (fase "work");
#  - "postura": postura, "sblocco" e allungamenti. Si fanno come lo stretching: lenti, tenendo la posizione
#    e respirando. Vanno solo nel riscaldamento, nel defaticamento e nei giorni di mobilità (fase "tieni"),
#    mai nei giri a tempo.
POSTURA = {
    'gm', 'asc', 'ang', 'cel', 'cob', 'ndx', 'nsx', 'pol', 'ago', 'cnc', 'cl', 'mnt', 'gmu', 'rbt', 'smr', 'res',
    'qdx', 'qsx', 'f4dx', 'f4sx', 'pedx', 'pesx', 'pdx', 'psx', 'bam', 'gp', 'bfe', 'aig', 'amu', 'sse', 'cag', 'fab',
    'pav', 'pag', 'pic', 'tsd', 'afl', 'bic', 'mid', 's90', 'cuc', 'fadx', 'fasx', 'sqp',
    'cmdx', 'cmsx', 'rana', 'cvdx', 'cvsx', 'aqdx', 'aqsx', 'vuo', 'gmw', 'arc', 'sfi', 'esd', 'scd', 'ats', 'fsd', 'lbdx', 'lbsx', 'apd', 'ovdx', 'ovsx',
}
# Livello: 1 facile, 2 medio, 3 avanzato (solo nelle fasi finali).
LIVELLO = dict.fromkeys(POSTURA, 1) | dict(pic=2, cag=2, aig=2, s90=2, afl=2, cmdx=2, cmsx=2, arc=2)
LIVELLO |= dict.fromkeys(
    'cw cs sk sqh tal gdx gsx adx asx edx esx sed fm pon bd db cldx clsx hdx hsx cal gsd at psc cqz idr gg cls bsg gbg '
    'cam rec sq cru rra pgi tin ttg sup fg ftv eqdx eqsx tfl tsq tcp cfdx cfsx addx adsx gwdx gwsx ttl mgi sldx slsx ttd ay'.split(), 1)
LIVELLO |= dict.fromkeys(
    'ga scm jj sqm gtp ag hh plk pldx plsx fl aff ssd sgdx sgsx p1g gad sfb cbi tru bar cri mc spr pin hts ors val bru'.split(), 2)
LIVELLO |= dict.fromkeys('fp bdx bsx sj bur rno fty fdi trg stl'.split(), 3)
MAXLIV = {'Base': 2, 'Costruzione': 2, 'Forza': 3, 'Potenza': 3}

# Per ogni fase e giorno: varianti (il blocco sceglie a rotazione). w=riscaldamento, m=centrale, c=defaticamento.
R = dict(
    gambe_w=[['gm', 'sqh', 'cel', 'tal'], ['cw', 'sqh', 'gdx', 'gsx'], ['gm', 'sqh', 'cldx', 'clsx'], ['cw', 'sqh', 'edx', 'esx'],
             ['cw', 'sqh', 'cal', 'gm'], ['cw', 'sqh', 'adx', 'asx'], ['cnc', 'sqh', 'sed', 'tal'], ['cw', 'sqh', 'eqdx', 'eqsx'], ['cw', 'sqh', 'hdx', 'hsx'], ['cw', 'sqh', 'cvdx', 'cvsx'], ['cw', 'sqh', 'sldx', 'slsx']],
    gambe_c=[['qdx', 'qsx', 'f4dx', 'f4sx'], ['pdx', 'psx', 'f4dx', 'f4sx'], ['qdx', 'qsx', 'cel', 'res'], ['qdx', 'qsx', 'bfe', 'aig'],
             ['pic', 'fab', 'pav', 'res'], ['s90', 'qdx', 'qsx', 'res'], ['fadx', 'fasx', 'qdx', 'qsx'], ['cmdx', 'cmsx', 'rana', 'res'], ['aqdx', 'aqsx', 'qdx', 'qsx'], ['gmw', 'pdx', 'psx', 'res']],
    alto_w=[['cw', 'asc', 'gm', 'psc'], ['cw', 'asc', 'ang', 'cob'], ['cw', 'pol', 'ago', 'asc'], ['cw', 'mnt', 'smr', 'asc'], ['cw', 'scd', 'esd', 'asc'], ['cw', 'ovdx', 'ovsx', 'apd']],
    alto_c=[['pedx', 'pesx', 'bam', 'res'], ['pedx', 'pesx', 'cob', 'bam'], ['amu', 'mid', 'bic', 'bam'], ['cuc', 'pedx', 'pesx', 'res'], ['sfi', 'ats', 'bam', 'res'], ['lbdx', 'lbsx', 'fsd', 'res']],
    tutto_w=[['cs', 'asc', 'sqh', 'gm'], ['cw', 'jj', 'sqh', 'asc'], ['cw', 'gg', 'sqh', 'asc'], ['cw', 'cnc', 'sqh', 'asc']],
    tutto_c=[['cw', 'f4dx', 'f4sx', 'res'], ['cw', 'qdx', 'qsx', 'res'], ['cw', 'cuc', 's90', 'res']],
    addome_w=[['gm', 'bd', 'asc', 'db'], ['gm', 'cob', 'asc', 'at'], ['rbt', 'smr', 'gm', 'bd'], ['gm', 'ttg', 'asc', 'bd'], ['rbt', 'ttl', 'gm', 'bd']],
    addome_c=[['bam', 'gm', 'gp', 'res'], ['cob', 'bam', 'gp', 'res'], ['aig', 'bam', 'vuo', 'res'], ['tsd', 'sse', 'bam', 'res'],
              ['rbt', 'gp', 'bam', 'res'], ['cuc', 'tsd', 'bfe', 'res'], ['fsd', 'gp', 'bam', 'res']],
    cardio_w=[['cw', 'cs', 'sk', 'sqh'], ['cw', 'cs', 'jj', 'sqh'], ['cw', 'gg', 'scm', 'sqh'], ['cw', 'bsg', 'cls', 'sqh'], ['cw', 'gbg', 'cs', 'sqh'], ['cw', 'ttd', 'cs', 'sqh']],
    cardio_c=[['cw', 'pdx', 'psx', 'res'], ['cw', 'qdx', 'qsx', 'res'], ['cw', 'gmw', 'pdx', 'psx']],
)
# Ogni blocco di una fase ha esercizi diversi (lista lunga quanto i blocchi della fase): settimane varie
# e complete (gambe e glutei, parte alta, addome, cardio, mobilità). Nel blocco restano uguali per migliorare.
M = {
    'Costruzione': dict(
        gambe=[['sq', 'addx', 'adsx'], ['aff', 'p1g', 'cqz'], ['sgdx', 'sgsx', 'sqm']],
        alto=[['fm', 'at', 'psc'], ['ftv', 'sup', 'tin'], ['fg', 'pin', 'ay']],
        mob=[['gm', 'cel', 'asc', 'ang', 'cob', 'sqp', 'ndx', 'nsx', 'rana', 'res'],
             ['cnc', 'mnt', 'smr', 'ago', 'cuc', 'sfi', 'pic', 'tsd', 'ats', 'res'],
             ['gm', 'ago', 'amu', 'gmu', 'mid', 'sse', 'cag', 'aqdx', 'aqsx', 'res']],
        tutto=[['aff', 'fl', 'plk'], ['sq', 'fm', 'gtp'], ['pon', 'ftv', 'bru']],
        addome=[['cru', 'pgi', 'db'], ['mgi', 'bd', 'plk'], ['tcp', 'cfdx', 'cfsx']],
        cardio=[None, ['jj', 'gbg', 'mc'], ['scm', 'cls', 'bsg']],         # None = giorno degli scatti
    ),
    'Forza': dict(            # gli avanzati (livello 3) solo negli ultimi due blocchi
        gambe=[['sq', 'ssd', 'cqz'], ['gwdx', 'gwsx', 'hts'], ['bdx', 'bsx', 'pon'], ['rno', 'aff', 'idr']],
        alto=[['fl', 'sup', 'at'], ['fl', 'ay', 'pin'], ['fp', 'sup', 'tin'], ['fty', 'at', 'plk']],
        mob=[['gm', 'cl', 'asc', 'ang', 'pol', 'mnt', 'cel', 'fadx', 'fasx', 'res'],
             ['cnc', 'ago', 'cuc', 's90', 'pic', 'cmdx', 'cmsx', 'mnt', 'rbt', 'res'],
             ['ago', 'pol', 'gmu', 'smr', 'amu', 'pag', 'pic', 'fab', 'vuo', 'res'],
             ['gm', 'cel', 'cob', 'asc', 'ang', 'sqp', 'ndx', 'nsx', 'arc', 'res']],
        tutto=[['aff', 'ors', 'mc'], ['gtp', 'sq', 'fg'], ['bur', 'fl', 'sq'], ['bur', 'pin', 'sq']],
        addome=[['plk', 'pldx', 'plsx'], ['hh', 'cri', 'sup'], ['val', 'rra', 'db'], ['gad', 'cbi', 'bar']],
        cardio=[None, ['jj', 'mc', 'ga'], ['cls', 'bsg', 'gg'], ['ga', 'sj', 'mc']],
    ),
    'Potenza': dict(
        gambe=[['sj', 'bdx', 'bsx'], ['sj', 'aff', 'cqz'], ['sgdx', 'sgsx', 'sj'], ['rno', 'ssd', 'sj'], ['sj', 'hts', 'p1g']],
        alto=[['fl', 'sup', 'psc'], ['fp', 'tin', 'at'], ['fty', 'pgi', 'psc'], ['fdi', 'fp', 'plk'], ['fty', 'sup', 'pin']],
        mob=[['gm', 'cel', 'cob', 'asc', 'ang', 'sqp', 'ndx', 'nsx', 'gp', 'res'],
             ['gm', 'cl', 'asc', 'ang', 'pol', 'mnt', 'cel', 'fadx', 'fasx', 'res'],
             ['gm', 'ago', 'gmu', 'smr', 'cag', 'afl', 'pic', 'tsd', 'mid', 'res'],
             ['cnc', 'mnt', 'smr', 'cuc', 's90', 'cvdx', 'cvsx', 'aig', 'rbt', 'res'],
             ['ago', 'pol', 'amu', 'sse', 'cag', 'pag', 'fab', 's90', 'bic', 'res']],
        tutto=[['bur', 'mc', 'sq', 'jj'], ['bur', 'fl', 'sgdx', 'sgsx'], ['bur', 'mc', 'sq', 'jj'], ['bur', 'ors', 'aff', 'mc'],
               ['bur', 'mc', 'sj', 'jj']],                  # 4 esercizi = circuito senza defaticamento
        addome=[['plk', 'pldx', 'plsx'], ['hh', 'gsd', 'sup'], ['stl', 'cri', 'db'], ['tru', 'val', 'cbi'], ['trg', 'sfb', 'rra']],
        cardio=[None, ['bur', 'mc', 'sj', 'jj'], ['ga', 'gbg', 'sj', 'gg'], ['ga', 'cls', 'sj', 'bsg'], None],
    ),
}
SCATTO_BASE = {1: 20, 2: 25, 3: 30, 4: 30}
MOB7 = [['gm', 'cel', 'cob', 'bam', 'res'], ['cnc', 'mnt', 'cuc', 'rbt', 'res'], ['gm', 'ago', 's90', 'bfe', 'res'], ['scd', 'esd', 'sfi', 'ats', 'res'], ['apd', 'lbdx', 'lbsx', 'fsd', 'res'], ['ovdx', 'ovsx', 'apd', 'ats', 'res']]


PREP = 5          # secondi per cambiare posizione e vedere l'esercizio che arriva (gennaio 2027)
DEF_EXTRA = ['qdx', 'qsx']   # allungamento finale per i circuiti senza defaticamento, se avanza tempo


def circuito(t, w, m, c, on, off):
    q = [[k, 30, 'warm'] for k in w]
    for _ in range(2):
        for k in m:
            q += [[k, on, 'work'], ['rest', off, 'rest']]
    # con pause corte (30+20) avanza tempo: va all'allungamento finale, così restano 10 minuti
    avanza = 2 * len(m) * (60 - on - off)
    tempo_def = 30 * len(c) + avanza
    c = c or (DEF_EXTRA if avanza else [])
    q += [[k, tempo_def // len(c), 'cool'] for k in c]
    return dict(t=t, tratti=q)


def con_preparazione(q):
    """Prima di ogni esercizio senza pausa davanti: 5 secondi per prepararsi (si vede l'esercizio dopo).
    I 5 secondi si tolgono all'esercizio stesso; per quelli a tempo (lavoro) alla pausa che segue."""
    q = [list(t) for t in q]; out = []
    for i, t in enumerate(q):
        if i > 0 and q[i - 1][0] not in ('rest', 'rec') and t[0] not in ('rest', 'rec'):
            out.append(['rest', PREP, 'rest'])
            if t[2] == 'work' and i + 1 < len(q) and q[i + 1][0] in ('rest', 'rec'):
                q[i + 1][1] -= PREP
            else:
                t[1] -= PREP
        out.append(t)
    return out


def scatti(w, c, x):
    q = [[k, 30, 'warm'] for k in w]
    for _ in range(2):
        q += [['spr', x, 'work'], ['rec', 180 - x, 'rest']]
    q += [[k, 30, 'cool'] for k in c]
    return dict(t='Cardio a scatti', tratti=q)


def test():
    return dict(t='Test e camminata', tratti=[['tfl', 60, 'work'], ['rest', 30, 'rest'], ['tsq', 60, 'work'], ['cam', 450, 'flow']])


# Blocco 1: come i video, ma senza esercizi di postura nei giri a tempo (gennaio 2027).
B1 = {1: dict(m=['fl', 'at', 'sup']),
      3: dict(m=['aff', 'fg', 'mc']),
      2: dict(l=['gm', 'cl', 'asc', 'ang', 'cob', 'cel', 'mnt', 'qdx', 'qsx', 'res'])}


def blocco1(sett):
    """Prime 4 settimane: come i video e la pagina web (vedi B1)."""
    on, off = V.WK[sett]; out = []
    for i, d in enumerate(V.DAYS):
        d = {**d, **B1.get(i, {})}
        if d['k'] == 'c':
            out.append(circuito(d['t'], d['w'], d['m'], d['c'], on, off))
        elif d['k'] == 'f':
            out.append(dict(t=d['t'], tratti=[[k, 60, 'tieni'] for k in d['l']]))
        elif d['k'] == 's':
            out.append(scatti(d['w'], d['c'], SCATTO_BASE[sett]))
        else:
            out.append(test())
    return out


def fase_di(b):
    return next(n for a, z, n in FASI if a <= b <= z)


def settimana(n):
    b, i = (n - 1) // 4 + 1, (n - 1) % 4 + 1
    f = fase_di(b)
    if b == 1:
        on, off = V.WK[i]; x = SCATTO_BASE[i]
        return dict(n=n, blocco=b, fase=f, lavoro=on, pausa=off, scatto=x, scarico=False, giorni=blocco1(i))
    on, off = TEMPI[i - 1]; scarico = i == 4; x = 20 if scarico else 30
    P = M[f]; first = next(a for a, z, nn in FASI if nn == f); k = b - first
    pick = lambda lst: lst[k % len(lst)]
    alt = lambda key: R[key][b % len(R[key])]
    g = []
    gm = pick(P['gambe']); g.append(circuito('Gambe e glutei', alt('gambe_w'), gm, alt('gambe_c'), on, off))
    g.append(circuito('Parte alta e postura', alt('alto_w'), pick(P['alto']), alt('alto_c'), on, off))
    g.append(dict(t='Mobilità e postura', tratti=[[k_, 60, 'tieni'] for k_ in pick(P['mob'])]))
    tm = pick(P['tutto'])
    g.append(circuito('Tutto il corpo' if len(tm) == 3 else 'Circuito tutto il corpo', alt('tutto_w'), tm,
                      alt('tutto_c') if len(tm) == 3 else [], on, off))
    g.append(circuito('Addome e schiena', alt('addome_w'), pick(P['addome']), alt('addome_c'), on, off))
    cm = pick(P['cardio'])
    if cm is None:
        g.append(scatti(alt('cardio_w'), alt('cardio_c'), x))
    else:
        g.append(circuito('Cardio a circuito', alt('cardio_w'), cm, alt('cardio_c') if len(cm) == 3 else [], on, off))
    if scarico:
        g.append(test())
    else:
        g.append(dict(t='Camminata e mobilità', tratti=[['cam', 300, 'flow']] + [[k_, 60, 'tieni'] for k_ in MOB7[b % len(MOB7)]]))
    return dict(n=n, blocco=b, fase=f, lavoro=on, pausa=off, scatto=x, scarico=scarico, giorni=g)


def anno():
    S = [settimana(n) for n in range(1, 53)]
    for s in S:
        for d in s['giorni']:
            d['tratti'] = con_preparazione(d['tratti'])
    for s in S:
        for gi, d in enumerate(s['giorni']):
            tot = sum(t[1] for t in d['tratti'])
            assert tot == 600, (s['n'], gi + 1, tot)
            for t in d['tratti']:
                assert t[0] == 'rest' or t[0] in V.EX, t[0]
                if t[2] == 'work':
                    assert t[0] not in POSTURA, ('postura nei giri a tempo', s['n'], t[0])
                    assert LIVELLO[t[0]] <= MAXLIV[s['fase']], ('troppo difficile', s['n'], t[0])
                if t[2] in ('tieni', 'cool') and t[0] != 'cw':
                    assert t[0] in POSTURA, ('non è postura', s['n'], t[0])
    assert set(LIVELLO) == set(V.EX), set(V.EX) ^ set(LIVELLO)
    return S


if __name__ == '__main__':
    S = anno()
    from collections import Counter
    c = Counter(t[0] for s in S for d in s['giorni'] for t in d['tratti'] if t[2] == 'work')
    print('ok 52 settimane, esercizi di lavoro usati:', len(c))
    print(c.most_common())
    unused = [k for k in V.EX if k not in {t[0] for s in S for d in s['giorni'] for t in d['tratti']}]
    print('mai usati nel piano:', unused)
