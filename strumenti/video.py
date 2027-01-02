#!/usr/bin/env python3
"""Crea i video di allenamento da 10 minuti (un omino animato + timer + voce).

Uso:
  python3 video.py sheet OUT.png            foglio di prova con tutte le pose
  python3 video.py day N OUT.mp4 [SETT]     video del giorno N (1-7), settimana SETT (1-4)
Serve: ffmpeg, Pillow, numpy, piper-tts con la voce it_IT-paola-medium (variabile VOICE).
"""
import sys, os, math, glob, hashlib, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 24
W, H = 1280, 720
SW, SH, FLOOR, SS = 780, 650, 600, 2
SR = 22050
VOICE = os.environ.get('VOICE', 'it_IT-paola-medium.onnx')
VCACHE = os.environ.get('VCACHE', 'voce-cache')
C = dict(bg=(255, 255, 255), ink=(21, 23, 28), mut=(91, 96, 107), line=(227, 229, 234),
         hot=(232, 64, 28), rest=(37, 87, 214), warm=(201, 138, 6),
         a=(31, 41, 55), b=(128, 140, 160), mat=(219, 228, 252), wall=(240, 242, 246),
         wall2=(205, 210, 220), bed=(150, 160, 180), bed2=(228, 232, 240), towel=(232, 64, 28),
         shadow=(238, 240, 243), white=(255, 255, 255), chair=(176, 124, 74))


def font(names, size):
    for n in names:
        for p in glob.glob('/usr/share/fonts/**/' + n, recursive=True):
            return ImageFont.truetype(p, size)
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', size)


FB = lambda s: font(['Inter-Bold.otf', 'Inter-ExtraBold.otf'], s)
FS = lambda s: font(['Inter-SemiBold.otf', 'Inter-Bold.otf'], s)
FR = lambda s: font(['Inter-Regular.otf', 'Inter-Medium.otf'], s)

# ---------------- scheletro ----------------
L = dict(tl=0.27, tu=0.27, neck=0.07, head=0.115, ua=0.30, fa=0.28, th=0.44, sh=0.43, ft=0.17)
SHW, HPW = 0.17, 0.09
RAD = dict(head=.115, pel=.11, mid=.12, ch=.12, nk=.05, rsh=.06, lsh=.06, rel=.045, lel=.045, rwr=.05, lwr=.05,
           rhip=.07, lhip=.07, rkn=.06, lkn=.06, ran=.05, lan=.05, rto=.035, lto=.035)
ALLG = list(RAD)
DEF = dict(tl=0, tu=0, hd=0, ra=(0, 8), rf=(8, 8), la=(0, 8), lf=(8, 8),
           rt=(0, 3), rs=(0, 3), rft=90, lt=(0, 3), ls=(0, 3), lft=90, jy=0.0)


def P(**kw):
    p = dict(DEF)
    for k in ('a', 'f', 't', 's', 'ft'):
        if k in kw:
            v = kw.pop(k); p['r' + k] = v; p['l' + k] = v
    p.update(kw)
    return p


def M(p):
    q = dict(p)
    for k in ('a', 'f', 't', 's', 'ft'):
        q['r' + k], q['l' + k] = p['l' + k], p['r' + k]
    return q


def up(a):
    a = math.radians(a); return np.array([math.sin(a), math.cos(a), 0.0])


def limb(w, b, side):
    w, b = math.radians(w), math.radians(b)
    d0 = np.array([math.sin(w), -math.cos(w), 0.0])
    return d0 * math.cos(b) + np.array([0, 0, side * 1.0]) * math.sin(b)


def fk(p):
    J = {}
    pel = np.zeros(3); J['pel'] = pel
    mid = pel + up(p['tl']) * L['tl']; J['mid'] = mid
    ch = mid + up(p['tu']) * L['tu']; J['ch'] = ch
    hz = math.radians(p.get('hz', 0))  # testa inclinata di lato (orecchio verso la spalla): + verso destra
    hu = up(p['hd']) * math.cos(hz) + np.array([0, 0, math.sin(hz)])
    J['nk'] = ch + hu * L['neck']
    hc = ch + hu * (L['neck'] + L['head']); J['head'] = hc
    nrm = up(p['hd'] + 90)
    for sd, z in (('R', 1), ('L', -1)):
        J['eye' + sd] = hc + nrm * 0.092 + hu * 0.02 + np.array([0, 0, z * 0.045])
    for s, sd in (('r', 1), ('l', -1)):
        sh = ch + np.array([0, 0, sd * SHW]); J[s + 'sh'] = sh
        el = sh + limb(*p[s + 'a'], sd) * L['ua']; J[s + 'el'] = el
        J[s + 'wr'] = el + limb(*p[s + 'f'], sd) * L['fa']
        hp = pel + np.array([0, 0, sd * HPW]); J[s + 'hip'] = hp
        kn = hp + limb(*p[s + 't'], sd) * L['th']; J[s + 'kn'] = kn
        an = kn + limb(*p[s + 's'], sd) * L['sh']; J[s + 'an'] = an
        J[s + 'to'] = an + limb(p[s + 'ft'], 0, sd) * L['ft']
    return J


def lerp(a, b, u):
    o = {}
    for k in a:
        va, vb = a[k], b[k]
        o[k] = tuple(x + (y - x) * u for x, y in zip(va, vb)) if isinstance(va, tuple) else va + (vb - va) * u
    return o


def pose_at(kf, t):
    T = kf[-1][0]
    t = t % T if T > 0 else 0
    for (t0, p0), (t1, p1) in zip(kf, kf[1:]):
        if t0 <= t <= t1:
            u = 0 if t1 == t0 else (t - t0) / (t1 - t0)
            return lerp(p0, p1, u * u * (3 - 2 * u))
    return kf[-1][1]


def low(J, tag):
    if tag in J:
        return J[tag][1] - RAD.get(tag, .05)
    return min(J['r' + tag][1] - RAD['r' + tag], J['l' + tag][1] - RAD['l' + tag])


def rot(J, ph):
    c, s = math.cos(math.radians(ph)), math.sin(math.radians(ph))
    return {k: np.array([v[0] * c + v[1] * s, -v[0] * s + v[1] * c, v[2]]) for k, v in J.items()}


def level(J, a, b):
    f = lambda ph: low(rot(J, ph), a) - low(rot(J, ph), b)
    lo, hi = -45.0, 45.0
    flo = f(lo)
    if flo * f(hi) > 0:
        return rot(J, min(np.linspace(-45, 45, 91), key=lambda ph: abs(f(ph))))
    for _ in range(30):
        m = (lo + hi) / 2; fm = f(m)
        if fm * flo <= 0:
            hi = m
        else:
            lo, flo = m, fm
    return rot(J, (lo + hi) / 2)


# ---------------- pose ----------------
ST = P()
SQU = P(a=(25, 10), f=(40, 10))
SQD = P(tl=38, tu=42, hd=30, t=(88, 8), s=(-26, 8), a=(88, 10), f=(92, 10))
SQH = P(tl=18, tu=20, hd=12, t=(50, 8), s=(-18, 8), a=(60, 10), f=(70, 10))
WAL = P(t=(90, 8), s=(0, 8), a=(35, 14), f=(85, 14))
WAL2 = P(tu=3, hd=2, t=(90, 8), s=(0, 8), a=(35, 14), f=(85, 14))
TOE = P(ft=48, a=(0, 14), f=(10, 14))
PLK = P(tl=90, tu=90, hd=92, t=(-90, 4), s=(-90, 4), ft=0, a=(0, 14), f=(0, 14))
PLD = P(tl=90, tu=90, hd=93, t=(-90, 4), s=(-90, 4), ft=0, a=(-60, 32), f=(30, 22))
PSU = P(tl=90, tu=82, hd=84, t=(-90, 4), s=(-90, 4), ft=0, a=(0, 14), f=(0, 14))
PSD = P(tl=90, tu=98, hd=98, t=(-90, 4), s=(-90, 4), ft=0, a=(0, 14), f=(0, 14))
MCA = P(tl=90, tu=90, hd=92, lt=(-90, 4), ls=(-90, 4), lft=0, rt=(20, 6), rs=(-75, 6), rft=-30, a=(0, 14), f=(0, 14))
QD = P(tl=90, tu=90, hd=100, t=(0, 6), s=(-90, 6), ft=-90, a=(0, 10), f=(0, 10))
CAT = P(tl=72, tu=112, hd=150, t=(0, 6), s=(-90, 6), ft=-90, a=(0, 10), f=(0, 10))
COW = P(tl=104, tu=76, hd=60, t=(0, 6), s=(-90, 6), ft=-90, a=(0, 10), f=(0, 10))
BDA = P(tl=90, tu=90, hd=95, t=(0, 6), s=(-90, 6), ft=-90, la=(0, 10), lf=(0, 10), ra=(95, 8), rf=(95, 8),
        lt=(-88, 5), ls=(-88, 5), lft=0)
PRN = dict(tl=90, tu=90, hd=100, t=(-90, 4), s=(-90, 4), ft=-90)
TD = P(**PRN, a=(0, 86), f=(0, 86))
TU = P(**{**PRN, 'hd': 90}, a=(180, 70), f=(180, 70))
NKD = P(**{**PRN, 'hd': 168}, a=(-82, 12), f=(-86, 12))
NKU = P(**{**PRN, 'hd': 92}, a=(-82, 12), f=(-86, 12))
SUP = dict(tl=-90, tu=-90, hd=-90, a=(88, 12), f=(88, 12))
GDR = P(**SUP, lt=(140, 4), ls=(35, 4), lft=90, rt=(88, 3), rs=(88, 3), rft=178)
GDU = P(**SUP, lt=(140, 4), ls=(35, 4), lft=90, rt=(114, 3), rs=(114, 3), rft=200)
AGD = P(**SUP, t=(88, 4), s=(88, 4), ft=178)
AGU = P(**SUP, t=(176, 4), s=(176, 4), ft=230)
HH1 = P(tl=-90, tu=-76, hd=-66, t=(103, 4), s=(103, 4), ft=150, a=(-106, 10), f=(-106, 10))
HH2 = P(tl=-90, tu=-74, hd=-64, t=(105, 4), s=(105, 4), ft=150, a=(-104, 10), f=(-104, 10))
GP1 = P(tl=-90, tu=-90, hd=-80, t=(200, 6), s=(100, 6), ft=170, a=(125, 14), f=(80, 14))
GP2 = P(tl=-84, tu=-84, hd=-76, t=(204, 6), s=(104, 6), ft=170, a=(128, 14), f=(84, 14))
F4 = P(tl=-90, tu=-90, hd=-85, lt=(140, 4), ls=(35, 4), lft=90, rt=(150, 40), rs=(92, -75), rft=160,
       a=(120, 16), f=(110, 16))
F42 = P(tl=-90, tu=-90, hd=-82, lt=(144, 4), ls=(38, 4), lft=90, rt=(154, 40), rs=(95, -75), rft=160,
        a=(124, 16), f=(112, 16))
QR = P(rt=(-8, 3), rs=(-165, 3), rft=-110, ra=(-30, 12), rf=(-15, 12), la=(70, 22), lf=(80, 22))
QR2 = P(hd=4, rt=(-10, 3), rs=(-167, 3), rft=-110, ra=(-32, 12), rf=(-17, 12), la=(72, 22), lf=(82, 22))
PER = P(ra=(-88, 28), rf=(178, 10))
PER2 = P(tu=2, ra=(-92, 28), rf=(180, 10))
PDR = P(tl=18, tu=20, hd=18, lt=(40, 3), ls=(-4, 3), lft=90, rt=(-30, 3), rs=(-30, 3), rft=90, a=(95, 10), f=(95, 10))
PDR2 = P(tl=22, tu=24, hd=22, lt=(44, 3), ls=(-2, 3), lft=90, rt=(-31, 3), rs=(-31, 3), rft=90, a=(96, 10), f=(96, 10))
BAM = P(tl=103, tu=105, hd=108, t=(60, 8), s=(-90, 8), ft=-90, a=(76, 12), f=(80, 12))
BAM2 = P(tl=100, tu=102, hd=106, t=(60, 8), s=(-90, 8), ft=-90, a=(76, 12), f=(80, 12))
RE1 = P(a=(0, 8), f=(4, 8))
RE2 = P(tu=-2, hd=-4, a=(6, 40), f=(10, 44))
AW = P(a=(0, 92), f=(0, 178))
AT = P(a=(0, 155), f=(0, 165))
AF = P(a=(18, 40), f=(18, 40))
AU = P(a=(180, 34), f=(180, 34))
AB = P(a=(335, 40), f=(335, 40))


def run(knee, shin, arm, T, lean=6):
    A = P(tl=lean, tu=lean, hd=4, rt=(knee, 4), rs=(shin, 4), rft=80, lt=(-6, 3), ls=(-10, 3), lft=90,
          ra=(-arm, 10), rf=(-arm + 90, 10), la=(arm, 10), lf=(arm + 90, 10))
    return [(0, A), (T / 2, M(A)), (T, A)]


TORSO = ('pel', 'mid', 'ch', 'head')
# chiave: nome, voce, spiegazione, dal profilo, animazione
EX = {}


def ex(k, name, tts, cue, prof, kf, view=25, anchor='pel', lev=None, props=(), lift=0.0, gj=None, mat=False, roll=0):
    EX[k] = dict(k=k, name=name, tts=tts, cue=cue, prof=prof, kf=kf, T=kf[-1][0], view=view, anchor=anchor,
                 lev=lev, props=props, lift=lift, gj=gj, mat=mat, roll=roll)


def rollJ(J, r):
    c, s = math.cos(math.radians(r)), math.sin(math.radians(r))
    return {k: np.array([v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c]) for k, v in J.items()}


ex('gm', 'Gatto-mucca', 'Il gatto e la mucca', 'A quattro zampe. Schiena in su come un gatto, poi in giù. Lento, col respiro.', 1,
   [(0, QD), (1.5, CAT), (3, QD), (4.5, COW), (6, QD)], lev=('wr', 'kn'), anchor='rkn', mat=True)
ex('cl', 'Flessioni del collo', 'Flessioni del collo',
   'A pancia in giù sul letto, testa fuori dal bordo. Lascia scendere la testa, poi rialzala piano fino in linea con la schiena.', 1,
   [(0, NKD), (1.2, NKU), (1.8, NKU), (3, NKD)], view=20, lift=0.45, props=(('bed',),),
   gj=('pel', 'mid', 'ch', 'rkn', 'lkn', 'ran', 'lan'))
ex('asc', "Rotazioni con l'asciugamano", "Rotazioni con l'asciugamano",
   'Asciugamano teso, presa larga, braccia dritte. Da davanti alle gambe, sopra la testa, fino dietro la schiena. Se non passa, allarga la presa.', 1,
   [(0, AF), (1.5, AU), (3, AB), (4.5, AU), (6, AF)], view=55, props=(('towel',),))
ex('ang', 'Angeli al muro', 'Angeli al muro',
   'Schiena al muro, braccia in alto. Falle scorrere su e giù tenendo polsi e gomiti appoggiati al muro.', 1,
   [(0, AW), (1.8, AT), (2.2, AT), (4, AW)], view=90, anchor='ran', props=(('wallbg',),))
ex('psc', 'Push-up scapolari', 'Spinte scapolari',
   'Braccia tese come per una flessione. Fai scendere il petto tra le braccia, poi spingi via il pavimento. Gomiti sempre tesi.', 1,
   [(0, PSU), (1, PSD), (2, PSU)], lev=('wr', 'to'), anchor='rto', mat=True)
ex('at', 'Alzate a T', 'Alzate con le braccia aperte', 'A pancia in giù, braccia aperte a T. Alzale stringendo le scapole, poi scendi piano.', 1,
   [(0, TD), (1, TU), (1.8, TU), (3, TD)], view=60, mat=True)
ex('bd', 'Bird dog', 'Berd dog',
   'A quattro zampe. Allunga braccio e gamba opposti, tieni 2 secondi, torna e cambia lato. Pancia stretta, schiena ferma.', 1,
   [(0, QD), (1.2, BDA), (2.8, BDA), (4, QD), (5.2, M(BDA)), (6.8, M(BDA)), (8, QD)], lev=('wr', 'kn'), mat=True)
ex('sq', 'Squat', 'Squat', 'Piedi larghi come le spalle. Scendi piano finché la coscia è parallela al pavimento, talloni appoggiati. Fallo completo e controllato: mezzi squat veloci servono poco.', 1,
   [(0, SQU), (1.2, SQD), (1.6, SQD), (3, SQU)], anchor='ran')
ex('sqh', 'Squat lento a metà', 'Squat lento a metà', 'Scendi solo a metà, piano. Serve a scaldare le ginocchia.', 1,
   [(0, SQU), (1.2, SQH), (1.5, SQH), (3, SQU)], anchor='ran')
ex('sqm', 'Squat al muro', 'Squat al muro', 'Schiena al muro, cosce parallele al pavimento, come seduto su una sedia. Resta fermo e respira.', 1,
   [(0, WAL), (2, WAL2), (4, WAL)], anchor='ran', props=(('wall', 'pel', -0.13),))
ex('tal', 'Alzate sui talloni', 'Alzate sui talloni', 'In piedi, sali sulle punte e scendi piano. Tieniti a una sedia se serve.', 1,
   [(0, ST), (0.9, TOE), (1.4, TOE), (2.5, ST)], anchor='rto')
ex('fl', 'Flessioni', 'Flessioni',
   'Mani sotto le spalle, poco più larghe. Gomiti a 45° dal corpo, spalle lontane dalle orecchie. Corpo dritto dalla testa ai talloni: scendi piano, risali spingendo il pavimento. Troppo dure? Ginocchia a terra.', 1,
   [(0, PLK), (1.1, PLD), (1.4, PLD), (2.6, PLK)], lev=('wr', 'to'), anchor='rto', mat=True)
ex('mc', 'Mountain climber', 'Maunten claimer', 'In posizione di flessione, mani ferme a terra. Porta le ginocchia al petto, una alla volta, veloce.', 1,
   [(0, MCA), (0.45, M(MCA)), (0.9, MCA)], lev=('wr', 'to'), anchor='rwr', mat=True)
ex('ag', 'Alzate delle gambe', 'Alzate delle gambe',
   'Sdraiato a pancia in su. Sali con le gambe tese senza staccare la schiena da terra, poi scendi piano. Più facile: ginocchia piegate.', 1,
   [(0, AGD), (1.5, AGU), (2, AGU), (3.5, AGD)], mat=True, gj=TORSO)
ex('hh', 'Hollow hold (barchetta)', 'Barchetta. Tieni duro.',
   'Schiena incollata al pavimento, braccia e gambe tese sollevate. Tieni duro. Più facile: ginocchia piegate.', 1,
   [(0, HH1), (1.5, HH2), (3, HH1)], mat=True, gj=('pel', 'mid'))
ex('gdx', 'Gamba dritta, destra', 'Gamba dritta, destra',
   "Sdraiato, gamba sinistra piegata. Stringi la coscia destra e alzala dritta fino all'altezza dell'altro ginocchio. Tieni 3 secondi, scendi piano.", 1,
   [(0, GDR), (1, GDU), (4, GDU), (5.5, GDR)], mat=True, gj=TORSO)
ex('gsx', 'Gamba dritta, sinistra', 'Gamba dritta, sinistra',
   "Sdraiato, gamba destra piegata. Stringi la coscia sinistra e alzala dritta fino all'altezza dell'altro ginocchio. Tieni 3 secondi, scendi piano.", 1,
   [(0, M(GDR)), (1, M(GDU)), (4, M(GDU)), (5.5, M(GDR))], view=-25, mat=True, gj=TORSO)
ex('spr', 'Scatto sul posto', 'Scatto! Vai al massimo!', "Corri sul posto più veloce che puoi, ginocchia alte. Le prime volte all'80%.", 1,
   run(85, -5, 45, 0.55, 10))
ex('cam', 'Camminata svelta', 'Camminata svelta', 'Fuori o sulle scale: in salita è meglio. Passo svelto, ma riesci ancora a parlare.', 1,
   run(32, -18, 25, 1.1, 3))
ex('tfl', 'Test: flessioni', 'Test flessioni. Conta quante ne fai in un minuto.', 'Quante flessioni fai in 1 minuto? Scrivi il numero.', 1,
   EX['fl']['kf'], lev=('wr', 'to'), anchor='rto', mat=True)
ex('tsq', 'Test: squat', 'Test squat. Conta quanti ne fai in un minuto.', 'Quanti squat fai in 1 minuto? Scrivi il numero.', 1,
   EX['sq']['kf'], anchor='ran')
ex('cs', 'Corsa leggera sul posto', 'Corsa leggera sul posto', 'Ritmo tranquillo, per scaldare il fiato.', 0, run(40, -30, 25, 0.9))
ex('sk', 'Skip basso', 'Skip basso', 'Corsa sul posto con passi piccoli e rapidi.', 0, run(22, -25, 18, 0.45))
ex('cw', 'Camminata sul posto', 'Camminata sul posto', 'Passo tranquillo, respira con calma.', 0, run(30, -15, 15, 1.3, 2))
ex('rec', 'Recupero camminando', 'Recupero. Cammina e respira.', 'Cammina sul posto e respira a fondo. Recupera bene prima del prossimo scatto.', 0,
   run(30, -15, 15, 1.3, 2))
ex('qdx', 'Allungamento coscia, destra', 'Allungamento coscia destra',
   'In piedi, porta il tallone destro al sedere. Ginocchia vicine, tieniti a una sedia.', 0, [(0, QR), (2, QR2), (4, QR)], anchor='lan')
ex('qsx', 'Allungamento coscia, sinistra', 'Allungamento coscia sinistra',
   'In piedi, porta il tallone sinistro al sedere. Ginocchia vicine, tieniti a una sedia.', 0,
   [(0, M(QR)), (2, M(QR2)), (4, M(QR))], view=-25, anchor='ran')
ex('f4dx', 'Allungamento gluteo, destro', 'Allungamento gluteo destro',
   'Sdraiato, caviglia destra sul ginocchio sinistro. Tira la gamba sinistra verso il petto.', 0,
   [(0, F4), (3, F42), (6, F4)], view=50, mat=True, gj=TORSO)
ex('f4sx', 'Allungamento gluteo, sinistro', 'Allungamento gluteo sinistro',
   'Sdraiato, caviglia sinistra sul ginocchio destro. Tira la gamba destra verso il petto.', 0,
   [(0, M(F4)), (3, M(F42)), (6, M(F4))], view=-50, mat=True, gj=TORSO)
ex('pedx', 'Allungamento petto, destro', 'Allungamento petto destro',
   "Avambraccio destro al muro, gomito all'altezza della spalla. Gira piano il busto dall'altra parte.", 0,
   [(0, PER), (3, PER2), (6, PER)], props=(('wall', 'rel', -0.07),))
ex('pesx', 'Allungamento petto, sinistro', 'Allungamento petto sinistro',
   "Avambraccio sinistro al muro, gomito all'altezza della spalla. Gira piano il busto dall'altra parte.", 0,
   [(0, M(PER)), (3, M(PER2)), (6, M(PER))], view=-25, props=(('wall', 'lel', -0.07),))
ex('pdx', 'Allungamento polpaccio, destro', 'Allungamento polpaccio destro',
   'Mani al muro, gamba destra dietro dritta, tallone a terra.', 0, [(0, PDR), (3, PDR2), (6, PDR)],
   anchor='lan', props=(('wall', 'rwr', 0.06),))
ex('psx', 'Allungamento polpaccio, sinistro', 'Allungamento polpaccio sinistro',
   'Mani al muro, gamba sinistra dietro dritta, tallone a terra.', 0, [(0, M(PDR)), (3, M(PDR2)), (6, M(PDR))],
   view=-25, anchor='ran', props=(('wall', 'lwr', 0.06),))
ex('bam', 'Posizione del bambino', 'Posizione del bambino', 'In ginocchio, siediti sui talloni, braccia avanti a terra. Respira.', 0,
   [(0, BAM), (3, BAM2), (6, BAM)], mat=True)
ex('gp', 'Ginocchia al petto', 'Ginocchia al petto', 'Sdraiato, abbraccia le ginocchia e dondola piano.', 0,
   [(0, GP1), (1.5, GP2), (3, GP1)], mat=True, gj=TORSO)
ex('res', 'Respirazione lenta', 'Respirazione lenta. Inspira dal naso, espira dalla bocca.',
   'Inspira dal naso per 4 secondi, espira dalla bocca per 6.', 0, [(0, RE1), (4, RE2), (10, RE1)], view=60)

# ---------------- esercizi nuovi (dicembre 2026) ----------------
# dal profilo (6-12 dicembre)
EL1 = P(tl=100, tu=108, hd=135, rt=(-4, 4), rs=(-4, 4), rft=90, lt=(32, 4), ls=(-6, 4), lft=110, a=(48, 10), f=(48, 10))
EL2 = M(EL1)
BU_U = P(tl=8, tu=10, hd=8, rt=(36, 4), rs=(-12, 4), rft=90, lt=(-48, 4), ls=(-63, 4), lft=-150, a=(10, 14), f=(30, 14))
BU_D = P(tl=14, tu=16, hd=12, rt=(78, 4), rs=(-14, 4), rft=90, lt=(-21, 4), ls=(-116, 4), lft=-150, a=(10, 14), f=(30, 14))
SUPL = dict(tl=-90, tu=-90, hd=-88, a=(80, 10), f=(86, 10))
QS1 = P(**SUPL, t=(90, 4), s=(90, 4), ft=175)
QS2 = P(**SUPL, lt=(90, 4), ls=(90, 4), lft=175, rt=(89, 4), rs=(95, 4), rft=200)
SED = dict(tl=-4, tu=-2, hd=0, a=(28, 10), f=(70, 10))
LE1 = P(**SED, t=(90, 6), s=(0, 6), ft=90)
LE2 = P(**SED, lt=(90, 6), ls=(0, 6), lft=90, rt=(92, 6), rs=(90, 6), rft=175)
SJD = P(tl=36, tu=40, hd=28, t=(82, 8), s=(-24, 8), a=(-30, 10), f=(-10, 10))
SJU = P(tl=-2, tu=-2, hd=0, t=(-2, 6), s=(-4, 6), ft=10, a=(170, 14), f=(175, 14), jy=0.28)
PLA = P(tl=88, tu=88, hd=92, t=(-92, 4), s=(-92, 4), ft=0, a=(0, 14), f=(90, 10))
PLA2 = P(tl=86, tu=88, hd=94, t=(-94, 4), s=(-94, 4), ft=0, a=(0, 14), f=(90, 10))
BCR = P(tl=60, tu=70, hd=60, t=(120, 6), s=(-15, 6), ft=90, a=(0, 12), f=(0, 12))
JJ1 = P(a=(0, 10), f=(0, 10), t=(0, 3), s=(0, 3))
JJ2 = P(a=(0, 160), f=(0, 172), t=(0, 16), s=(0, 16), jy=0.05)
PRF = dict(lt=(-90, 4), ls=(-90, 4), lft=-90, rt=(-90, 4), rs=(-90, 4), rft=-90)
CB1 = P(tl=90, tu=88, hd=96, **PRF, a=(-110, 40), f=(50, 30))
CB2 = P(tl=90, tu=40, hd=60, **PRF, a=(-40, 14), f=(70, 14))
NG1 = P(**{k: v for k, v in SUPL.items() if k not in 'af'}, lt=(90, 4), ls=(90, 4), lft=175, rt=(178, 4), rs=(96, 4), rft=180, ra=(128, 12), rf=(135, 12), la=(128, 12), lf=(135, 12))
NG2 = P(**{k: v for k, v in SUPL.items() if k not in 'af'}, lt=(90, 4), ls=(90, 4), lft=175, rt=(176, 4), rs=(168, 4), rft=255, ra=(128, 12), rf=(135, 12), la=(128, 12), lf=(135, 12))
HE1 = P(tl=90, tu=90, hd=100, **PRF, a=(-92, 10), f=(-92, 10))
HE2 = P(tl=90, tu=90, hd=100, **{**PRF, 'rt': (-112, 4), 'rs': (-112, 4), 'rft': -112}, a=(-92, 10), f=(-92, 10))
# dal web
PO1 = P(**SUPL, t=(138, 4), s=(32, 4), ft=90)
PO2 = P(tl=-118, tu=-104, hd=-90, a=(76, 10), f=(84, 10), t=(102, 4), s=(14, 4), ft=90)
SP1 = P(ra=(0, 90), rf=(90, 4), la=(0, 8), lf=(0, 8))
SP2 = P(ra=(0, 90), rf=(90, 4), la=(0, 176), lf=(0, 178))
SPR1 = P(tl=90, tu=90, hd=96, **PRF, a=(92, 10), f=(92, 10))
SPR2 = P(tl=90, tu=78, hd=82, **{**PRF, 'rt': (-104, 4), 'rs': (-104, 4), 'lt': (-104, 4), 'ls': (-104, 4)}, a=(106, 10), f=(106, 10))
DB1 = P(**{**SUPL, 'a': (180, 12), 'f': (180, 12)}, t=(178, 4), s=(92, 4), ft=180)
DB2 = P(**{**SUPL, 'a': (180, 12), 'f': (180, 12)}, rt=(178, 4), rs=(92, 4), rft=180, lt=(100, 4), ls=(100, 4), lft=180,
        ra=(255, 12), rf=(255, 12))
CL1 = P(tl=0, tu=0, hd=0, t=(60, 3), s=(-60, 3), ft=30, ra=(178, 12), rf=(178, 12), la=(0, 14), lf=(0, 14))
CL2 = P(tl=0, tu=0, hd=0, rt=(60, 3), rs=(-60, 3), rft=30, lt=(58, 42), ls=(-60, 12), lft=30, ra=(178, 12), rf=(178, 12), la=(0, 14), lf=(0, 14))
WP1 = P(tl=24, tu=24, hd=22, t=(-24, 4), s=(-24, 4), ft=80, a=(90, 12), f=(90, 12))
WP2 = P(tl=30, tu=30, hd=28, t=(-30, 4), s=(-30, 4), ft=80, a=(70, 44), f=(110, 22))
LU = P(tl=4, tu=6, hd=4, lt=(82, 4), ls=(-8, 4), lft=90, rt=(-24, 4), rs=(-98, 4), rft=8, a=(4, 12), f=(10, 12))
CH1 = P(tl=22, tu=26, hd=14, t=(90, 6), s=(-6, 6), ft=90, a=(40, 12), f=(70, 12))
CH2 = P(tl=0, tu=0, hd=0, t=(0, 4), s=(0, 4), ft=90, a=(6, 12), f=(10, 12))

LG = ('rto', 'lto', 'ran', 'lan')
ex('cel', "Camminata dell'elefante", "Camminata dell'elefante",
   'Piegati in avanti con le mani su una sedia. Piega un ginocchio e stendi l’altra gamba, poi cambia. Lento, senti dietro le cosce.', 1,
   [(0, EL1), (1.5, EL2), (3, EL1)], gj=LG, props=(('chair', 'rwr', 0.0, 0),))
ex('bdx', 'Squat bulgaro, destra', 'Squat bulgaro, gamba destra',
   'Piede sinistro dietro su una sedia. Scendi piano finché il ginocchio dietro quasi tocca terra, poi risali.', 1,
   [(0, BU_U), (1.5, BU_D), (1.8, BU_D), (3, BU_U)], anchor='ran', gj=('rto', 'ran'), props=(('chair', 'lto', -0.05, -1),))
ex('bsx', 'Squat bulgaro, sinistra', 'Squat bulgaro, gamba sinistra',
   'Piede destro dietro su una sedia. Scendi piano finché il ginocchio dietro quasi tocca terra, poi risali.', 1,
   [(0, M(BU_U)), (1.5, M(BU_D)), (1.8, M(BU_D)), (3, M(BU_U))], view=-25, anchor='lan', gj=('lto', 'lan'), props=(('chair', 'rto', -0.05, -1),))
ex('adx', 'Schiaccia l’asciugamano, destra', 'Schiaccia l’asciugamano, gamba destra',
   'Sdraiato, asciugamano arrotolato sotto il ginocchio destro. Punta del piede verso di te e schiaccia: il tallone si alza. Tieni 5 secondi.', 1,
   [(0, QS1), (1, QS2), (6, QS2), (7, QS1)], mat=True, gj=TORSO, props=(('roll', 'rkn'),))
ex('asx', 'Schiaccia l’asciugamano, sinistra', 'Schiaccia l’asciugamano, gamba sinistra',
   'Sdraiato, asciugamano arrotolato sotto il ginocchio sinistro. Punta del piede verso di te e schiaccia: il tallone si alza. Tieni 5 secondi.', 1,
   [(0, M(QS1)), (1, M(QS2)), (6, M(QS2)), (7, M(QS1))], view=-25, mat=True, gj=TORSO, props=(('roll', 'lkn'),))
ex('edx', 'Gamba tesa da seduto, destra', 'Gamba tesa da seduto, destra',
   'Seduto su una sedia. Distendi la gamba destra, punta del piede verso di te, stringi la coscia. Scendi contando fino a tre.', 1,
   [(0, LE1), (1.2, LE2), (2.5, LE2), (4.5, LE1)], gj=('lto', 'lan'), props=(('chair', 'pel', -0.04, -1),))
ex('esx', 'Gamba tesa da seduto, sinistra', 'Gamba tesa da seduto, sinistra',
   'Seduto su una sedia. Distendi la gamba sinistra, punta del piede verso di te, stringi la coscia. Scendi contando fino a tre.', 1,
   [(0, LE1), (1.2, M(LE2)), (2.5, M(LE2)), (4.5, LE1)], view=-25, gj=('rto', 'ran'), props=(('chair', 'pel', -0.04, -1),))
ex('sj', 'Squat con salto', 'Squat con salto',
   'Scendi in squat, salta più in alto che puoi e atterra morbido sulle punte, ginocchia piegate, senza rumore.', 1,
   [(0, SJD), (0.5, SJU), (0.75, SJU), (1.2, SJD), (1.8, SJD)], anchor='ran', gj=LG)
ex('plk', 'Plank', 'Plank', 'Sugli avambracci, gomiti sotto le spalle. Corpo dritto come una tavola, pancia stretta. Più facile: ginocchia a terra.', 1,
   [(0, PLA), (2, PLA2), (4, PLA)], lev=('el', 'to'), anchor='rel', mat=True)
ex('bur', 'Burpee', 'Burpi',
   'Accovacciati, mani a terra, porta i piedi indietro. Riportali sotto e salta con le braccia al cielo. Più facile: un piede alla volta, senza salto.', 1,
   [(0, CH2), (0.6, BCR), (1.2, PLK), (1.8, BCR), (2.3, SJU), (2.6, CH2), (3.2, CH2)], gj=LG + ('rwr', 'lwr'), mat=True)
ex('jj', 'Jumping jack', 'Giamping giac', 'Salta aprendo gambe e braccia insieme, poi richiudi. Ritmo continuo.', 1,
   [(0, JJ1), (0.35, JJ2), (0.7, JJ1)], view=90, gj=LG)
ex('cob', 'Spinta in su a pancia in giù', 'Spinta in su a pancia in giù',
   'A pancia in giù, mani sotto le spalle. Spingi su il petto, il bacino resta a terra. Sali solo fin dove non fa male.', 1,
   [(0, CB1), (1.5, CB2), (2.5, CB2), (4, CB1)], mat=True, gj=('pel', 'rkn', 'lkn', 'rto', 'lto'))
ex('ndx', 'Scorrimento del nervo, destra', 'Scorrimento del nervo, gamba destra',
   'Sdraiato, tieni la coscia destra in verticale con le mani. Distendi il ginocchio e porta la punta verso di te, poi ripiega. Solo fino alla tensione.', 1,
   [(0, NG1), (1.5, NG2), (3, NG1)], mat=True, gj=TORSO)
ex('nsx', 'Scorrimento del nervo, sinistra', 'Scorrimento del nervo, gamba sinistra',
   'Sdraiato, tieni la coscia sinistra in verticale con le mani. Distendi il ginocchio e porta la punta verso di te, poi ripiega. Solo fino alla tensione.', 1,
   [(0, M(NG1)), (1.5, M(NG2)), (3, M(NG1))], view=-25, mat=True, gj=TORSO)
ex('hdx', 'Gamba in su da prono, destra', 'Gamba in su a pancia in giù, destra',
   'A pancia in giù. Alza la gamba destra tesa più in alto che puoi, senza girare il bacino. Scendi piano.', 1,
   [(0, HE1), (1, HE2), (2, HE2), (3, HE1)], mat=True, gj=('pel', 'mid', 'ch'))
ex('hsx', 'Gamba in su da prono, sinistra', 'Gamba in su a pancia in giù, sinistra',
   'A pancia in giù. Alza la gamba sinistra tesa più in alto che puoi, senza girare il bacino. Scendi piano.', 1,
   [(0, M(HE1)), (1, M(HE2)), (2, M(HE2)), (3, M(HE1))], view=-25, mat=True, gj=('pel', 'mid', 'ch'))
# dal web
ex('pon', 'Ponte per i glutei', 'Ponte per i glutei',
   'Sdraiato, ginocchia piegate, piedi a terra. Stringi i glutei e alza il bacino fino a fare una linea spalle-ginocchia. Tieni 3 secondi, scendi piano.', 2,
   [(0, PO1), (1.2, PO2), (2.5, PO2), (3.8, PO1)], mat=True, lev=('ch', 'an'))
ex('pldx', 'Plank laterale, destra', 'Plank laterale, lato destro',
   'Sul fianco destro, appoggiato all’avambraccio. Alza il bacino: corpo dritto. Più facile: ginocchia piegate a terra.', 2,
   [(0, SP1), (1.5, SP2), (3.5, SP2), (5, SP1)], view=90, roll=75, mat=True)
ex('plsx', 'Plank laterale, sinistra', 'Plank laterale, lato sinistro',
   'Sul fianco sinistro, appoggiato all’avambraccio. Alza il bacino: corpo dritto. Più facile: ginocchia piegate a terra.', 2,
   [(0, M(SP1)), (1.5, M(SP2)), (3.5, M(SP2)), (5, M(SP1))], view=-90, roll=-75, mat=True)
ex('sup', 'Superman', 'Superman',
   'A pancia in giù, braccia avanti. Alza insieme braccia, petto e gambe di poco. Tieni 2 secondi e scendi.', 2,
   [(0, SPR1), (1, SPR2), (2.5, SPR2), (3.5, SPR1)], mat=True, gj=('pel', 'mid'))
ex('db', 'Dead bug (scarafaggio)', 'Scarafaggio',
   'Sdraiato, braccia al soffitto, ginocchia piegate in alto. Allunga braccio e gamba opposti senza staccare la schiena. Torna e cambia.', 2,
   [(0, DB1), (1.2, DB2), (2.4, DB1), (3.6, M(DB2)), (4.8, DB1)], mat=True, gj=TORSO)
ex('cldx', 'Conchiglia, destra', 'Conchiglia, gamba destra',
   'Sdraiato sul fianco sinistro, ginocchia piegate, piedi uniti. Apri il ginocchio destro come una conchiglia, tieni 2 secondi, chiudi.', 2,
   [(0, M(CL1)), (1, M(CL2)), (2.5, M(CL2)), (3.5, M(CL1))], view=-60, roll=-90, mat=True)
ex('clsx', 'Conchiglia, sinistra', 'Conchiglia, gamba sinistra',
   'Sdraiato sul fianco destro, ginocchia piegate, piedi uniti. Apri il ginocchio sinistro come una conchiglia, tieni 2 secondi, chiudi.', 2,
   [(0, CL1), (1, CL2), (2.5, CL2), (3.5, CL1)], view=60, roll=90, mat=True)
ex('fm', 'Flessioni al muro', 'Flessioni al muro',
   'Mani al muro all’altezza delle spalle, corpo dritto. Piega i gomiti e avvicina il petto al muro, poi spingi via.', 2,
   [(0, WP1), (1.2, WP2), (1.5, WP2), (2.7, WP1)], anchor='ran', props=(('wall', 'rwr', 0.06),))
ex('aff', 'Affondi indietro', 'Affondi indietro',
   'Fai un passo indietro e scendi finché il ginocchio dietro quasi tocca terra. Torna su e cambia gamba.', 2,
   [(0, CH2), (1.2, LU), (1.6, LU), (2.8, CH2), (4, M(LU)), (4.4, M(LU)), (5.6, CH2)], gj=LG)
ex('sed', 'Alzati dalla sedia', 'Alzati dalla sedia',
   'Seduto sul bordo della sedia, piedi a terra. Alzati senza usare le mani, poi risiediti piano.', 2,
   [(0, CH1), (1.2, CH2), (1.6, CH2), (2.8, CH1), (3.2, CH1)], anchor='ran', gj=LG, props=(('chair', 'pel', -0.06, -1),))
ex('ga', 'Ginocchia alte', 'Ginocchia alte', 'Corsa sul posto portando le ginocchia all’altezza dei fianchi. Braccia attive.', 2,
   run(80, -10, 35, 0.7, 4))

# dai profili corposostenibile e dr.godric (15 dicembre 2026)
GG1 = P(a=(0, 100), f=(180, -40))
GG2 = P(tl=8, tu=24, hd=16, rt=(100, -12), rs=(-10, -6), rft=90, ra=(0, 100), rf=(180, -40), la=(70, -35), lf=(150, -55))
SC1 = P(tl=24, tu=24, hd=22, lt=(-24, 4), ls=(-24, 4), lft=80, rt=(62, 4), rs=(-40, 4), rft=60, a=(90, 12), f=(90, 12))
KT1 = P(tl=-30, tu=-26, hd=-12, a=(-24, 16), f=(-24, 16), t=(72, 4), s=(58, 4), ft=150)
KT2 = P(tl=-14, tu=-6, hd=0, a=(-24, 16), f=(-24, 16), t=(128, 4), s=(22, 4), ft=100)
CK = P(rt=(0, 55), rs=(0, 55), rft=90, la=(0, 55), lf=(0, 60), ra=(0, 25), rf=(0, 25))
VO1 = P(tl=-42, tu=-38, hd=-22, a=(-38, 22), f=(-38, 22), t=(108, 5), s=(108, 5), ft=190)
VO2 = P(tl=-42, tu=-38, hd=-22, a=(-38, 22), f=(-38, 22), t=(108, 36), s=(108, 36), ft=190)
CS_ = lambda c: ('corposostenibile', c)
ex('gg', 'Gomito al ginocchio in piedi', 'Gomito al ginocchio',
   'In piedi, mani dietro la testa. Alza un ginocchio e portaci incontro il gomito opposto, stringendo la pancia. Torna e cambia lato. Ritmo svelto.', 3,
   [(0, GG1), (0.5, GG2), (1.0, GG1), (1.5, M(GG2)), (2.0, GG1)], view=35, gj=LG)
ex('scm', 'Scalatore al muro', 'Scalatore al muro',
   'Mani al muro, corpo inclinato e dritto. Porta le ginocchia verso il petto una alla volta, veloce, come se corressi. Più facile: più lento.', 3,
   [(0, SC1), (0.5, M(SC1)), (1.0, SC1)], gj=LG, props=(('wall', 'rwr', 0.06),))
ex('gsd', 'Ginocchia al petto da seduto', 'Ginocchia al petto da seduto',
   'Seduto sul bordo della sedia, mani ai lati. Busto un po’ indietro: distendi le gambe in avanti, poi riporta le ginocchia al petto.', 3,
   [(0, KT1), (1.0, KT2), (1.3, KT2), (2.3, KT1)], gj=('pel',), lift=0.32, props=(('chair', 'pel', -0.04, -1),))
ex('cal', 'Calcio laterale in piedi', 'Calcio laterale',
   'In piedi, pancia stretta. Alza la gamba tesa di lato, poi riportala giù. Cambia lato. Se serve, tieniti al muro.', 3,
   [(0, ST), (0.6, CK), (1.2, ST), (1.8, M(CK)), (2.4, ST)], view=90, gj=LG)
ex('gad', 'Apri e chiudi le gambe da seduto', 'Apri e chiudi le gambe',
   'Seduto a terra, mani dietro, busto indietro. Gambe sollevate: aprile e chiudile senza toccare terra. Più facile: ginocchia piegate.', 4,
   [(0, VO1), (0.7, VO2), (1.0, VO2), (1.7, VO1), (2.0, VO1)], view=55, lev=('wr', 'pel'), mat=True, gj=('pel', 'rwr', 'lwr'))
# dal profilo lokramfitness (15 dicembre 2026)
KP1 = P(tl=70, tu=70, hd=74, t=(-70, 4), s=(-100, 4), ft=-160, a=(0, 14), f=(0, 14))
KP2 = P(tl=72, tu=72, hd=76, t=(-72, 4), s=(-100, 4), ft=-160, a=(-60, 32), f=(30, 22))
PK1 = P(tl=135, tu=135, hd=140, t=(-30, 4), s=(-30, 4), ft=60, a=(45, 10), f=(45, 10))
PK2 = P(tl=150, tu=150, hd=160, t=(-25, 4), s=(-25, 4), ft=60, a=(-5, 35), f=(45, 15))
ex('fg', 'Flessioni sulle ginocchia', 'Flessioni sulle ginocchia',
   'Ginocchia a terra, mani poco più larghe delle spalle. Corpo dritto dalle ginocchia alla testa: scendi col petto, poi spingi su.', 5,
   [(0, KP1), (1.1, KP2), (1.4, KP2), (2.6, KP1)], lev=('wr', 'kn'), anchor='rkn', mat=True)
ex('fp', 'Flessioni a piramide', 'Flessioni a piramide',
   'Mani e piedi a terra, bacino in alto: il corpo fa una V rovesciata. Piega i gomiti e porta la testa verso terra, poi spingi su.', 5,
   [(0, PK1), (1.2, PK2), (1.5, PK2), (2.7, PK1)], lev=('wr', 'to'), anchor='rto', mat=True)

# lettura completa dei 3 profili (15 dicembre 2026, 4153 post)
HB = dict(a=(0, 100), f=(180, -40))                       # mani dietro la testa
CLS1 = P(**HB)
CLS2 = P(tl=4, tu=8, hd=4, rt=(120, 52), rs=(-6, 14), rft=90, ra=(0, 28), rf=(150, -58), la=(0, 100), lf=(180, -40))
BSG1 = P(a=(180, 30), f=(180, 30))
BSG2 = P(tl=8, tu=16, hd=12, rt=(104, 4), rs=(8, 4), rft=90, a=(22, 14), f=(50, 4))
KNE = dict(t=(0, 6), s=(-90, 6), ft=-90)                  # in ginocchio, busto dritto
TTG1 = P(**KNE, **HB)
TTG2 = P(**KNE, tl=-10, tu=-16, hd=-8, ra=(-28, 22), rf=(-30, 14), la=(0, 100), lf=(180, -40))
SUC = dict(tl=-90, tu=-62, hd=-48, a=(-120, 62), f=(-60, -70))   # supino, spalle staccate, mani dietro la testa
CBI1 = P(**SUC, rt=(205, 4), rs=(70, 4), rft=150, lt=(118, 4), ls=(118, 4), lft=205)
TRS = dict(tl=-42, tu=-36, hd=-20, t=(132, 6), s=(22, 6), ft=90)
TRU1 = P(**TRS, ra=(112, 34), rf=(96, 34), la=(112, -30), lf=(96, -30))
SSD1 = P(rt=(84, 4), rs=(-4, 4), rft=90, lt=(0, 3), ls=(0, 3), lft=90, a=(20, 14), f=(60, 14))
SSD2 = P(rt=(0, 3), rs=(0, 3), rft=90, lt=(92, 4), ls=(-2, 4), lft=90, a=(178, 26), f=(178, 26))
GRC = dict(tl=-64, tu=-60, hd=-40, a=(-14, 14), f=(-14, 14), t=(96, 6), s=(4, 6), ft=90)
GTP1 = P(**GRC)
GTP2 = P(**{**GRC, 'tl': -52, 'tu': -46, 'hd': -30}, rt=(150, 4), rs=(150, 4), rft=176, lt=(98, 6), ls=(4, 6), lft=90,
         ra=(-16, 14), rf=(-16, 14), la=(128, -26), lf=(140, -30))
SF1 = P(tl=-90, tu=-74, hd=-60, a=(96, 10), f=(96, 10), rt=(128, 4), rs=(128, 4), rft=205, lt=(104, 4), ls=(104, 4), lft=190)
ex('sfb', 'Sforbiciate', 'Sforbiciate',
   'Sdraiato, mani sotto i glutei, spalle un po’ staccate. Gambe tese sollevate: alzale e abbassale alternate, piccole e veloci. Schiena bassa a terra.', 6,
   [(0, SF1), (0.45, M(SF1)), (0.9, SF1)], mat=True, gj=('pel', 'mid'))
ex('cls', 'Crunch laterale in piedi', 'Crunch laterale in piedi',
   'In piedi, mani dietro la testa. Alza il ginocchio di lato e portaci incontro il gomito dello stesso lato, piegando il fianco. Torna e cambia lato.', 6,
   [(0, CLS1), (0.6, CLS2), (1.2, CLS1), (1.8, M(CLS2)), (2.4, CLS1)], view=90, gj=LG)
ex('bsg', 'Battito sotto la gamba', 'Battito sotto la gamba',
   'In piedi, braccia in alto. Alza un ginocchio e batti le mani sotto la coscia, poi torna con le braccia in alto. Cambia gamba. Ritmo svelto.', 6,
   [(0, BSG1), (0.6, BSG2), (1.2, BSG1), (1.8, M(BSG2)), (2.4, BSG1)], view=35, gj=LG)
ex('ttg', 'Torsione in ginocchio', 'Torsione in ginocchio',
   'In ginocchio, busto dritto, mani dietro la testa. Ruota il busto e tocca il tallone con la mano dello stesso lato. Torna su e cambia lato.', 6,
   [(0, TTG1), (0.8, TTG2), (1.6, TTG1), (2.4, M(TTG2)), (3.2, TTG1)], view=40, anchor='rkn', mat=True,
   gj=('rkn', 'lkn', 'rto', 'lto'))
ex('cbi', 'Crunch bicicletta', 'Crunch bicicletta',
   'Sdraiato, mani dietro la testa, spalle staccate. Porta un ginocchio al petto e il gomito opposto incontro, l’altra gamba si allunga. Cambia, come pedalare.', 6,
   [(0, CBI1), (0.7, M(CBI1)), (1.4, CBI1)], mat=True, gj=('pel', 'mid'))
ex('tru', 'Torsione russa', 'Torsione russa',
   'Seduto, busto indietro, piedi a terra. Mani unite: portale a destra e a sinistra ruotando il busto. Più difficile: piedi sollevati.', 6,
   [(0, TRU1), (0.7, M(TRU1)), (1.4, TRU1)], view=60, mat=True, gj=('pel', 'rto', 'lto'))
ex('ssd', 'Salita sulla sedia', 'Salita sulla sedia',
   'Un piede sulla sedia, ben ferma contro il muro. Sali spingendo col tallone e porta su l’altro ginocchio, braccia in alto. Scendi piano. Cambia gamba a metà.', 6,
   [(0, SSD1), (0.8, SSD2), (1.1, SSD2), (1.9, SSD1)], anchor='ran', gj=('rto', 'ran'), lift=0.45,
   props=(('chair', 'ran', 0.02, 1),))
ex('gtp', 'Granchio con tocco del piede', 'Granchio con tocco del piede',
   'Seduto, mani a terra dietro, piedi a terra, bacino su. Calcia in alto una gamba e toccane il piede con la mano opposta. Torna e cambia.', 6,
   [(0, GTP1), (0.7, GTP2), (1.4, GTP1), (2.1, M(GTP2)), (2.8, GTP1)], mat=True, lev=('wr', 'an'))

# controllo dei 10 movimenti scartati (15 dicembre 2026)
GB1 = P(a=(172, 14), f=(176, 12))
GB2 = P(tl=12, tu=28, hd=20, rt=(100, 4), rs=(-5, 4), rft=90, a=(12, 16), f=(88, 8))
DK = P(tl=90, tu=90, hd=100, lt=(0, 6), ls=(-90, 6), lft=-90, rt=(-95, 6), rs=(180, 6), rft=-90, a=(0, 10), f=(0, 10))
HAP1 = P(tl=-90, tu=-90, hd=-80, t=(215, 32), s=(180, 30), ft=270, a=(158, 22), f=(165, 26))
HAP2 = P(tl=-90, tu=-90, hd=-80, t=(222, 34), s=(184, 32), ft=270, a=(162, 22), f=(170, 26))
AK1 = P(tl=-8, tu=-14, hd=-10, t=(-8, 6), s=(-90, 6), ft=-90, a=(-30, 14), f=(20, 10))
AK2 = P(tl=-22, tu=-40, hd=-55, t=(-18, 6), s=(-90, 6), ft=-90, a=(-28, 14), f=(-24, 14))
ex('gbg', 'Ginocchio su con braccia giù', 'Ginocchio su con braccia giù',
   'In piedi, braccia tese sopra la testa. Alza un ginocchio e tira giù le braccia verso di lui, stringendo la pancia. Torna su e cambia gamba. Ritmo svelto.', 3,
   [(0, GB1), (0.5, GB2), (1.0, GB1), (1.5, M(GB2)), (2.0, GB1)], view=35, gj=LG)
ex('cqz', 'Calcio indietro a quattro zampe', 'Calcio indietro a quattro zampe',
   'A quattro zampe, mani sotto le spalle. Spingi un piede verso il soffitto, ginocchio piegato, stringendo il gluteo. Schiena ferma. Torna e cambia gamba.', 1,
   [(0, QD), (0.7, DK), (1.1, DK), (1.8, QD), (2.5, M(DK)), (2.9, M(DK)), (3.6, QD)], lev=('wr', 'kn'), mat=True)
ex('bfe', 'Bambino felice', 'Bambino felice',
   'Sdraiato sulla schiena. Ginocchia larghe verso le ascelle, piedi verso il soffitto. Prendi i piedi con le mani e dondola piano.', 0,
   [(0, HAP1), (3, HAP2), (6, HAP1)], mat=True, gj=TORSO)
ex('aig', 'Allungamento in ginocchio all’indietro', 'Allungamento in ginocchio all’indietro',
   'In ginocchio, busto dritto. Spingi il bacino in avanti e porta piano le mani verso i talloni. Solo fin dove è comodo, respira.', 0,
   [(0, AK1), (2.5, AK2), (5.5, AK2), (8, AK1)], mat=True, gj=('rkn', 'lkn', 'rto', 'lto'))

# categoria postura e flessibilità (kivenro.flexibility, 25 dicembre 2026)
AM1 = P(ra=(168, 10), rf=(-10, -45), la=(0, 8), lf=(8, 8))
AM2 = P(tl=-4, tu=-16, hd=-10, ra=(172, 10), rf=(-6, -45), la=(0, 8), lf=(8, 8), t=(-4, 3), s=(-4, 3))
SS1 = P(**SED, t=(90, 22), s=(0, 10), ft=90)
SS2 = P(tl=62, tu=100, hd=128, t=(90, 22), s=(0, 10), ft=90, a=(6, 18), f=(-4, -40))
SS3 = P(tl=68, tu=112, hd=145, t=(90, 22), s=(0, 10), ft=90, a=(2, 18), f=(-8, -40))
CG1 = P(tl=135, tu=135, hd=148, t=(-35, 4), s=(-35, 4), ft=60, a=(45, 8), f=(45, 8))
CG2 = P(tl=140, tu=145, hd=160, t=(-38, 4), s=(-38, 4), ft=80, a=(42, 8), f=(42, 8))
FA1 = P(tl=2, tu=4, hd=6, t=(95, 55), s=(-90, -52), ft=90, a=(28, -6), f=(60, -18))
FA2 = P(tl=28, tu=40, hd=45, t=(95, 58), s=(-90, -55), ft=90, a=(40, -6), f=(70, -18))
PV1 = P(tl=4, tu=8, hd=8, t=(82, 4), s=(98, 4), ft=175, a=(70, 10), f=(80, 10))
PV2 = P(tl=52, tu=72, hd=92, t=(76, 4), s=(104, 4), ft=175, a=(84, 10), f=(90, 10))
PG1 = P(tl=40, tu=60, hd=70, t=(30, 6), s=(-15, 6), a=(10, 8), f=(10, 8))
PG2 = P(tl=118, tu=138, hd=150, t=(55, 6), s=(-30, 6), a=(-38, 8), f=(-88, 8))
PI1 = P(tl=12, tu=14, hd=16, rt=(80, 22), rs=(90, -82), rft=160, lt=(-84, 4), ls=(-90, 4), lft=-90, a=(12, 16), f=(12, 16))
PI2 = P(tl=78, tu=88, hd=96, rt=(80, 22), rs=(90, -82), rft=160, lt=(-84, 4), ls=(-90, 4), lft=-90, a=(92, 10), f=(92, 10))
TS1 = P(**SUPL, t=(90, 4), s=(90, 4), ft=180)
TS2 = P(tl=-90, tu=-90, hd=-88, lt=(90, 4), ls=(90, 4), lft=180, rt=(140, -55), rs=(60, -35), rft=120,
        ra=(0, 88), rf=(0, 88), la=(120, -40), lf=(140, -60))
AL1 = P(tl=20, tu=24, hd=20, rt=(20, 55), rs=(-5, 15), lt=(0, 48), ls=(0, 48), lft=90, a=(30, -10), f=(40, -10))
AL2 = P(tl=30, tu=34, hd=28, rt=(35, 62), rs=(-10, 12), lt=(0, 52), ls=(0, 52), lft=90, a=(35, -10), f=(45, -10))
BI1 = P(ra=(90, -72), rf=(90, -88), la=(40, 8), lf=(110, -75))
BI2 = P(ra=(92, -80), rf=(92, -92), la=(45, 8), lf=(118, -80))
ex('amu', 'Apertura al muro', 'Apertura al muro',
   'Fianco al muro. Mano dietro la testa, gomito alto appoggiato al muro. Spingi piano il petto in fuori e respira. Poi cambia lato.', 0,
   [(0, AM1), (2, AM2), (6, AM2), (8, AM1)], view=70, anchor='ran', props=(('wall', 'rel', 0.0),))
ex('sse', 'Schiena giù sulla sedia', 'Schiena giù sulla sedia',
   'Seduto, piedi larghi. Piegati in avanti, gomiti dentro le ginocchia. Lascia andare testa e spalle, respira lento.', 0,
   [(0, SS1), (2, SS2), (5, SS3), (8, SS2), (9, SS1)], gj=LG, props=(('chair', 'pel', -0.04, -1),))
ex('cag', 'Cane a testa in giù', 'Cane a testa in giù',
   'Da quattro zampe, spingi il bacino in alto. Corpo a V rovesciata, ginocchia un po’ piegate se serve. Talloni verso terra.', 1,
   [(0, QD), (1.5, CG1), (4, CG2), (6, CG1), (7.5, QD)], lev=('wr', 'to'), mat=True, gj=('rwr', 'lwr', 'rto', 'lto'))
ex('fab', 'Farfalla da seduto', 'Farfalla da seduto',
   'Seduto, piante dei piedi unite, ginocchia aperte. Tieni i piedi e piegati piano in avanti con la schiena lunga.', 0,
   [(0, FA1), (3, FA2), (6, FA2), (8, FA1)], view=55, mat=True, gj=('pel',))
ex('pav', 'Piegamento in avanti da seduto', 'Piegamento in avanti da seduto',
   'Seduto, gambe avanti, ginocchia un po’ piegate. Allunga le mani verso i piedi con il petto verso le cosce. Niente molleggi.', 0,
   [(0, PV1), (3, PV2), (6, PV2), (8, PV1)], mat=True, gj=('pel', 'ran', 'lan'))
ex('pag', 'Piegamento in avanti in piedi', 'Piegamento in avanti in piedi',
   'In piedi, ginocchia piegate. Pancia sulle cosce, lascia pendere testa e braccia. Poi distendi piano le gambe, solo un po’.', 0,
   [(0, ST), (1.5, PG1), (3, PG2), (6, PG2), (7.5, PG1), (9, ST)], anchor='ran', gj=LG)
ex('pic', 'Piccione', 'Piccione',
   'Da quattro zampe, porta un ginocchio avanti e la tibia di traverso. Gamba dietro distesa. Scendi piano col busto, poi cambia lato.', 1,
   [(0, PI1), (2, PI2), (6, PI2), (7, PI1), (8, M(PI1)), (10, M(PI2)), (14, M(PI2)), (16, M(PI1))], mat=True, gj=('rkn', 'lkn', 'lto', 'rto'))
ex('tsd', 'Torsione da sdraiato', 'Torsione da sdraiato',
   'Sdraiato. Porta un ginocchio piegato dall’altra parte, braccio opposto aperto a terra. Spalle giù, respira. Poi cambia lato.', 0,
   [(0, TS1), (2, TS2), (6, TS2), (8, TS1), (10, M(TS2)), (14, M(TS2)), (16, TS1)], view=55, mat=True, gj=TORSO)
ex('afl', 'Affondo laterale', 'Affondo laterale',
   'Gambe molto larghe. Piega un ginocchio e scendi di lato, l’altra gamba resta distesa. Piedi a terra. Poi cambia lato.', 1,
   [(0, AL1), (2, AL2), (5, AL2), (6, AL1), (7, M(AL1)), (9, M(AL2)), (12, M(AL2)), (13, M(AL1))], view=80, gj=LG)
ex('bic', 'Braccio incrociato al petto', 'Braccio incrociato al petto',
   'Porta un braccio dritto davanti al petto. Con l’altro braccio tiralo verso di te, spalla bassa. Poi cambia braccio.', 0,
   [(0, BI1), (2, BI2), (6, BI2), (7, M(BI1)), (9, M(BI2)), (13, M(BI2)), (14, BI1)], view=55)

# postura (Marco Sergi, _markour_, 25 dicembre 2026)
GM1 = P(a=(-8, 22), f=(85, 10))
GM2 = P(tu=-5, hd=-3, a=(-24, 26), f=(80, 10))
PO1 = P(**SED, t=(90, 6), s=(0, 6), ft=90)
PO2 = P(tl=-4, tu=-9, hd=-2, t=(90, 6), s=(0, 6), ft=90, a=(-12, 34), f=(-10, 55))
MI1 = P(a=(-14, 4), f=(-20, -28))
MI2 = P(tu=-7, hd=-4, a=(-40, 4), f=(-46, -28))
TI1 = P(tl=-28, tu=-30, hd=-12, t=(112, 8), s=(12, 8), ft=90, a=(-28, 12), f=(-28, 12))
TI2 = P(tl=-90, tu=-88, hd=-55, t=(88, 8), s=(0, 8), ft=90, a=(0, 12), f=(0, 12))
AG0 = P(tl=90, tu=96, hd=118, t=(0, 6), s=(-90, 6), ft=-90, la=(0, 10), lf=(0, 10), ra=(12, -70), rf=(12, -84))
AG2 = P(tl=90, tu=88, hd=82, t=(0, 6), s=(-90, 6), ft=-90, la=(0, 10), lf=(0, 10), ra=(172, 45), rf=(174, 45))
ex('gmu', 'Gomiti spinti al muro', 'Gomiti spinti al muro',
   'Schiena al muro, gomiti piegati ai fianchi. Spingi i gomiti contro il muro: il petto sale e le scapole si stringono. Tieni 3 secondi e molla.', 0,
   [(0, GM1), (1.5, GM2), (4.5, GM2), (6, GM1)], anchor='ran', props=(('wall', 'pel', -0.13),))
ex('pol', 'Pollici indietro', 'Pollici indietro',
   'Seduto sul bordo della sedia, schiena dritta. Braccia lungo i fianchi: gira i palmi in avanti e porta i pollici indietro. Petto aperto, spalle basse.', 0,
   [(0, PO1), (1.2, PO2), (2.6, PO2), (3.6, PO1)], view=60, gj=LG, props=(('chair', 'pel', -0.04, -1),))
ex('mid', 'Mani intrecciate dietro la schiena', 'Mani intrecciate dietro la schiena',
   'In piedi, intreccia le mani dietro la schiena. Distendi le braccia e allontanale un po’ dal sedere. Petto in fuori, mento dentro. Respira.', 0,
   [(0, MI1), (2, MI2), (6, MI2), (8, MI1)], view=50)
ex('tin', 'Tavolo inverso', 'Tavolo inverso',
   'Seduto, piedi a terra e mani dietro. Spingi e alza il bacino finché il busto è in linea con le cosce, come un tavolo. Torna giù piano.', 0,
   [(0, TI1), (1.2, TI2), (2.4, TI2), (3.6, TI1)], lev=('wr', 'to'), mat=True, gj=('rwr', 'lwr', 'rto', 'lto', 'ran', 'lan'))
ex('ago', 'Rotazione a quattro zampe', 'Rotazione a quattro zampe',
   'A quattro zampe. Passa un braccio sotto il corpo, poi aprilo verso il soffitto guardando la mano. Lento. Poi cambia lato.', 1,
   [(0, QD), (1, AG0), (2.4, AG2), (3.6, AG0), (4.6, QD), (5.6, M(AG0)), (7, M(AG2)), (8.2, M(AG0)), (9.2, QD)], lev=('wr', 'kn'), mat=True)

# lettura completa di _markour_ (1573 video) e mentafitcoach (24 video), 26 dicembre 2026
MN1 = P(hd=16, a=(0, 8), f=(4, 8))
MN2 = P(tu=-2, hd=-5, a=(0, 8), f=(4, 8))
ex('mnt', 'Mento indietro al muro', 'Mento indietro al muro',
   'In piedi, schiena al muro. Porta il mento indietro, come per fare il doppio mento, finché la nuca tocca il muro. Sguardo dritto. Tieni 3 secondi e molla.', 0,
   [(0, MN1), (1.2, MN2), (4.2, MN2), (5.4, MN1)], anchor='ran', props=(('wall', 'pel', -0.13),))
RB1 = P(**SUPL, t=(138, 4), s=(32, 4), ft=90)
RB2 = P(tl=-98, tu=-90, hd=-88, a=(80, 10), f=(86, 10), t=(133, 4), s=(30, 4), ft=90)
ex('rbt', 'Schiena incollata a terra', 'Schiena incollata a terra',
   'Sdraiato, ginocchia piegate. Butta fuori l’aria e schiaccia la parte bassa della schiena a terra, stringendo la pancia. Petto aperto. Tieni e respira.', 0,
   [(0, RB1), (1.5, RB2), (4.5, RB2), (6, RB1)], mat=True, gj=TORSO)
SMA = dict(a=(4, 10), f=(12, 10))
SM1 = P(tl=4, tu=-1, hd=4, t=(10, 4), s=(-6, 4), **SMA)
SM2 = P(tl=-5, tu=4, hd=2, t=(14, 4), s=(-8, 4), **SMA)
ex('smr', 'Schiena al muro in piedi', 'Schiena al muro in piedi',
   'In piedi contro il muro, ginocchia un po’ piegate, braccia incrociate. Butta fuori l’aria e porta la parte bassa della schiena a toccare il muro. Petto aperto. Tieni e respira.', 0,
   [(0, SM1), (1.5, SM2), (4.5, SM2), (6, SM1)], anchor='ran', props=(('wall', 'pel', -0.14),))
RR1 = P(**SUC, t=(205, 6), s=(118, 6), ft=180)
RR2 = P(**{**SUC, 'tu': -54, 'hd': -40}, t=(212, 6), s=(124, 6), ft=186)
ex('rra', 'Ginocchia al petto col respiro', 'Ginocchia al petto col respiro',
   'Sdraiato, schiena bassa a terra, mani dietro la testa. Ginocchia al petto e spalle staccate. Butta fuori tutta l’aria con forza, stringendo la pancia. Respira e ripeti.', 0,
   [(0, RR1), (2, RR2), (4, RR1)], mat=True, gj=('pel', 'mid'))
BA1 = P(tl=-46, tu=-40, hd=-24, t=(134, 6), s=(68, 6), ft=110, a=(80, 10), f=(82, 10))
BA2 = P(tl=-50, tu=-44, hd=-27, t=(138, 6), s=(72, 6), ft=112, a=(82, 10), f=(84, 10))
ex('bar', 'Barca', 'Barca',
   'Seduto, busto indietro e schiena dritta. Alza i piedi da terra a ginocchia piegate, braccia avanti. Tieni la posizione respirando. Più facile: punte dei piedi a terra.', 0,
   [(0, BA1), (2, BA2), (4, BA1)], mat=True, gj=('pel',))
CI1 = P(**SUPL, t=(178, 4), s=(95, 4), ft=175)
CI2 = P(tl=-122, tu=-93, hd=-88, a=(80, 10), f=(86, 10), t=(210, 4), s=(124, 4), ft=200)
ex('cri', 'Crunch inverso', 'Crunch inverso',
   'Sdraiato, braccia lungo i fianchi, ginocchia piegate in alto. Butta fuori l’aria e porta le ginocchia verso il petto staccando il sedere da terra. Scendi piano.', 0,
   [(0, CI1), (1.2, CI2), (1.6, CI2), (3, CI1)], mat=True)
CU1 = P(tl=-90, tu=-88, hd=-80, a=(-120, 62), f=(-60, -70), t=(138, 4), s=(32, 4), ft=90)
CU2 = P(tl=-90, tu=-58, hd=-46, a=(-120, 62), f=(-60, -70), t=(138, 4), s=(32, 4), ft=90)
ex('cru', 'Crunch', 'Crunch',
   'Sdraiato, ginocchia piegate, mani dietro la testa. Schiena bassa a terra. Butta fuori l’aria e stacca le spalle, senza tirare il collo. Scendi piano.', 0,
   [(0, CU1), (1, CU2), (1.4, CU2), (2.6, CU1)], mat=True, gj=('pel', 'mid'))
SG0 = P(a=(0, 8), f=(4, 8))
SG1 = P(tl=72, tu=74, hd=62, rt=(10, 4), rs=(-6, 4), rft=90, lt=(-102, 4), ls=(-104, 4), lft=-14, a=(12, 8), f=(14, 8))
ex('sgdx', 'Stacco su una gamba, destra', 'Stacco su una gamba, gamba destra',
   'In piedi sulla gamba destra, ginocchio un po’ piegato. Piegati in avanti con la schiena dritta e allunga l’altra gamba indietro. Prova a toccare terra, poi risali stringendo il gluteo.', 0,
   [(0, SG0), (1.4, SG1), (2, SG1), (3.4, SG0)], anchor='ran')
ex('sgsx', 'Stacco su una gamba, sinistra', 'Stacco su una gamba, gamba sinistra',
   'In piedi sulla gamba sinistra, ginocchio un po’ piegato. Piegati in avanti con la schiena dritta e allunga l’altra gamba indietro. Prova a toccare terra, poi risali stringendo il gluteo.', 0,
   [(0, SG0), (1.4, M(SG1)), (2, M(SG1)), (3.4, SG0)], view=-25, anchor='lan')
ID1 = P(tl=90, tu=90, hd=100, lt=(0, 6), ls=(-90, 6), lft=-90, rt=(14, 72), rs=(-90, 20), rft=-90, a=(0, 10), f=(0, 10))
ex('idr', 'Idrante', 'Idrante',
   'A quattro zampe. Alza un ginocchio di lato, piegato, come un cane all’idrante. Schiena ferma, stringi il gluteo. Torna giù e cambia gamba.', 0,
   [(0, QD), (0.8, ID1), (1.4, ID1), (2.2, QD), (3, M(ID1)), (3.6, M(ID1)), (4.4, QD)], view=78, lev=('wr', 'kn'), mat=True)
P1A = P(**SUPL, rt=(138, 4), rs=(32, 4), rft=90, lt=(140, 4), ls=(140, 4), lft=170)
P1B = P(tl=-118, tu=-104, hd=-90, a=(76, 10), f=(84, 10), rt=(102, 4), rs=(14, 4), rft=90, lt=(104, 4), ls=(104, 4), lft=150)
ex('p1g', 'Ponte su una gamba', 'Ponte su una gamba',
   'Sdraiato, un piede a terra e l’altra gamba tesa in alto. Spingi sul tallone e alza il bacino stringendo il gluteo. Scendi piano. Metà ripetizioni per lato.', 0,
   [(0, P1A), (1.2, P1B), (2, P1B), (3.2, P1A), (3.6, M(P1A)), (4.8, M(P1B)), (5.6, M(P1B)), (6.8, M(P1A)), (7.2, P1A)], mat=True, lev=('ch', 'an'))
S90 = dict(rt=(88, 52), rs=(88, -78), rft=90, lt=(84, 80), ls=(-92, 12), lft=-90)
S9A = P(tl=-4, tu=-2, hd=0, a=(18, 22), f=(30, 22), **S90)
S9B = P(tl=34, tu=44, hd=34, a=(50, 14), f=(50, 14), **S90)
ex('s90', 'Seduto a 90-90', 'Seduto a novanta novanta',
   'Seduto a terra: gamba davanti piegata, l’altra piegata di lato dietro. Glutei a terra. Porta il busto dritto verso la gamba davanti e respira. Poi cambia lato.', 0,
   [(0, S9A), (2, S9B), (6, S9B), (8, S9A)], view=70, mat=True, gj=('pel', 'rkn', 'ran', 'lkn', 'lan'))
PG1 = P(tl=70, tu=72, hd=82, **{**KNE, 't': (-68, 4), 's': (-90, 4)}, a=(62, 12), f=(62, 12))
PG2 = P(tl=70, tu=73, hd=84, **{**KNE, 't': (-68, 4), 's': (-90, 4)}, a=(66, 12), f=(66, 12))
ex('pgi', 'Plank in ginocchio a braccia lunghe', 'Plank in ginocchio a braccia lunghe',
   'Sulle ginocchia, mani a terra molto avanti, braccia tese. Corpo dritto dalle ginocchia alla testa. Stringi glutei e pancia, tieni. Più facile: mani più vicine.', 0,
   [(0, PG1), (2, PG2), (4, PG1)], lev=('wr', 'kn'), mat=True)
CUC = P(tl=112, tu=118, hd=124, **KNE, a=(90, 12), f=(90, 12))
CUC2 = P(tl=116, tu=124, hd=128, **KNE, a=(92, 12), f=(92, 12))
ex('cuc', 'Cucciolo', 'Il cucciolo',
   'A quattro zampe. Cammina con le mani in avanti e abbassa il petto verso terra. Bacino sopra le ginocchia, braccia tese. Respira e lascia andare le spalle.', 0,
   [(0, QD), (2, CUC), (4, CUC2), (7, CUC2), (9, QD)], lev=('wr', 'kn'), mat=True)
CN1 = P(rt=(92, 8), rs=(2, 8), rft=90, a=(0, 32), f=(0, 32))
CN2 = P(rt=(88, 72), rs=(0, 14), rft=90, a=(0, 32), f=(0, 32))
CN0 = P(a=(0, 32), f=(0, 32))
ex('cnc', 'Apri il cancello', 'Apri il cancello',
   'In piedi. Alza un ginocchio davanti, poi aprilo di lato e riportalo giù, come aprire un cancello. Lento. Poi l’altra gamba. Tieniti a un muro se serve.', 0,
   [(0, CN0), (0.9, CN1), (1.8, CN2), (2.6, CN0), (3.5, M(CN1)), (4.4, M(CN2)), (5.2, CN0)], view=50)

# dal profilo spingere_forte (18 video, letti tutti il 1° gennaio 2027)
PIN1 = P(tl=-35, tu=-38, hd=-20, t=(90, 4), s=(90, 4), ft=175, a=(-25, 12), f=(-25, 12))
PIN2 = P(tl=-72, tu=-74, hd=-50, t=(72, 4), s=(72, 4), ft=150, a=(-8, 12), f=(-8, 12))
ex('pin', 'Plank al contrario', 'Plank al contrario',
   'Seduto, gambe tese, mani a terra dietro, sotto le spalle. Spingi sui talloni e alza il bacino: corpo dritto dalle spalle ai piedi, sguardo in alto. Tieni 20 secondi. Troppo duro? Piega le ginocchia.', 0,
   [(0, PIN1), (1.2, PIN2), (4.2, PIN2), (5.4, PIN1)], lev=('wr', 'an'), mat=True, gj=('rwr', 'lwr', 'ran', 'lan'))
RN1 = P(**KNE, a=(85, 10), f=(85, 10))
RN2 = P(tl=-38, tu=-38, hd=-30, t=(38, 6), s=(-90, 6), ft=-90, a=(100, 10), f=(100, 10))
ex('rno', 'Discesa in ginocchio all’indietro', 'Discesa in ginocchio all’indietro',
   'In ginocchio su un tappetino morbido, busto dritto, braccia avanti. Vai indietro piano, in 3 secondi, col corpo dritto dalle ginocchia alla testa: le cosce frenano. Poi torna su. Più facile: scendi solo un po’. Se fa male al ginocchio, fermati.', 0,
   [(0, RN1), (3, RN2), (3.5, RN2), (5, RN1)], anchor='rkn', mat=True, gj=('rkn', 'lkn', 'rto', 'lto'))
TY1 = P(tl=118, tu=122, hd=130, t=(-42, 4), s=(-42, 4), ft=45, a=(62, 10), f=(62, 10))
TY2 = P(tl=96, tu=100, hd=98, t=(-86, 4), s=(-88, 4), ft=0, a=(-55, 30), f=(30, 22))
ex('fty', 'Flessioni alla Tyson', 'Flessioni alla Tyson',
   'In posizione di flessione, talloni contro il muro. Porta il bacino indietro a braccia tese, poi scivola avanti col petto vicino a terra e spingi su. Bacino in linea con le spalle, non deve cadere. Più facile: ginocchia a terra.', 0,
   [(0, PLK), (1.2, TY1), (1.6, TY1), (2.8, TY2), (3.1, TY2), (4.2, PLK)], lev=('wr', 'to'), anchor='rto', mat=True)
TV1 = P(tl=58, tu=58, hd=60, t=(-58, 4), s=(-58, 4), ft=40, a=(32, 12), f=(32, 12))
TV2 = P(tl=62, tu=62, hd=64, t=(-62, 4), s=(-62, 4), ft=40, a=(-10, 40), f=(60, 20))
ex('ftv', 'Flessioni al tavolo', 'Flessioni al tavolo',
   'Mani sul bordo di un tavolo stabile, corpo dritto e inclinato. Gomiti vicini al corpo, a freccia: porta il petto verso il tavolo e spingi via. Più basso è l’appoggio, più è dura.', 0,
   [(0, TV1), (1.2, TV2), (1.5, TV2), (2.7, TV1)], anchor='rto', gj=LG, props=(('chair', 'rwr', 0.0, 0),))
EQ1 = P(lt=(70, 4), ls=(-10, 4), lft=80, a=(22, 14), f=(22, 14))
EQ2 = P(tl=2, lt=(72, 6), ls=(-8, 6), lft=80, a=(26, 18), f=(26, 18))
ex('eqdx', 'Equilibrio su un piede, destra', 'Equilibrio sul piede destro',
   'In piedi sul piede destro, vicino a un appoggio. Alza l’altro ginocchio e guarda un punto fermo. Se la caviglia trema va bene: sta imparando. Prima tieni una mano appoggiata, poi un dito, poi niente.', 0,
   [(0, SG0), (1, EQ1), (3, EQ2), (5, EQ1), (6, SG0)], anchor='ran')
ex('eqsx', 'Equilibrio su un piede, sinistra', 'Equilibrio sul piede sinistro',
   'In piedi sul piede sinistro, vicino a un appoggio. Alza l’altro ginocchio e guarda un punto fermo. Se la caviglia trema va bene: sta imparando. Prima tieni una mano appoggiata, poi un dito, poi niente.', 0,
   [(0, SG0), (1, M(EQ1)), (3, M(EQ2)), (5, M(EQ1)), (6, SG0)], view=-25, anchor='lan')
FAH0 = P(rt=(-10, 4), rs=(-90, 4), rft=-90, lt=(85, 4), ls=(0, 4), lft=90, a=(20, 10), f=(60, 10))
FAH1 = P(tl=-4, tu=-6, hd=-2, rt=(-32, 4), rs=(-90, 4), rft=-90, lt=(95, 4), ls=(-20, 4), lft=90, a=(20, 10), f=(60, 10))
ex('fadx', 'Bacino avanti in ginocchio, destra', 'Bacino avanti in ginocchio, destra',
   'Ginocchio destro a terra, piede sinistro avanti. Stringi i glutei e spingi piano il bacino in avanti: senti tirare davanti all’anca destra. Busto dritto. Tieni 30 secondi e respira.', 0,
   [(0, FAH0), (2.5, FAH1), (6.5, FAH1), (8, FAH0)], mat=True, gj=('rkn', 'rto', 'lan', 'lto'))
ex('fasx', 'Bacino avanti in ginocchio, sinistra', 'Bacino avanti in ginocchio, sinistra',
   'Ginocchio sinistro a terra, piede destro avanti. Stringi i glutei e spingi piano il bacino in avanti: senti tirare davanti all’anca sinistra. Busto dritto. Tieni 30 secondi e respira.', 0,
   [(0, M(FAH0)), (2.5, M(FAH1)), (6.5, M(FAH1)), (8, M(FAH0))], view=-25, mat=True, gj=('lkn', 'lto', 'ran', 'rto'))
SQP1 = P(tl=28, tu=30, hd=18, t=(118, 10), s=(-38, 10), ft=90, a=(78, 10), f=(78, 10))
SQP2 = P(tl=24, tu=26, hd=14, t=(120, 10), s=(-38, 10), ft=90, a=(80, 10), f=(80, 10))
ex('sqp', 'Squat profondo tenendo la sedia', 'Squat profondo tenendo la sedia',
   'Tieniti a una sedia stabile e scendi in squat più in basso che puoi, talloni a terra. Resta giù col petto alto e respira. 30 secondi.', 0,
   [(0, SQP1), (3, SQP2), (6, SQP1)], anchor='ran', gj=LG, props=(('chair', 'rwr', 0.03, 0),))


# dal profilo kaliworkouten (39 video, letti tutti il 1° gennaio 2027)
HT1 = P(tl=-58, tu=-64, hd=-50, t=(128, 6), s=(0, 6), ft=90, a=(60, 30), f=(120, 20))
HT2 = P(tl=-90, tu=-90, hd=-72, t=(90, 6), s=(0, 6), ft=90, a=(60, 30), f=(120, 20))
ex('hts', 'Ponte con le spalle sul divano', 'Ponte con le spalle sul divano',
   'Schiena alta appoggiata al bordo del divano, piedi a terra, ginocchia piegate. Stringi i glutei e spingi il bacino in su finché il corpo è dritto dalle spalle alle ginocchia. Tieni 2 secondi e scendi piano.', 0,
   [(0, HT1), (1.2, HT2), (2.4, HT2), (3.6, HT1)], anchor='ran', gj=LG, props=(('chair', 'ch', -0.1, 0),))
FD1 = P(tl=90, tu=90, hd=92, t=(-90, 4), s=(-90, 4), ft=0, a=(0, 4), f=(0, -6))
FD2 = P(tl=90, tu=90, hd=93, t=(-90, 4), s=(-90, 4), ft=0, a=(-55, 8), f=(38, -4))
ex('fdi', 'Flessioni a diamante', 'Flessioni a diamante',
   'Come una flessione, ma con le mani vicine sotto il petto, pollici e indici che si toccano. Gomiti indietro, vicino al corpo, non in fuori. Scendi piano. Più facile: mani su un gradino o sulle ginocchia.', 0,
   [(0, FD1), (1.2, FD2), (1.5, FD2), (2.7, FD1)], lev=('wr', 'to'), anchor='rto', mat=True)
BR0 = P(tl=98, tu=98, hd=110, t=(10, 6), s=(-55, 6), ft=20, a=(0, 10), f=(0, 10))
BR1 = P(tl=98, tu=98, hd=110, rt=(4, 6), rs=(-58, 6), rft=20, lt=(32, 6), ls=(-40, 6), lft=20, ra=(18, 10), rf=(18, 10), la=(-8, 10), lf=(-8, 10))
ex('ors', 'Camminata dell’orso', 'Camminata dell’orso',
   'Mani e piedi a terra, ginocchia piegate sollevate da terra di un palmo, schiena piatta. Cammina avanti e indietro a piccoli passi: mano e piede opposti insieme. Pancia stretta, bacino basso.', 0,
   [(0, BR0), (0.6, BR1), (1.2, BR0), (1.8, M(BR1)), (2.4, BR0)], lev=('wr', 'to'), mat=True, gj=('rwr', 'lwr', 'rto', 'lto'))
VA1 = P(tl=-90, tu=-90, hd=-86, a=(265, 10), f=(265, 10), t=(94, 4), s=(94, 4), ft=175)
VA2 = P(tl=-42, tu=-34, hd=-22, a=(62, 10), f=(62, 10), t=(150, 4), s=(62, 4), ft=130)
ex('val', 'Chiudi la valigia', 'Chiudi la valigia',
   'Sdraiato, braccia tese sopra la testa, gambe tese appena sollevate. Chiuditi: porta insieme il busto in su e le ginocchia al petto, braccia verso i piedi. Riapriti piano senza toccare terra. Più facile: piedi a terra tra una ripetizione e l’altra.', 0,
   [(0, VA1), (1.1, VA2), (1.4, VA2), (2.6, VA1)], mat=True, gj=('pel',))
TW0 = P(tl=-90, tu=-90, hd=-88, a=(90, 86), f=(90, 86), t=(176, 4), s=(176, 4), ft=200)
TW1 = P(tl=-90, tu=-90, hd=-88, a=(90, 86), f=(90, 86), rt=(168, 46), rs=(168, 46), rft=200, lt=(168, -38), ls=(168, -38), lft=200)
ex('trg', 'Tergicristallo', 'Tergicristallo',
   'Sdraiato, braccia aperte a terra, gambe in alto verso il soffitto. Porta piano le gambe da un lato e poi dall’altro, come un tergicristallo. Spalle sempre a terra. Più facile: ginocchia piegate.', 0,
   [(0, TW0), (1.4, TW1), (2.8, TW0), (4.2, M(TW1)), (5.6, TW0)], view=70, mat=True, gj=('pel', 'mid', 'ch'))
TC1 = P(tl=-90, tu=-88, hd=-80, a=(176, 8), f=(176, 8), t=(178, 4), s=(178, 4), ft=200)
TC2 = P(tl=-90, tu=-56, hd=-42, a=(162, 8), f=(162, 8), t=(178, 4), s=(178, 4), ft=200)
ex('tcp', 'Tocca le punte', 'Tocca le punte',
   'Sdraiato, gambe dritte verso il soffitto, braccia in alto. Butta fuori l’aria con forza e stacca le spalle per toccare le punte dei piedi. Scendi piano. Più facile: ginocchia un po’ piegate.', 0,
   [(0, TC1), (1, TC2), (1.4, TC2), (2.4, TC1)], mat=True, gj=('pel',))
ex('cfdx', 'Crunch sul fianco, destra', 'Crunch sul fianco, lato destro',
   'Sdraiato sul fianco sinistro, braccio di sotto avanti a terra, mano destra dietro la testa. Bacino fermo: porta gomito e ginocchio destro uno verso l’altro e stringi il fianco. Lento.', 0,
   [(0, CLS1), (1, CLS2), (1.4, CLS2), (2.4, CLS1)], view=-60, roll=-90, mat=True)
ex('cfsx', 'Crunch sul fianco, sinistra', 'Crunch sul fianco, lato sinistro',
   'Sdraiato sul fianco destro, braccio di sotto avanti a terra, mano sinistra dietro la testa. Bacino fermo: porta gomito e ginocchio sinistro uno verso l’altro e stringi il fianco. Lento.', 0,
   [(0, CLS1), (1, M(CLS2)), (1.4, M(CLS2)), (2.4, CLS1)], view=60, roll=90, mat=True)
SL1 = P(tl=-90, tu=-90, hd=-86, a=(268, 34), f=(268, 34), t=(92, 24), s=(92, 24), ft=175)
SL2 = P(tl=-48, tu=-38, hd=-26, a=(118, 6), f=(118, 6), t=(138, 5), s=(138, 5), ft=170)
ex('stl', 'Stella che si chiude', 'Stella che si chiude',
   'Sdraiato a stella, braccia e gambe aperte. Chiuditi: alza insieme busto e gambe tese e porta le mani verso i piedi, in alto. Torna giù piano. Più facile: ginocchia piegate.', 0,
   [(0, SL1), (1.1, SL2), (1.4, SL2), (2.6, SL1)], view=35, mat=True, gj=('pel',))

# dal profilo raffcaria.coach (884 post, letti tutti il 1° gennaio 2027)
CM0 = P(tl=42, tu=44, hd=34, rt=(-6, 4), rs=(-176, 4), rft=-120, lt=(82, 4), ls=(0, 4), lft=90, a=(50, 10), f=(70, 10))
CM1 = P(tl=0, tu=-2, hd=0, rt=(-16, 4), rs=(-178, 4), rft=-120, lt=(92, 4), ls=(0, 4), lft=90, a=(20, 10), f=(60, 10))
ex('cmdx', 'Allungamento davanti all’anca al divano, destra', 'Allungamento davanti all’anca, destra',
   'Ginocchio destro a terra vicino al divano o al muro, collo del piede destro appoggiato in alto dietro di te. Piede sinistro avanti. Parti con le mani a terra, poi alza piano il busto e stringi i glutei. Senti tirare davanti alla coscia destra. Tieni e respira.', 0,
   [(0, CM0), (3, CM1), (7, CM1), (9, CM0)], mat=True, gj=('rkn', 'lan', 'lto'))
ex('cmsx', 'Allungamento davanti all’anca al divano, sinistra', 'Allungamento davanti all’anca, sinistra',
   'Ginocchio sinistro a terra vicino al divano o al muro, collo del piede sinistro appoggiato in alto dietro di te. Piede destro avanti. Parti con le mani a terra, poi alza piano il busto e stringi i glutei. Senti tirare davanti alla coscia sinistra. Tieni e respira.', 0,
   [(0, M(CM0)), (3, M(CM1)), (7, M(CM1)), (9, M(CM0))], mat=True, gj=('lkn', 'ran', 'rto'))
RA0 = P(tl=90, tu=90, hd=100, t=(0, 42), s=(-90, 14), ft=-90, a=(0, 10), f=(0, 10))
RA1 = P(tl=72, tu=78, hd=92, t=(58, 42), s=(-90, 14), ft=-90, a=(38, 10), f=(38, 10))
ex('rana', 'Rana', 'La rana',
   'A quattro zampe, ginocchia molto larghe, piedi in fuori. Porta piano il bacino indietro verso i talloni, poi torna avanti. Schiena lunga, senti tirare nell’interno coscia. Lento, col respiro.', 0,
   [(0, RA0), (2.5, RA1), (4.5, RA1), (7, RA0)], view=80, lev=('wr', 'kn'), anchor='rkn', mat=True)
AD0 = P(tl=0, tu=0, hd=0, rt=(0, 3), rs=(0, 3), rft=90, lt=(80, -14), ls=(-5, -14), lft=60, ra=(178, 12), rf=(178, 12), la=(30, 14), lf=(70, 14))
AD1 = P(tl=0, tu=0, hd=0, rt=(0, -26), rs=(0, -26), rft=90, lt=(80, -14), ls=(-5, -14), lft=60, ra=(178, 12), rf=(178, 12), la=(30, 14), lf=(70, 14))
ex('addx', 'Adduttori sul fianco, destra', 'Adduttori sul fianco, gamba destra',
   'Sdraiato sul fianco destro, testa sul braccio. Piede sinistro appoggiato a terra davanti al ginocchio destro. Gamba destra tesa: alzala di un palmo, tieni 2 secondi, scendi piano. Lavora l’interno coscia.', 0,
   [(0, AD0), (1, AD1), (2, AD1), (3, AD0)], view=60, roll=90, mat=True)
ex('adsx', 'Adduttori sul fianco, sinistra', 'Adduttori sul fianco, gamba sinistra',
   'Sdraiato sul fianco sinistro, testa sul braccio. Piede destro appoggiato a terra davanti al ginocchio sinistro. Gamba sinistra tesa: alzala di un palmo, tieni 2 secondi, scendi piano. Lavora l’interno coscia.', 0,
   [(0, M(AD0)), (1, M(AD1)), (2, M(AD1)), (3, M(AD0))], view=-60, roll=-90, mat=True)
BU1 = P(tl=150, tu=158, hd=170, t=(-10, 4), s=(-4, 4), ft=90, a=(150, 8), f=(150, 8), ra=(12, 8), rf=(12, 8), la=(12, 8), lf=(12, 8))
ex('bru', 'Il bruco', 'Il bruco',
   'In piedi, piegati e appoggia le mani a terra (ginocchia piegate se serve). Cammina con le mani in avanti fino alla posizione del plank. Poi torna indietro con le mani e risali in piedi. Pancia stretta.', 0,
   [(0, BU1), (1.2, CG1), (2.4, PLK), (3.4, PLK), (4.6, CG1), (5.8, BU1)], lev=('wr', 'to'), mat=True, gj=('rwr', 'lwr', 'rto', 'lto'))
GW0 = P(a=(82, 14), f=(82, 14))
GW1 = P(a=(82, 14), f=(82, 14), rt=(112, 4), rs=(12, 4), rft=70)
ex('gwdx', 'Ginocchio su al muro, destra', 'Ginocchio su al muro, destra',
   'In piedi davanti al muro, mani appoggiate. Alza il ginocchio destro più in alto del bacino e tienilo su 3 secondi, senza piegare la schiena. Scendi piano. Rinforza i muscoli davanti all’anca.', 0,
   [(0, GW0), (0.8, GW1), (3.8, GW1), (4.6, GW0)], anchor='lan', gj=('lan', 'lto'))
ex('gwsx', 'Ginocchio su al muro, sinistra', 'Ginocchio su al muro, sinistra',
   'In piedi davanti al muro, mani appoggiate. Alza il ginocchio sinistro più in alto del bacino e tienilo su 3 secondi, senza piegare la schiena. Scendi piano. Rinforza i muscoli davanti all’anca.', 0,
   [(0, M(GW0)), (0.8, M(GW1)), (3.8, M(GW1)), (4.6, M(GW0))], anchor='ran', gj=('ran', 'rto'))
CV0 = P(rt=(88, 4), rs=(0, 4), rft=90, lt=(-5, 4), ls=(-90, 4), lft=-90, a=(48, 10), f=(72, 10))
CV1 = P(tl=10, tu=12, hd=6, rt=(66, 4), rs=(-32, 4), rft=90, lt=(-14, 4), ls=(-90, 4), lft=-90, a=(55, 10), f=(80, 10))
ex('cvdx', 'Caviglia in ginocchio, destra', 'Caviglia in ginocchio, destra',
   'Ginocchio sinistro a terra, piede destro avanti. Porta piano il ginocchio destro in avanti oltre le dita, tallone sempre a terra. Torna indietro. Lento.', 0,
   [(0, CV0), (2, CV1), (4, CV1), (6, CV0)], mat=True, gj=('lkn', 'lto', 'ran', 'rto'))
ex('cvsx', 'Caviglia in ginocchio, sinistra', 'Caviglia in ginocchio, sinistra',
   'Ginocchio destro a terra, piede sinistro avanti. Porta piano il ginocchio sinistro in avanti oltre le dita, tallone sempre a terra. Torna indietro. Lento.', 0,
   [(0, M(CV0)), (2, M(CV1)), (4, M(CV1)), (6, M(CV0))], mat=True, gj=('rkn', 'rto', 'lan', 'lto'))
VU0 = P(**KNE, a=(86, 10), f=(86, 10))
VU1 = P(**KNE, tl=-2, tu=-6, hd=-2, a=(88, 10), f=(88, 10))
ex('vuo', 'Pancia in dentro', 'Pancia in dentro',
   'In ginocchio, braccia avanti. Butta fuori tutta l’aria e tira l’ombelico verso la schiena, come per chiudere un bottone stretto. Tieni 10 secondi respirando piano col petto, poi rilascia.', 0,
   [(0, VU0), (2, VU1), (8, VU1), (10, VU0)], mat=True, gj=('rkn', 'lkn', 'rto', 'lto'))
AQ0 = P(tl=90, tu=90, hd=100, lt=(0, 6), ls=(-90, 6), lft=-90, rt=(0, 72), rs=(0, 72), rft=0, a=(0, 10), f=(0, 10))
AQ1 = P(tl=74, tu=80, hd=94, lt=(55, 6), ls=(-90, 6), lft=-90, rt=(30, 66), rs=(30, 66), rft=0, a=(36, 10), f=(36, 10))
ex('aqdx', 'Interno coscia a quattro zampe, destra', 'Interno coscia a quattro zampe, destra',
   'A quattro zampe. Allunga la gamba destra tesa di lato, piede a terra. Porta piano il bacino indietro verso il tallone sinistro, schiena lunga. Senti tirare l’interno della coscia destra. Torna avanti. Lento.', 0,
   [(0, AQ0), (2.5, AQ1), (4.5, AQ1), (7, AQ0)], view=80, lev=('wr', 'kn'), anchor='lkn', mat=True)
ex('aqsx', 'Interno coscia a quattro zampe, sinistra', 'Interno coscia a quattro zampe, sinistra',
   'A quattro zampe. Allunga la gamba sinistra tesa di lato, piede a terra. Porta piano il bacino indietro verso il tallone destro, schiena lunga. Senti tirare l’interno della coscia sinistra. Torna avanti. Lento.', 0,
   [(0, M(AQ0)), (2.5, M(AQ1)), (4.5, M(AQ1)), (7, M(AQ0))], view=-80, lev=('wr', 'kn'), anchor='rkn', mat=True)

# francescosforza_pt (ultimi 108 post, 1 gennaio 2027)
GMW0 = P(**{**SUPL, 'a': (60, 40), 'f': (70, 40)}, t=(178, 5), s=(178, 5), ft=190)
GMW1 = P(**{**SUPL, 'a': (60, 40), 'f': (70, 40)}, t=(178, 5), s=(178, 5), ft=228)
GMW2 = P(**{**SUPL, 'a': (60, 40), 'f': (70, 40)}, t=(178, 30), s=(178, 30), ft=195)
ex('gmw', 'Gambe al muro', 'Gambe al muro',
   'Sdraiato con il sedere vicino al muro, gambe tese appoggiate in alto. Porta le punte verso di te e poi lasciale andare. Poi apri le gambe a V e richiudile piano. Respira lento.', 7,
   [(0, GMW0), (1.2, GMW1), (2.4, GMW0), (3.6, GMW1), (4.8, GMW0), (6.4, GMW2), (8.0, GMW0)], mat=True, gj=TORSO,
   props=(('wall', 'rkn', 0.1),))
TTL0 = P(**SUPL, t=(178, 4), s=(92, 4), ft=180)
TTL1 = P(**SUPL, rt=(130, 4), rs=(44, 4), rft=130, lt=(178, 4), ls=(92, 4), lft=180)
ex('ttl', 'Tocchi dei talloni da sdraiato', 'Tocchi dei talloni da sdraiato',
   'Sdraiato, ginocchia piegate in alto, schiena bassa appoggiata. Scendi piano con un piede e tocca terra col tallone, poi torna su. Cambia gamba. La pancia resta stretta.', 7,
   [(0, TTL0), (0.9, TTL1), (1.8, TTL0), (2.7, M(TTL1)), (3.6, TTL0)], mat=True, gj=TORSO)
MGI0 = P(tl=-90, tu=-90, hd=-80, a=(80, 10), f=(86, 10), t=(178, 6), s=(92, 6), ft=180)
MGI1 = P(tl=-90, tu=-84, hd=-68, ra=(136, -27), rf=(136, -27), la=(80, 10), lf=(86, 10), t=(200, 8), s=(112, 8), ft=200)
ex('mgi', 'Mano contro il ginocchio', 'Mano contro il ginocchio',
   'Sdraiato, ginocchia piegate in alto. Appoggia la mano destra sul ginocchio sinistro: la mano spinge, il ginocchio spinge contro. Nessuno dei due si muove. Tieni 3 secondi respirando, poi cambia lato.', 7,
   [(0, MGI0), (1.0, MGI1), (4.0, MGI1), (5.0, MGI0), (6.0, M(MGI1)), (9.0, M(MGI1)), (10.0, MGI0)], mat=True, gj=('pel', 'mid'))
ARC0 = P(tl=90, tu=90, hd=100, t=(-90, 6), s=(-90, 6), ft=-90, a=(-92, 10), f=(-92, 10))
ARC1 = P(tl=84, tu=70, hd=76, t=(-96, 8), s=(168, 6), ft=150, a=(-100, 12), f=(-112, 12))
ARC2 = P(tl=60, tu=30, hd=40, t=(-120, 8), s=(150, 6), ft=120, a=(-112, 10), f=(-112, 10))
ex('arc', 'Posizione dell’arco', 'Posizione dell’arco',
   'A pancia in giù. Piega le ginocchia e prendi le caviglie con le mani. Spingi i piedi contro le mani: petto e cosce si alzano. Tieni respirando, poi scendi piano. Se non arrivi alle caviglie, fermati prima.', 7,
   [(0, ARC0), (1.5, ARC1), (3.0, ARC2), (5.0, ARC2), (6.5, ARC1), (8.0, ARC0)], mat=True, view=15)
SL0 = P(rt=(-28, 4), rs=(-28, 4), rft=60, ra=(20, 12), rf=(30, 12), la=(-30, 12), lf=(-20, 12))
SL1 = P(rt=(72, 4), rs=(72, 4), rft=160, ra=(-30, 12), rf=(-20, 12), la=(150, 12), lf=(160, 12))
ex('sldx', 'Slanci della gamba in avanti, destra', 'Slanci della gamba in avanti, destra',
   'In piedi, se serve tieniti a un muro. Slancia la gamba destra tesa in avanti e poi indietro, come un pendolo, senza inarcare la schiena. Il braccio opposto va in avanti.', 7,
   [(0, SL0), (0.7, SL1), (1.4, SL0)], view=15, gj=('lto', 'lan'))
ex('slsx', 'Slanci della gamba in avanti, sinistra', 'Slanci della gamba in avanti, sinistra',
   'In piedi, se serve tieniti a un muro. Slancia la gamba sinistra tesa in avanti e poi indietro, come un pendolo, senza inarcare la schiena. Il braccio opposto va in avanti.', 7,
   [(0, M(SL0)), (0.7, M(SL1)), (1.4, M(SL0))], view=-15, gj=('rto', 'ran'))
TTD1 = P(tu=-4, rt=(-6, 4), rs=(-150, 4), rft=-60, ra=(-16, 14), rf=(-12, 18), la=(20, 14), lf=(40, 14))
ex('ttd', 'Tocco del tallone dietro', 'Tocco del tallone dietro',
   'In piedi. Piega un ginocchio e porta il tallone verso il sedere: toccalo con la mano dello stesso lato. Torna giù e cambia. Ritmo svelto, come una corsetta sul posto.', 7,
   [(0, ST), (0.45, TTD1), (0.9, ST), (1.35, M(TTD1)), (1.8, ST)], view=20, gj=LG)

# postura della schiena, da schede di fisioterapia NHS (2 gennaio 2027)
SF0 = P(tl=90, tu=88, hd=94, **PRF, a=(70, 14), f=(92, 10))
SF1 = P(tl=90, tu=62, hd=70, **PRF, a=(4, 14), f=(90, 10))
ex('sfi', 'Sfinge', 'Sfinge',
   'A pancia in giù. Appoggiati sugli avambracci, gomiti sotto le spalle. Alza piano il petto, il bacino resta a terra. Spalle basse, collo lungo. Tieni e respira.', 8,
   [(0, SF0), (2, SF1), (6, SF1), (8, SF0)], mat=True, gj=('pel', 'rkn', 'lkn', 'rto', 'lto'))
AY0 = P(tl=90, tu=90, hd=100, **PRF, a=(92, 45), f=(92, 45))
AY1 = P(tl=90, tu=86, hd=92, **PRF, a=(112, 45), f=(114, 45))
ex('ay', 'Alzate a Y', 'Alzate a ipsilon',
   'A pancia in giù, braccia in alto aperte a Y, pollici verso l’alto. Stringi le scapole verso il basso e alza le braccia di poco. Tieni 3 secondi e scendi piano.', 8,
   [(0, AY0), (1, AY1), (3, AY1), (4, AY0)], view=70, mat=True, gj=('pel', 'mid'))
ES0 = P(**SED, t=(90, 22), s=(0, 10), ft=90, ra=(150, 50), rf=(300, 50), la=(150, 50), lf=(300, 50))
ES1 = P(tl=-6, tu=-34, hd=-30, t=(90, 22), s=(0, 10), ft=90, ra=(176, 50), rf=(300, 50), la=(176, 50), lf=(300, 50))
ex('esd', 'Schiena indietro sulla sedia', 'Schiena indietro sulla sedia',
   'Seduto su una sedia con lo schienale, piedi a terra. Mani dietro la nuca. Piegati piano all’indietro sopra lo schienale: si muove la parte alta della schiena, non il collo. Torna dritto.', 8,
   [(0, ES0), (2, ES1), (4, ES1), (6, ES0)], view=20, gj=LG, props=(('chair', 'pel', -0.04, -1),))
SC0 = P(**SED, t=(90, 22), s=(0, 10), ft=90)
SC1 = P(tl=-14, tu=18, hd=30, t=(90, 22), s=(0, 10), ft=90, a=(20, 10), f=(70, 10))
SC2 = P(tl=4, tu=-6, hd=-2, t=(90, 22), s=(0, 10), ft=90, a=(24, 10), f=(70, 10))
ex('scd', 'Seduto curvo e dritto', 'Seduto curvo e dritto',
   'Seduto su uno sgabello o sul bordo della sedia. Lasciati andare curvo, con la schiena tonda. Poi siediti alto, petto in fuori e schiena un po’ inarcata. Lento, col respiro.', 8,
   [(0, SC0), (2, SC1), (4, SC1), (6, SC2), (8, SC2), (10, SC0)], view=20, gj=LG, props=(('chair', 'pel', -0.04),))
AT0 = P(tl=-90, tu=-96, hd=-86, t=(138, 4), s=(32, 4), ft=90, a=(170, 14), f=(176, 14))
AT1 = P(tl=-90, tu=-98, hd=-88, t=(138, 4), s=(32, 4), ft=90, a=(262, 14), f=(268, 14))
ex('ats', 'Apertura sull’asciugamano', 'Apertura sull’asciugamano',
   'Arrotola un asciugamano e mettilo sotto le scapole. Sdraiati, ginocchia piegate. Porta piano le braccia sopra la testa verso il pavimento, respira, poi riportale su. Lento.', 8,
   [(0, AT0), (2.5, AT1), (5, AT1), (7.5, AT0)], mat=True, gj=TORSO, props=(('roll', 'ch'),))

# andrea_perico_wellnesscoach89 (ultimi 108 post, 2 gennaio 2027): schiena e petto chiuso
FS0 = P(**SUPL, t=(116, 43), s=(-32, -64), ft=90)
FS1 = P(tl=-90, tu=-92, hd=-88, t=(112, 48), s=(-32, -64), ft=90, a=(-60, 78), f=(-92, 14))
ex('fsd', 'Farfalla da sdraiato', 'Farfalla da sdraiato',
   'Sdraiato a pancia in su. Unisci le piante dei piedi e lascia cadere le ginocchia in fuori, senza spingere. Porta le braccia in alto a candeliere, gomiti piegati a terra. Resta fermo e respira profondo con la pancia.', 9,
   [(0, FS0), (2.5, FS1), (8, FS1), (10.5, FS0)], view=45, mat=True, gj=TORSO)
LB0 = P(t=(90, 2), s=(0, 2), ft=90, a=(90, 0), f=(90, 0))
LB1 = P(t=(90, 2), s=(0, 2), ft=90, ra=(90, 0), rf=(90, 0), la=(90, 95), lf=(90, 95))
LB2 = P(t=(90, 2), s=(0, 2), ft=90, hd=-6, ra=(90, 0), rf=(90, 0), la=(90, 212), lf=(90, 212))
ex('lbdx', 'Libro che si apre, sul fianco destro', 'Libro che si apre, sul fianco destro',
   'Sdraiato sul fianco destro, ginocchia piegate davanti e unite, braccia tese in avanti una sopra l’altra. Apri piano il braccio sinistro come la pagina di un libro: sale verso il soffitto e va indietro verso terra. Guarda la mano, le ginocchia restano unite. Respira e torna.', 9,
   [(0, LB0), (1.5, LB1), (3, LB2), (5, LB2), (6.5, LB1), (8, LB0)], view=28, roll=90, mat=True)
ex('lbsx', 'Libro che si apre, sul fianco sinistro', 'Libro che si apre, sul fianco sinistro',
   'Sdraiato sul fianco sinistro, ginocchia piegate davanti e unite, braccia tese in avanti una sopra l’altra. Apri piano il braccio destro come la pagina di un libro: sale verso il soffitto e va indietro verso terra. Guarda la mano, le ginocchia restano unite. Respira e torna.', 9,
   [(0, M(LB0)), (1.5, M(LB1)), (3, M(LB2)), (5, M(LB2)), (6.5, M(LB1)), (8, M(LB0))], view=-28, roll=-90, mat=True)
AP0 = P(a=(-14, 4), f=(-20, -28))
AP1 = P(tl=-3, tu=-16, hd=-26, a=(-40, 4), f=(-46, -28), t=(4, 3), s=(4, 3))
ex('apd', 'Apertura del petto in piedi', 'Apertura del petto in piedi',
   'In piedi, intreccia le dita dietro la schiena, braccia tese. Allontana le mani dal sedere e stringi le scapole. Apri il petto e porta lo sguardo in alto, piegandoti indietro di poco, senza forzare. Tieni per 10 respiri e torna dritto.', 9,
   [(0, AP0), (2.5, AP1), (8, AP1), (10.5, AP0)], view=18)
OV0 = P(hz=0, a=(-14, 4), f=(-20, -28))
OV1 = P(hz=34, a=(-16, 4), f=(-22, -28))
ex('ovdx', 'Orecchio verso la spalla, destra', 'Orecchio verso la spalla destra',
   'In piedi o seduto, mani unite dietro la schiena: spingi le spalle in basso. Piega piano la testa verso destra, orecchio verso la spalla, senza alzare la spalla. Sguardo dritto. Tieni e respira, senti tirare il lato sinistro del collo.', 9,
   [(0, OV0), (2, OV1), (8, OV1), (10, OV0)], view=90)
ex('ovsx', 'Orecchio verso la spalla, sinistra', 'Orecchio verso la spalla sinistra',
   'In piedi o seduto, mani unite dietro la schiena: spingi le spalle in basso. Piega piano la testa verso sinistra, orecchio verso la spalla, senza alzare la spalla. Sguardo dritto. Tieni e respira, senti tirare il lato destro del collo.', 9,
   [(0, OV0), (2, dict(OV1, hz=-34)), (8, dict(OV1, hz=-34)), (10, OV0)], view=90)

# Esercizi di postura e "sblocco": si fanno come lo stretching, lenti, fermandosi in ogni posizione.
def tenuta(kf, tieni=2.5, lento=1.4):
    out, t = [], 0.0
    for i, (ti, p) in enumerate(kf):
        if i:
            t += (ti - kf[i - 1][0]) * lento
        out.append((round(t, 2), p))
        gia = (i + 1 < len(kf) and kf[i + 1][1] == p) or (i and kf[i - 1][1] == p)
        if i + 1 < len(kf) and not gia:
            t += tieni; out.append((round(t, 2), p))
    return out


LENTI = ['lbdx', 'lbsx', 'gmw', 'arc', 'sfi', 'esd', 'scd', 'ats', 'cmdx', 'cmsx', 'rana', 'cvdx', 'cvsx', 'aqdx', 'aqsx', 'gm', 'asc', 'ang', 'cel', 'cob', 'ndx', 'nsx', 'pol', 'ago', 'cnc', 'cl', 'mnt', 'gmu', 'rbt', 'smr']
for _k in LENTI:
    EX[_k]['kf'] = tenuta(EX[_k]['kf']); EX[_k]['T'] = EX[_k]['kf'][-1][0]
    if 'ieni ' not in EX[_k]['cue']:
        EX[_k]['cue'] += ' Lento: fermati qualche secondo in ogni posizione e respira.'

DAYS = [
    dict(t='Gambe e glutei', k='c', w=['gm', 'sqh', 'gdx', 'gsx'], m=['sq', 'sqm', 'tal'], c=['qdx', 'qsx', 'f4dx', 'f4sx']),
    dict(t='Parte alta e postura', k='c', w=['cw', 'asc', 'gm', 'psc'], m=['fl', 'at', 'ang'], c=['pedx', 'pesx', 'bam', 'res']),
    dict(t='Mobilità e postura', k='f', l=['gm', 'cl', 'asc', 'ang', 'psc', 'at', 'bd', 'gdx', 'gsx', 'res']),
    dict(t='Tutto il corpo', k='c', w=['cs', 'asc', 'sqh', 'gm'], m=['fl', 'sq', 'mc'], c=['cw', 'f4dx', 'f4sx', 'res']),
    dict(t='Addome e schiena', k='c', w=['gm', 'bd', 'asc', 'at'], m=['ag', 'hh', 'bd'], c=['bam', 'gm', 'gp', 'res']),
    dict(t='Cardio a scatti', k='s', w=['cw', 'cs', 'sk', 'sqh'], c=['cw', 'pdx', 'psx', 'res']),
    dict(t='Test e camminata', k='t'),
]
WK = {1: (30, 20), 2: (40, 20), 3: (45, 15), 4: (50, 10)}
SPR = {1: 20, 2: 25, 3: 30, 4: 30}


def build_day(di, week=1):
    d = DAYS[di]; q = []; on, off = WK[week]
    add = lambda ks, ty, s: q.extend(dict(k=k, s=s, ty=ty) for k in ks)
    if d['k'] == 'c':
        add(d['w'], 'warm', 30)
        for _ in range(2):
            for k in d['m']:
                q.append(dict(k=k, s=on, ty='work')); q.append(dict(k='rest', s=off, ty='rest'))
        add(d['c'], 'cool', 30)
    elif d['k'] == 'f':
        add(d['l'], 'flow', 60)
    elif d['k'] == 's':
        add(d['w'], 'warm', 30); x = SPR[week]
        for _ in range(2):
            q.append(dict(k='spr', s=x, ty='work')); q.append(dict(k='rec', s=180 - x, ty='rest'))
        add(d['c'], 'cool', 30)
    else:
        q += [dict(k='tfl', s=60, ty='work'), dict(k='rest', s=30, ty='rest'), dict(k='tsq', s=60, ty='work'),
              dict(k='cam', s=450, ty='flow')]
    assert sum(x['s'] for x in q) == 600, sum(x['s'] for x in q)
    return q


# ---------------- disegno ----------------
def loop_poses(e):
    n = max(1, min(96, round(e['T'] * FPS)))
    Js, ax0 = [], None
    for i in range(n):
        p = pose_at(e['kf'], e['T'] * i / n)
        J = fk(p)
        if e.get('roll'):
            J = rollJ(J, e['roll'])
        if e['lev']:
            J = level(J, *e['lev'])
        if e['anchor'] != 'pel':
            ax = J[e['anchor']][0]
            ax0 = ax if ax0 is None else ax0
            J = {k: v - np.array([ax - ax0, 0, 0]) for k, v in J.items()}
        g = min(J[k][1] - RAD[k] for k in (e['gj'] or ALLG))
        J = {k: v - np.array([0, g - e['lift'] - p.get('jy', 0), 0]) for k, v in J.items()}
        Js.append(J)
    return Js


def rect(d, xy, **kw):
    x0, y0, x1, y1 = xy
    d.rectangle([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], **kw)


def render_loop(e, size=(SW, SH), floor=FLOOR, base=290):
    Js = loop_poses(e)
    th = math.radians(e['view']); ct, st = math.cos(th), math.sin(th)
    xs, ys = [], [e['lift'] + 0.1]
    for J in Js:
        for k, v in J.items():
            if k in RAD:
                r = RAD[k]; xp = v[0] * ct - v[2] * st
                xs += [xp - r, xp + r]; ys.append(v[1] + r)
    J0 = Js[0]
    bed = None
    for pr in e['props']:
        if pr[0] == 'bed':
            bed = (min(J0['rto'][0], J0['lto'][0]) - 0.12, J0['ch'][0] + 0.02)
            xs += [bed[0] * ct, bed[1] * ct]
        if pr[0] == 'wall':
            xs.append(J0[pr[1]][0] * ct + pr[2])
        if pr[0] == 'chair':
            cx_ = J0[pr[1]][0] * ct + pr[2]
            xs += [cx_ - 0.24, cx_ + 0.24]; ys.append(J0[pr[1]][1] + 0.5)
    minx, maxx, maxy = min(xs), max(xs), max(ys)
    sw, sh = size
    s = min(base, (sw - 80) / (maxx - minx), (floor - 50) / maxy)
    ox = sw / 2 - (minx + maxx) / 2 * s
    frames = []
    for J in Js:
        im = Image.new('RGB', (sw * SS, sh * SS), C['bg']); d = ImageDraw.Draw(im)
        X = lambda x: (ox + x * s) * SS
        Y = lambda y: (floor - y * s) * SS
        for pr in e['props']:
            if pr[0] == 'wallbg':
                d.rectangle([X(minx) - 120 * SS, 40 * SS, X(maxx) + 120 * SS, Y(0)], fill=C['wall'])
                d.rectangle([X(minx) - 120 * SS, Y(0) - 12 * SS, X(maxx) + 120 * SS, Y(0)], fill=C['wall2'])
            if pr[0] == 'wall':
                wx = X(J0[pr[1]][0] * ct + pr[2] * ct)
                d.rectangle([wx - 9 * SS, 40 * SS, wx + 9 * SS, Y(0)], fill=C['wall2'])
        d.line([0, Y(0), sw * SS, Y(0)], fill=C['line'], width=3 * SS)
        if e['mat']:
            d.rounded_rectangle([X(minx) - 30 * SS, Y(0) - 3 * SS, X(maxx) + 30 * SS, Y(0) + 9 * SS], radius=6 * SS, fill=C['mat'])
        else:
            cx = X((minx + maxx) / 2); hw = (maxx - minx) * s * 0.45 * SS
            d.ellipse([cx - hw, Y(0) - 6 * SS, cx + hw, Y(0) + 10 * SS], fill=C['shadow'])
        for pr in e['props']:
            if pr[0] == 'chair':
                cx_ = J0[pr[1]][0] * ct + pr[2]; top = J0[pr[1]][1] - RAD.get(pr[1], .05)
                hw = 0.2; bk = pr[3] if len(pr) > 3 else 0
                rect(d, [X(cx_ - hw), Y(top), X(cx_ + hw), Y(top - 0.045)], fill=C['chair'])
                for lx in (cx_ - hw + 0.02, cx_ + hw - 0.04):
                    rect(d, [X(lx), Y(top - 0.045), X(lx + 0.025), Y(0)], fill=C['chair'])
                if bk:
                    bx = cx_ + bk * (hw - 0.01)
                    rect(d, [X(bx - 0.0125), Y(top + 0.45), X(bx + 0.0125), Y(top)], fill=C['chair'])
                    rect(d, [X(min(bx, bx - bk * 0.06)), Y(top + 0.45), X(max(bx, bx - bk * 0.06)), Y(top + 0.3)], fill=C['chair'])
            if pr[0] == 'roll':
                rx = X(J0[pr[1]][0] * ct); rr = 0.045 * s * SS
                d.ellipse([rx - rr * 1.6, Y(0) - 2 * rr, rx + rr * 1.6, Y(0)], fill=C['towel'])
        if bed:
            x0, x1 = X(bed[0] * ct), X(bed[1] * ct)
            d.rectangle([x0, Y(e['lift'] - 0.14), x1, Y(0.06)], fill=C['bed'])
            d.rounded_rectangle([x0, Y(e['lift']), x1, Y(e['lift'] - 0.14)], radius=8 * SS, fill=C['bed2'], outline=C['bed'], width=2 * SS)
            for lx in (x0 + 10 * SS, x1 - 22 * SS):
                d.rectangle([lx, Y(0.06), lx + 12 * SS, Y(0)], fill=C['bed'])
        (draw_fig2 if STILE == 'persona' else draw_fig)(d, J, ct, st, s, ox, floor, e)
        frames.append(im.resize((sw, sh), Image.LANCZOS))
    return frames


def draw_fig(d, J, ct, st, s, ox, floor, e):
    def pr(v):
        return ((ox + (v[0] * ct - v[2] * st) * s) * SS, (floor - v[1] * s) * SS), v[0] * st + v[2] * ct
    items = []

    def seg(a, b, w, col, bias=0.0):
        (pa, da), (pb, db) = pr(J[a]), pr(J[b])
        items.append(((da + db) / 2 + bias, 's', pa, pb, w * s * SS, col))

    def circ(a, r, col, bias=0.0):
        pa, da = pr(J[a]); items.append((da + bias, 'c', pa, None, r * s * SS, col))
    near = 'l' if e['view'] < 0 else 'r'
    for sd in ('r', 'l'):
        col = C['a'] if sd == near else C['b']
        seg('ch', sd + 'sh', .12, C['a'])
        seg(sd + 'sh', sd + 'el', .10, col); seg(sd + 'el', sd + 'wr', .085, col); circ(sd + 'wr', .055, col, .001)
        seg('pel', sd + 'hip', .16, C['a'])
        seg(sd + 'hip', sd + 'kn', .14, col); seg(sd + 'kn', sd + 'an', .11, col); seg(sd + 'an', sd + 'to', .075, col)
    seg('pel', 'mid', .24, C['a']); seg('mid', 'ch', .26, C['a']); seg('ch', 'nk', .09, C['a'])
    seg('rhip', 'lhip', .17, C['hot'], .01)
    hp, hd = pr(J['head'])
    items.append((hd + 0.002, 'h', hp, None, .115 * s * SS, C['a']))
    if any(p[0] == 'towel' for p in e['props']):
        seg('rwr', 'lwr', .05, C['towel'], .02)
    for it in sorted(items, key=lambda x: x[0]):
        _, kind, pa, pb, w, col = it
        if kind == 's':
            d.line([pa, pb], fill=col, width=max(1, int(w)))
            for p in (pa, pb):
                d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=col)
        else:
            d.ellipse([pa[0] - w, pa[1] - w, pa[0] + w, pa[1] + w], fill=col)
            if kind == 'h':
                for eye in ('eyeR', 'eyeL'):
                    ep, ed = pr(J[eye])
                    if ed >= hd - 0.03:
                        r = 0.022 * s * SS
                        d.ellipse([ep[0] - r, ep[1] - r, ep[0] + r, ep[1] + r], fill=C['white'])



# ---------------- persona disegnata (stile più realistico) ----------------
STILE = os.environ.get('STILE', 'omino')
BMI = float(os.environ.get('BMI', '22'))   # indice di massa corporea: peso / altezza²


SESSO = os.environ.get('SESSO', 'uomo')   # 'uomo' o 'donna'


def grasso(bmi):
    """0 = corpo normale (BMI 22 per l'uomo, 20 per la donna), 1 = robusto, sotto zero = magro."""
    if SESSO == 'donna':
        return max(-0.4, min(1.5, (bmi - 20) / 6))
    return max(-0.35, min(1.5, (bmi - 22) / 8))
PC = dict(skin=(236, 188, 156), skin2=(206, 156, 124), hair=(58, 42, 34),
          shirt=(0, 137, 123), shirt2=(0, 104, 94), shorts=(38, 50, 78), shorts2=(28, 36, 58),
          shoe=(245, 246, 248), shoe2=(205, 208, 214), sole=(90, 96, 108), eye=(40, 30, 28), lip=(196, 120, 110))
PCD = dict(PC, hair=(86, 50, 34), shirt=(142, 68, 173), shirt2=(108, 44, 138), shorts=(44, 44, 70), shorts2=(32, 32, 52),
           lip=(206, 100, 118))


def draw_fig2(d, J, ct, st, s, ox, floor, e):
    def pr(v):
        return np.array([(ox + (v[0] * ct - v[2] * st) * s) * SS, (floor - v[1] * s) * SS]), v[0] * st + v[2] * ct
    K = s * SS
    g = grasso(BMI)
    gs = g * 1.6 if g < 0 else g   # sotto il peso normale il corpo si assottiglia di più
    fL, fA, fT = 1 + 0.30 * gs, 1 + 0.28 * gs, 1 + 0.32 * gs   # gambe, braccia, busto
    DN = SESSO == 'donna'
    PC = PCD if DN else globals()['PC']
    if DN:   # donna: braccia più sottili, cosce un po' più piene
        fA *= 0.86; fL *= 1.04
    tv = J['ch'] - J['pel']; tv = tv / max(1e-6, np.linalg.norm(tv))
    fw = np.array([tv[1], -tv[0], 0.0])                       # davanti alla pancia
    items = []
    G = [0.0]   # profondità del gruppo (una parte del corpo si disegna tutta insieme)
    n_ = [0]

    def dep(*ks):
        return sum(pr(J[k])[1] for k in ks) / len(ks)

    def pt(a, b, u):
        return J[a] + (J[b] - J[a]) * u

    def cap(pa, pb, r0, r1, col):
        n_[0] += 1
        items.append((G[0], n_[0], pr(pa)[0], pr(pb)[0], r0 * K, r1 * K, col))

    def seg(a, b, r0, r1, col, u0=0.0, u1=1.0):
        cap(pt(a, b, u0), pt(a, b, u1), r0, r1, col)
    near = 'l' if e['view'] < 0 else 'r'
    for sd in ('r', 'l'):
        n = sd == near
        sk, sh_, so = (PC['skin'], PC['shirt'], PC['shorts']) if n else (PC['skin2'], PC['shirt2'], PC['shorts2'])
        sw_ = PC['shoe'] if n else PC['shoe2']
        G[0] = dep(sd + 'hip', sd + 'kn', sd + 'an')
        seg(sd + 'kn', sd + 'an', .052 * fL, .062 * fL, sk, 0, .3)
        seg(sd + 'kn', sd + 'an', .062 * fL, .036 * (1 + .15 * g), sk, .3, 1)
        seg(sd + 'hip', sd + 'kn', .080 * fL, .054 * fL, sk)
        seg(sd + 'hip', sd + 'kn', .084 * fL, .066 * fL, so, 0, .45)
        if DN:   # leggings fino a metà polpaccio
            seg(sd + 'hip', sd + 'kn', .086 * fL, .058 * fL, so)
            seg(sd + 'kn', sd + 'an', .058 * fL, .052 * fL, so, 0, .45)
        an, to = J[sd + 'an'], J[sd + 'to']
        heel = an - (to - an) * 0.22; dn = np.array([0, -0.028, 0])
        cap(heel + dn, to + dn, .022, .02, PC['sole'])
        cap(heel, to, .046, .036, sw_)
        G[0] = dep(sd + 'sh', sd + 'el', sd + 'wr') + (0.002 if n else -0.002)
        seg(sd + 'el', sd + 'wr', .040 * fA, .030 * (1 + .1 * g), sk)
        w = J[sd + 'wr']; u = w - J[sd + 'el']; hand = w + u / max(1e-6, np.linalg.norm(u)) * 0.05
        cap(w, hand, .034, .03, sk)
        seg(sd + 'sh', sd + 'el', .053 * fA, .040 * fA, sk)
        seg(sd + 'sh', sd + 'el', .066 * fA, .056 * fA, sh_, 0, .42)
    G[0] = dep('pel', 'mid', 'ch')
    seg('rhip', 'lhip', (.105 if DN else .095) * fT, (.105 if DN else .095) * fT, PC['shorts'])
    cap(J['pel'] + (J['mid'] - J['pel']) * -0.1, J['mid'], .108 * fT, .1 * fT, PC['shorts'])
    if DN:   # fianchi e glutei più tondi
        cap(J['pel'] - fw * (.03 + .04 * max(g, 0)), J['pel'] - fw * .03 + tv * .05, .1 * fT, .085 * fT, PC['shorts'])
    elif g > 0:   # glutei un po' più pieni
        cap(J['pel'] - fw * .04 * g, J['pel'] - fw * .04 * g + tv * .05, .1 * fT, .09 * fT, PC['shorts'])
    for sd in ('r', 'l'):
        if sd != near:
            seg('ch', sd + 'sh', .07 * fA, .06 * fA, PC['shirt2'])
    if DN:   # vita più stretta
        seg('pel', 'mid', .102 * fT, .09 * fT, PC['shirt'], .35, 1)
        seg('mid', 'ch', .09 * fT, .108 * (1 + .2 * g), PC['shirt'])
    else:
        seg('pel', 'mid', .104 * fT, .102 * fT, PC['shirt'], .35, 1)
        seg('mid', 'ch', .102 * fT, .125 * (1 + .2 * g), PC['shirt'])
    if g > 0:   # pancia: sporge in avanti, più in basso del petto (meno nella donna)
        bc = J['pel'] + (J['mid'] - J['pel']) * 0.8 + fw * 0.085 * g * (.6 if DN else 1)
        cap(bc - tv * .05, bc + tv * .08, .095 * (1 + .3 * g), .085 * (1 + .3 * g), PC['shirt'])
        cap(J['pel'] + tv * .06 + fw * .03 * g, bc - tv * .04, .1 * fT, .1 * (1 + .3 * g), PC['shirt'])
    if DN:   # seno
        bp = J['ch'] - tv * .07 + fw * .045
        cap(bp - tv * .025, bp + tv * .02, .062 * (1 + .25 * max(g, 0)), .06 * (1 + .25 * max(g, 0)), PC['shirt'])
    seg('ch', near + 'sh', .07 * fA, .06 * fA, PC['shirt'])
    nkf = .85 if DN else 1
    seg('ch', 'nk', .045 * nkf * (1 + .35 * g), .042 * nkf * (1 + .35 * g), PC['skin'], .4, 1.25)
    if any(p[0] == 'towel' for p in e['props']):
        G[0] = dep('rwr', 'lwr') + 0.01
        seg('rwr', 'lwr', .028, .028, C['towel'])
    G[0] = pr(J['head'])[1] + 0.003
    items.append((G[0], 10 ** 6, None, None, .108 * K, 0, 'head'))
    hd_ = pr(J['head'])[1]
    for it in sorted(items, key=lambda x: (x[0], x[1])):
        _, _, a2, b2, r0, r1, col = it
        if col == 'head':
            hc = J['head']
            upv = hc - J['nk']; upv /= np.linalg.norm(upv)
            fv = (J['eyeR'] + J['eyeL']) / 2 - hc; fv -= upv * fv.dot(upv); fv /= max(1e-6, np.linalg.norm(fv))
            side = np.cross(upv, fv)
            P2 = lambda v: pr(v)[0]
            r = r0
            hh = P2(hc - fv * 0.014 + upv * 0.012)
            if DN:   # coda di cavallo dietro la testa
                for u0, u1, ra, rb in ((0.0, 0.5, .045, .04), (0.5, 1.0, .04, .02)):
                    a0 = hc - fv * (0.1 + 0.05 * u0) + upv * (0.03 - 0.2 * u0)
                    a1 = hc - fv * (0.1 + 0.05 * u1) + upv * (0.03 - 0.2 * u1)
                    pa, pb = P2(a0), P2(a1); v_ = pb - pa; L2 = np.linalg.norm(v_)
                    if L2 > 1e-6:
                        nr = np.array([-v_[1], v_[0]]) / L2
                        d.polygon([tuple(pa + nr * ra * K), tuple(pb + nr * rb * K), tuple(pb - nr * rb * K), tuple(pa - nr * ra * K)], fill=PC['hair'])
                    d.ellipse([pa[0] - ra * K, pa[1] - ra * K, pa[0] + ra * K, pa[1] + ra * K], fill=PC['hair'])
                hb = P2(hc - fv * 0.03 - upv * 0.01)
                d.ellipse([hb[0] - r * 1.06, hb[1] - r * 1.1, hb[0] + r * 1.06, hb[1] + r * 1.1], fill=PC['hair'])
            d.ellipse([hh[0] - r * 1.04, hh[1] - r * 1.04, hh[0] + r * 1.04, hh[1] + r * 1.04], fill=PC['hair'])
            f = P2(hc + fv * 0.01 - upv * 0.008)
            d.ellipse([f[0] - r * .93, f[1] - r * .93, f[0] + r * .93, f[1] + r * .93], fill=PC['skin'])
            if g > 0:   # guance e mento più pieni
                ch_ = P2(hc + fv * 0.035 - upv * 0.055); cr = r * (.5 + .12 * g)
                d.ellipse([ch_[0] - cr, ch_[1] - cr * .8, ch_[0] + cr, ch_[1] + cr * .8], fill=PC['skin'])
            fr = P2(hc + upv * 0.07 + fv * 0.025)
            d.ellipse([fr[0] - r * .55, fr[1] - r * .3, fr[0] + r * .55, fr[1] + r * .3], fill=PC['hair'])
            zs = 1 if pr(hc + side * 0.1)[1] > pr(hc - side * 0.1)[1] else -1
            ear = P2(hc - fv * 0.012 + side * zs * 0.09)
            if not DN:
                d.ellipse([ear[0] - r * .17, ear[1] - r * .25, ear[0] + r * .17, ear[1] + r * .25], fill=PC['skin2'])
            nose = P2(hc + fv * 0.1 - upv * 0.012)
            d.ellipse([nose[0] - r * .15, nose[1] - r * .15, nose[0] + r * .15, nose[1] + r * .15], fill=PC['skin'])
            for z in (1, -1):
                ev = hc + fv * 0.07 + upv * 0.015 + side * z * 0.038
                ep, ed = pr(ev)
                if ed >= hd_ - 0.01:
                    rr = 0.011 * K
                    d.ellipse([ep[0] - rr, ep[1] - rr * 1.3, ep[0] + rr, ep[1] + rr * 1.3], fill=PC['eye'])
                    if DN:   # ciglia
                        d.line([ep[0] - rr * 1.5, ep[1] - rr * 1.5, ep[0] + rr * 1.5, ep[1] - rr * 1.9], fill=PC['eye'], width=max(1, int(rr * .6)))
            m = P2(hc + fv * 0.078 - upv * 0.05)
            d.ellipse([m[0] - r * .14, m[1] - r * .05, m[0] + r * .14, m[1] + r * .05], fill=PC['lip'])
            continue
        v = b2 - a2; L_ = np.linalg.norm(v)
        if L_ > 1e-6:
            nrm = np.array([-v[1], v[0]]) / L_
            d.polygon([tuple(a2 + nrm * r0), tuple(b2 + nrm * r1), tuple(b2 - nrm * r1), tuple(a2 - nrm * r0)], fill=col)
        d.ellipse([a2[0] - r0, a2[1] - r0, a2[0] + r0, a2[1] + r0], fill=col)
        d.ellipse([b2[0] - r1, b2[1] - r1, b2[0] + r1, b2[1] + r1], fill=col)


# ---------------- foglio di prova ----------------
def sheet(out, keys=None, tw=300, th_=250, base=110):
    keys = keys or list(EX)
    cols = 8; rows = math.ceil(len(keys) * 2 / cols)
    img = Image.new('RGB', (cols * tw, rows * th_), C['bg']); d = ImageDraw.Draw(img); f = FS(18)
    for i, k in enumerate(keys):
        e = EX[k]
        fr = render_loop(e, size=(tw, th_), floor=th_ - 30, base=base)
        for j, idx in enumerate((0, len(fr) * 2 // 5 if len(fr) > 1 else 0)):
            n = i * 2 + j; x, y = (n % cols) * tw, (n // cols) * th_
            img.paste(fr[idx], (x, y)); d.text((x + 8, y + 6), k, font=f, fill=C['hot'])
            d.rectangle([x, y, x + tw - 1, y + th_ - 1], outline=C['line'])
    img.save(out)


# ---------------- audio ----------------
def tts(text):
    os.makedirs(VCACHE, exist_ok=True)
    p = os.path.join(VCACHE, hashlib.md5(text.encode()).hexdigest()[:14] + '.wav')
    if not os.path.exists(p):
        tmp = p + '.%d.tmp.wav' % os.getpid()
        subprocess.run([sys.executable, '-m', 'piper', '-m', VOICE, '-f', tmp], input=text.encode(), check=True,
                       capture_output=True)
        os.replace(tmp, p)
    with wave.open(p) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        assert w.getframerate() == SR
    return a * 0.95


def tone(f, dur, vol=0.3):
    t = np.arange(int(SR * dur)) / SR
    env = np.minimum(1, np.minimum(t / 0.01, (dur - t) / 0.06))
    return (vol * np.sin(2 * np.pi * f * t) * env).astype(np.float32)


# ---------------- video del giorno ----------------
PH = dict(warm=('Riscaldamento', 'warm'), work=('Lavoro', 'hot'), rest=('Pausa', 'rest'),
          cool=('Defaticamento', 'warm'), flow=('Movimento continuo', 'warm'))


def wrap(d, text, f, width):
    words, lines, cur = text.split(), [], ''
    for w_ in words:
        t = (cur + ' ' + w_).strip()
        if d.textlength(t, font=f) <= width:
            cur = t
        else:
            lines.append(cur); cur = w_
    if cur:
        lines.append(cur)
    return lines


def fmt(s):
    s = max(0, int(math.ceil(s - 1e-6))); return '%d:%02d' % (s // 60, s % 60)


def day(di, out, week=1):
    q = build_day(di, week); D = DAYS[di]; dl = ('Settimana %d · ' % week if week > 1 else '') + 'Giorno %d · %s' % (di + 1, D['t'])
    INTRO, OUTRO = 8, 5
    tl, t = [], INTRO
    for i, x in enumerate(q):
        nxt = q[i + 1] if i + 1 < len(q) else None
        x = dict(x, t0=t, t1=t + x['s'], i=i, nxt=nxt)
        x['anim'] = (nxt['k'] if nxt else 'res') if x['k'] == 'rest' else x['k']
        tl.append(x); t += x['s']
    total = INTRO + 600 + OUTRO
    cache = {}

    def frames_of(k):
        if k not in cache:
            cache[k] = render_loop(EX[k])
        return cache[k]

    fT, fN, fS, fB, fR = FB(50), FB(150), FS(22), FS(24), FR(24)

    def base(pill, pcol, title, cue, nxt_txt, cur):
        im = Image.new('RGB', (W, H), C['bg']); d = ImageDraw.Draw(im)
        x0 = 810
        d.text((x0, 34), dl, font=fS, fill=C['mut'])
        pw = d.textlength(pill, font=fB) + 36
        d.rounded_rectangle([x0, 76, x0 + pw, 118], radius=21, fill=C[pcol])
        d.text((x0 + 18, 84), pill, font=fB, fill=C['white'])
        y = 140
        for ln in wrap(d, title, fT, 440)[:2]:
            d.text((x0, y), ln, font=fT, fill=C['ink']); y += 60
        y += 10
        for ln in wrap(d, cue, fR, 440)[:6]:
            if y > 420:
                break
            d.text((x0, y), ln, font=fR, fill=C['ink']); y += 33
        if nxt_txt:
            d.text((x0, 612), nxt_txt, font=fS, fill=C['mut'])
        xs, wd = 40, 1020
        for x in tl:
            a = xs + x['t0'] - INTRO
            a, b = xs + (x['t0'] - INTRO) / 600 * wd, xs + (x['t1'] - INTRO) / 600 * wd
            col = C[PH[x['ty']][1]]
            if cur is not None and x['i'] < cur:
                col = tuple(int(c + (255 - c) * 0.7) for c in col)
            d.rounded_rectangle([a + 1, 668, b - 1, 682], radius=4, fill=col)
        return im

    bases = {}

    def base_for(seg):
        key = seg['i'] if seg else ('intro' if seg is None else 'outro')
        return key

    first = tl[0]
    intro_img = base('Preparati', 'ink', D['t'], 'Primo esercizio: %s. %s' % (EX[first['k']]['name'], EX[first['k']]['cue']),
                     'Si parte tra poco', 0)
    outro_img = base('Fatto!', 'hot', 'Ottimo lavoro!', "10 minuti completati. Bevi un bicchiere d'acqua.", '', len(tl))
    for x in tl:
        e = EX.get(x['k'])
        if x['k'] == 'rest':
            n = EX[x['nxt']['k']] if x['nxt'] else EX['res']
            pill, title, cue = 'Pausa', 'Prossimo: ' + n['name'], n['cue']
        else:
            pill = PH[x['ty']][0]
            if di == 6 and x['ty'] == 'work': pill = 'Test'
            if di == 6 and x['ty'] == 'flow': pill = 'Camminata'
            if x['k'] == 'spr': pill = 'Scatto'
            if x['k'] == 'rec': pill = 'Recupero'
            title, cue = e['name'], e['cue']
        nx = x['nxt']
        nt = ('Poi: %s · %d″' % (EX[nx['k']]['name'] if nx['k'] != 'rest' else 'Pausa', nx['s'])) if nx else 'Ultimo esercizio'
        bases[x['i']] = base(pill, PH[x['ty']][1], title, cue, nt, x['i'])
    # audio
    aud = np.zeros(int(SR * (total + 1)), dtype=np.float32)

    def put(ts, a):
        i0 = int(ts * SR); i1 = min(len(aud), i0 + len(a)); aud[i0:i1] += a[:i1 - i0]
    put(0.3, tts('Giorno %d: %s. Si parte tra pochi secondi. Primo esercizio: %s.' % (di + 1, D['t'], EX[first['k']]['tts'])))
    for k in (3, 2, 1):
        put(INTRO - k, tone(880, 0.12))
    for x in tl:
        put(x['t0'], tone(990, 0.35, 0.35) if x['ty'] == 'work' else tone(660, 0.25))
        if x['k'] == 'rest':
            n = EX[x['nxt']['k']] if x['nxt'] else EX['res']
            txt = 'Pausa. Prossimo: %s.' % n['tts']
        elif x['ty'] in ('work', 'flow') and x['s'] >= 60 and x['k'] not in ('spr',):
            txt = '%s. %s.' % (EX[x['k']]['tts'], 'Un minuto' if x['s'] == 60 else '%d secondi' % x['s'])
        else:
            txt = EX[x['k']]['tts'] + '.'
        put(x['t0'] + 0.45, tts(txt))
        if x['s'] >= 10:
            for k in (3, 2, 1):
                put(x['t1'] - k, tone(880, 0.12))
        if x['k'] == 'cam':
            put(x['t0'] + x['s'] / 2, tts('Metà camminata. Continua così.'))
    put(INTRO + 600, tone(1046, 0.7, 0.35))
    put(INTRO + 600.8, tts('Fatto! Dieci minuti completati. Ottimo lavoro.'))
    aud = np.clip(aud, -1, 1)
    wav = out + '.wav'
    with wave.open(wav, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((aud * 32767).astype(np.int16).tobytes())
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS),
           '-i', '-', '-i', wav, '-c:v', 'libx264', '-preset', 'veryfast', '-tune', 'animation', '-crf', '27',
           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '96k', '-shortest', '-movflags', '+faststart', out]
    pp = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    seg_i = 0
    for fi in range(int(total * FPS)):
        t = fi / FPS
        if t < INTRO:
            img = intro_img.copy(); fr = frames_of(first['k']); rel = t; left = INTRO - t; colr = C['ink']; tt = 0
        elif t >= INTRO + 600:
            img = outro_img.copy(); fr = frames_of('res'); rel = t; left = 0; colr = C['ink']; tt = 600
        else:
            while tl[seg_i]['t1'] <= t:
                seg_i += 1
            x = tl[seg_i]; img = bases[x['i']].copy(); fr = frames_of(x['anim']); rel = t - x['t0']
            left = x['t1'] - t; colr = C[PH[x['ty']][1]]; tt = t - INTRO
        e = EX[x['anim']] if INTRO <= t < INTRO + 600 else (EX[first['k']] if t < INTRO else EX['res'])
        img.paste(fr[int((rel % e['T']) / e['T'] * len(fr)) % len(fr)], (0, 0))
        d = ImageDraw.Draw(img)
        d.text((805, 425), fmt(left) if t < INTRO + 600 else '10:00', font=fN, fill=colr)
        mx = 40 + tt / 600 * 1020
        d.rectangle([mx - 2, 662, mx + 2, 688], fill=C['ink'])
        d.text((1080, 664), '%s / 10:00' % fmt(tt), font=fS, fill=C['mut'])
        pp.stdin.write(img.tobytes())
    pp.stdin.close(); pp.wait()
    os.remove(wav)


if __name__ == '__main__':
    if sys.argv[1] == 'sheet':
        sheet(sys.argv[2], sys.argv[3].split(',') if len(sys.argv) > 3 else None,
              *(int(v) for v in sys.argv[4:7]))
    else:
        day(int(sys.argv[2]) - 1, sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 1)
