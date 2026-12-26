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
TEMPI = [(40, 20), (45, 15), (50, 10), (30, 30)]   # settimane 1-4 di ogni blocco dal 2° in poi

# Per ogni fase e giorno: varianti (il blocco sceglie a rotazione). w=riscaldamento, m=centrale, c=defaticamento.
R = dict(
    gambe_w=[['gm', 'sqh', 'cel', 'tal'], ['cw', 'sqh', 'gdx', 'gsx'], ['gm', 'sqh', 'cldx', 'clsx'], ['cw', 'sqh', 'edx', 'esx'], ['cw', 'sqh', 'cal', 'gm']],
    gambe_c=[['qdx', 'qsx', 'f4dx', 'f4sx'], ['pdx', 'psx', 'f4dx', 'f4sx'], ['qdx', 'qsx', 'cel', 'res'], ['qdx', 'qsx', 'bfe', 'aig'], ['pic', 'fab', 'pav', 'res']],
    alto_w=[['cw', 'asc', 'gm', 'psc'], ['cw', 'asc', 'ang', 'cob'], ['cw', 'pol', 'ago', 'asc']],
    alto_c=[['pedx', 'pesx', 'bam', 'res'], ['pedx', 'pesx', 'cob', 'bam'], ['amu', 'mid', 'bic', 'bam']],
    tutto_w=[['cs', 'asc', 'sqh', 'gm'], ['cw', 'jj', 'sqh', 'asc'], ['cw', 'gg', 'sqh', 'asc']],
    tutto_c=[['cw', 'f4dx', 'f4sx', 'res'], ['cw', 'qdx', 'qsx', 'res']],
    addome_w=[['gm', 'bd', 'asc', 'db'], ['gm', 'cob', 'asc', 'at']],
    addome_c=[['bam', 'gm', 'gp', 'res'], ['cob', 'bam', 'gp', 'res'], ['aig', 'bam', 'bfe', 'res'], ['tsd', 'sse', 'bam', 'res']],
    cardio_w=[['cw', 'cs', 'sk', 'sqh'], ['cw', 'cs', 'jj', 'sqh'], ['cw', 'gg', 'scm', 'sqh'], ['cw', 'bsg', 'cls', 'sqh'], ['cw', 'gbg', 'cs', 'sqh']],
    cardio_c=[['cw', 'pdx', 'psx', 'res'], ['cw', 'qdx', 'qsx', 'res']],
)
M = {
    'Costruzione': dict(
        gambe=[['sq', 'aff', 'pon'], ['sq', 'cqz', 'sqm'], ['aff', 'ssd', 'tal']],
        alto=[['fm', 'at', 'psc'], ['fl', 'at', 'ang'], ['fg', 'sup', 'psc']],
        mob=[['gm', 'cel', 'asc', 'ang', 'cob', 'bd', 'ndx', 'nsx', 'bfe', 'res'],
             ['gm', 'cl', 'asc', 'ang', 'psc', 'at', 'cel', 'gdx', 'gsx', 'res'],
             ['gm', 'ago', 'amu', 'gmu', 'mid', 'sse', 'cag', 'pav', 'tsd', 'res']],
        tutto=[['sq', 'fm', 'plk'], ['aff', 'fl', 'mc'], ['gg', 'fl', 'sq']],
        addome=[['plk', 'bd', 'db'], ['db', 'sup', 'sfb'], ['gsd', 'cbi', 'ttg']],
        cardio=[None, ['jj', 'gbg', 'mc'], ['scm', 'cls', 'bsg']],         # None = giorno degli scatti
    ),
    'Forza': dict(
        gambe=[['bdx', 'bsx', 'sq'], ['aff', 'pon', 'sqm'], ['bdx', 'bsx', 'cqz'], ['sq', 'aff', 'tal']],
        alto=[['fl', 'sup', 'at'], ['fl', 'plk', 'ang'], ['fl', 'fp', 'sup'], ['fl', 'at', 'plk']],
        mob=[['gm', 'cl', 'asc', 'ang', 'psc', 'at', 'cel', 'hdx', 'hsx', 'res'],
             ['gm', 'cel', 'cob', 'asc', 'ang', 'db', 'ndx', 'nsx', 'aig', 'res'],
             ['ago', 'pol', 'gmu', 'tin', 'amu', 'pag', 'pic', 'fab', 'bic', 'res']],
        tutto=[['bur', 'fl', 'sq'], ['gtp', 'fl', 'mc'], ['sq', 'plk', 'bur'], ['pon', 'fl', 'aff']],
        addome=[['plk', 'pldx', 'plsx'], ['hh', 'db', 'sup'], ['ag', 'pldx', 'plsx'], ['gad', 'cbi', 'tru']],
        cardio=[None, ['jj', 'mc', 'sj'], ['cls', 'bsg', 'gg'], ['ga', 'gbg', 'mc']],
    ),
    'Potenza': dict(
        gambe=[['sj', 'bdx', 'bsx'], ['sj', 'aff', 'cqz'], ['bdx', 'bsx', 'sj'], ['ssd', 'sj', 'aff'], ['sj', 'bdx', 'bsx']],
        alto=[['fl', 'plk', 'sup'], ['fl', 'mc', 'at'], ['fl', 'sup', 'psc'], ['fl', 'fp', 'plk'], ['fl', 'sup', 'plk']],
        mob=[['gm', 'cel', 'cob', 'asc', 'ang', 'db', 'ndx', 'nsx', 'gp', 'res'],
             ['gm', 'cl', 'asc', 'ang', 'psc', 'at', 'cel', 'hdx', 'hsx', 'res'],
             ['gm', 'ago', 'gmu', 'tin', 'cag', 'afl', 'pic', 'tsd', 'mid', 'res']],
        tutto=[['bur', 'mc', 'sj', 'jj'], ['bur', 'fl', 'sq', 'mc'], ['bur', 'mc', 'sj', 'jj'], ['bur', 'fl', 'aff', 'mc'],
               ['bur', 'mc', 'sj', 'jj']],                  # 4 esercizi = circuito senza defaticamento
        addome=[['plk', 'pldx', 'plsx'], ['hh', 'mc', 'sup'], ['sfb', 'hh', 'plk'], ['tru', 'gtp', 'cbi'], ['gad', 'gsd', 'mc']],
        cardio=[None, ['bur', 'mc', 'sj', 'jj'], ['bur', 'gbg', 'sj', 'gg'], ['bur', 'cls', 'sj', 'bsg'], None],
    ),
}
SCATTO_BASE = {1: 20, 2: 25, 3: 30, 4: 30}
MOB7 = ['gm', 'cel', 'cob', 'bam', 'res']


def circuito(t, w, m, c, on, off):
    q = [[k, 30, 'warm'] for k in w]
    for _ in range(2):
        for k in m:
            q += [[k, on, 'work'], ['rest', off, 'rest']]
    q += [[k, 30, 'cool'] for k in c]
    return dict(t=t, tratti=q)


def scatti(w, c, x):
    q = [[k, 30, 'warm'] for k in w]
    for _ in range(2):
        q += [['spr', x, 'work'], ['rec', 180 - x, 'rest']]
    q += [[k, 30, 'cool'] for k in c]
    return dict(t='Cardio a scatti', tratti=q)


def test():
    return dict(t='Test e camminata', tratti=[['tfl', 60, 'work'], ['rest', 30, 'rest'], ['tsq', 60, 'work'], ['cam', 450, 'flow']])


def blocco1(sett):
    """Prime 4 settimane: uguali ai video e alla pagina web."""
    on, off = V.WK[sett]; out = []
    for i, d in enumerate(V.DAYS):
        if d['k'] == 'c':
            out.append(circuito(d['t'], d['w'], d['m'], d['c'], on, off))
        elif d['k'] == 'f':
            out.append(dict(t=d['t'], tratti=[[k, 60, 'flow'] for k in d['l']]))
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
    g.append(dict(t='Mobilità e postura', tratti=[[k_, 60, 'flow'] for k_ in pick(P['mob'])]))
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
        g.append(dict(t='Camminata e mobilità', tratti=[['cam', 300, 'flow']] + [[k_, 60, 'flow'] for k_ in MOB7]))
    return dict(n=n, blocco=b, fase=f, lavoro=on, pausa=off, scatto=x, scarico=scarico, giorni=g)


def anno():
    S = [settimana(n) for n in range(1, 53)]
    for s in S:
        for gi, d in enumerate(s['giorni']):
            tot = sum(t[1] for t in d['tratti'])
            assert tot == 600, (s['n'], gi + 1, tot)
            for t in d['tratti']:
                assert t[0] == 'rest' or t[0] in V.EX, t[0]
    return S


if __name__ == '__main__':
    S = anno()
    from collections import Counter
    c = Counter(t[0] for s in S for d in s['giorni'] for t in d['tratti'] if t[2] == 'work')
    print('ok 52 settimane, esercizi di lavoro usati:', len(c))
    print(c.most_common())
    unused = [k for k in V.EX if k not in {t[0] for s in S for d in s['giorni'] for t in d['tratti']}]
    print('mai usati nel piano:', unused)
