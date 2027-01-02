#!/usr/bin/env python3
"""Crea library.json e le clip animate (clip/ID.mp4 + clip/ID.jpg) dagli esercizi di video.py.

Uso:  python3 libreria.py CARTELLA_LIBRERIA [solo_nuove]
Con "solo_nuove" rifà solo le clip che mancano.
"""
import sys, os, json, subprocess, datetime, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video as V
import piano as PI

IG = 'https://www.instagram.com/capitanforma/'
R = lambda c: 'https://www.instagram.com/reel/%s/' % c
WEB = dict(
    nhs_wwl=('NHS Wrightington, Wigan and Leigh: esercizi collo e schiena alta', 'https://www.wwl.nhs.uk/media/.leaflets/657835a18e50d7.90662950.pdf'),
    nhs_cuh=('NHS Cambridge University Hospitals: mobilità della schiena', 'https://www.cuh.nhs.uk/patient-information/back-mobility-exercises'),
    nhs_tims=('NHS TIMS: mal di schiena alta', 'https://www.tims.nhs.uk/wp-content/uploads/2024/08/TIMS-Managing-Thoracic-Back-Pain-July-2024.pdf'),
    chcp=('NHS CHCP: mal di schiena alta', 'https://www.chcpmsk.org.uk/uploads/resource/document/123/New_onset_of_upper_back_pain_-_MODERATE.pdf'),
    harvard=('Harvard Health', 'https://www.health.harvard.edu/exercise-and-fitness/effective-exercises-for-building-a-strong-back'),
    mayo=('Mayo Clinic', 'https://www.mayoclinic.org/healthy-lifestyle/fitness/in-depth/core-strength/art-20546851'),
    cleveland=('Cleveland Clinic', 'https://health.clevelandclinic.org/best-core-exercises'),
    ace=('ACE Fitness', 'https://www.acefitness.org/resources/everyone/exercise-library/49/glute-bridge'),
    cuny=('CUNY, guida al fitness a casa', 'https://pressbooks.cuny.edu/homefitness/chapter/bodyweight-exercise-for-beginners'),
    kaiser=('Kaiser Permanente', 'https://healthy.kaiserpermanente.org/health-wellness/healtharticle.7-simple-exercises-you-can-do-at-home'),
    gundersen=('Gundersen Health', 'https://www.gundersenhealth.org/health-wellness/move/bodyweight-exercises-to-try-at-home'),
)
# id: (zone, tipo, fonte, data di aggiunta)
META = {
    'gm': (['schiena', 'mobilità'], 'mobilità', IG, '2026-12-05'),
    'cl': (['collo', 'postura'], 'forza', IG, '2026-12-05'),
    'asc': (['spalle', 'mobilità'], 'mobilità', IG, '2026-12-05'),
    'ang': (['spalle', 'postura'], 'mobilità', IG, '2026-12-05'),
    'psc': (['spalle', 'parte alta'], 'forza', IG, '2026-12-05'),
    'at': (['schiena', 'postura'], 'forza', IG, '2026-12-05'),
    'bd': (['addome', 'schiena'], 'forza', IG, '2026-12-05'),
    'sq': (['gambe', 'glutei'], 'forza', IG, '2026-12-05'),
    'sqh': (['gambe'], 'riscaldamento', IG, '2026-12-05'),
    'sqm': (['gambe'], 'forza', IG, '2026-12-05'),
    'tal': (['polpacci'], 'forza', R('DgnHmCdOf7c'), '2026-12-05'),
    'fl': (['petto', 'braccia', 'parte alta'], 'forza', R('DgxB3ByIfjF'), '2026-12-05'),
    'mc': (['addome', 'cardio'], 'cardio', IG, '2026-12-05'),
    'ag': (['addome'], 'forza', IG, '2026-12-05'),
    'hh': (['addome'], 'forza', IG, '2026-12-05'),
    'gdx': (['ginocchia', 'gambe'], 'forza', R('DgpQO2-O7KB'), '2026-12-05'),
    'gsx': (['ginocchia', 'gambe'], 'forza', R('DgpQO2-O7KB'), '2026-12-05'),
    'spr': (['cardio'], 'cardio', IG, '2026-12-05'),
    'cam': (['cardio'], 'cardio', IG, '2026-12-05'),
    'tfl': (['parte alta'], 'test', IG, '2026-12-05'),
    'tsq': (['gambe'], 'test', IG, '2026-12-05'),
    'cs': (['cardio'], 'riscaldamento', None, '2026-12-05'),
    'sk': (['cardio'], 'riscaldamento', None, '2026-12-05'),
    'cw': (['cardio'], 'riscaldamento', None, '2026-12-05'),
    'rec': (['cardio'], 'recupero', None, '2026-12-05'),
    'qdx': (['gambe'], 'allungamento', None, '2026-12-05'),
    'qsx': (['gambe'], 'allungamento', None, '2026-12-05'),
    'f4dx': (['glutei'], 'allungamento', None, '2026-12-05'),
    'f4sx': (['glutei'], 'allungamento', None, '2026-12-05'),
    'pedx': (['petto'], 'allungamento', None, '2026-12-05'),
    'pesx': (['petto'], 'allungamento', None, '2026-12-05'),
    'pdx': (['polpacci'], 'allungamento', None, '2026-12-05'),
    'psx': (['polpacci'], 'allungamento', None, '2026-12-05'),
    'bam': (['schiena'], 'allungamento', None, '2026-12-05'),
    'gp': (['schiena'], 'allungamento', None, '2026-12-05'),
    'res': (['respiro'], 'recupero', None, '2026-12-05'),
    # nuovi dal profilo
    'cel': (['schiena', 'gambe', 'mobilità'], 'mobilità', R('Dg2IawdoQxs'), '2026-12-12'),
    'bdx': (['gambe', 'glutei'], 'forza', R('Dg2tp7bI4eX'), '2026-12-12'),
    'bsx': (['gambe', 'glutei'], 'forza', R('Dg2tp7bI4eX'), '2026-12-12'),
    'adx': (['ginocchia'], 'forza', R('DgmzxqJO6ph'), '2026-12-12'),
    'asx': (['ginocchia'], 'forza', R('DgmzxqJO6ph'), '2026-12-12'),
    'edx': (['ginocchia', 'gambe'], 'forza', R('Dgu4prZoi4T'), '2026-12-12'),
    'esx': (['ginocchia', 'gambe'], 'forza', R('Dgu4prZoi4T'), '2026-12-12'),
    'sj': (['gambe', 'cardio'], 'cardio', R('Dgualw0OohV'), '2026-12-12'),
    'plk': (['addome'], 'forza', R('Dgr6N8yuGAm'), '2026-12-12'),
    'bur': (['tutto il corpo', 'cardio'], 'cardio', R('DgzmMMJI5Yj'), '2026-12-12'),
    'jj': (['cardio'], 'cardio', R('DgzmMMJI5Yj'), '2026-12-12'),
    'cob': (['schiena', 'mobilità'], 'mobilità', R('Dgp2RTcul2D'), '2026-12-12'),
    'ndx': (['schiena', 'gambe'], 'mobilità', R('Dgp2RTcul2D'), '2026-12-12'),
    'nsx': (['schiena', 'gambe'], 'mobilità', R('Dgp2RTcul2D'), '2026-12-12'),
    'hdx': (['glutei', 'schiena'], 'forza', R('Dgp2RTcul2D'), '2026-12-12'),
    'hsx': (['glutei', 'schiena'], 'forza', R('Dgp2RTcul2D'), '2026-12-12'),
    # nuovi dal web
    'pon': (['glutei', 'schiena'], 'forza', 'ace', '2026-12-12'),
    'pldx': (['addome'], 'forza', 'harvard', '2026-12-12'),
    'plsx': (['addome'], 'forza', 'harvard', '2026-12-12'),
    'sup': (['schiena'], 'forza', 'mayo', '2026-12-12'),
    'db': (['addome'], 'forza', 'cleveland', '2026-12-12'),
    'cldx': (['glutei', 'ginocchia'], 'forza', 'cleveland', '2026-12-12'),
    'clsx': (['glutei', 'ginocchia'], 'forza', 'cleveland', '2026-12-12'),
    'fm': (['petto', 'braccia', 'parte alta'], 'forza', 'cuny', '2026-12-12'),
    'aff': (['gambe', 'glutei'], 'forza', 'kaiser', '2026-12-12'),
    'sed': (['gambe', 'ginocchia'], 'forza', 'cuny', '2026-12-12'),
    'ga': (['cardio'], 'cardio', 'gundersen', '2026-12-12'),
    # nuovi da altri profili Instagram (15 dicembre 2026)
    'gg': (['addome', 'cardio'], 'cardio', ('Dr. Godric', R('Dg2sVGetzug')), '2026-12-15'),
    'scm': (['addome', 'cardio'], 'cardio', ('Dr. Godric', R('Dg6hTxksoYU')), '2026-12-15'),
    'gsd': (['addome'], 'forza', ('Dr. Godric', R('Dg4OV_Btryc')), '2026-12-15'),
    'cal': (['glutei', 'gambe'], 'forza', ('Dr. Godric', R('Dg6hTxksoYU')), '2026-12-15'),
    'gad': (['addome'], 'forza', ('Corpo Sostenibile', R('DgM84aqsVGM')), '2026-12-15'),
    'fg': (['petto', 'braccia', 'parte alta'], 'forza', ('Lok Ram', R('Dg6cT-RI68b')), '2026-12-15'),
    'fp': (['spalle', 'braccia', 'parte alta'], 'forza', ('Lok Ram', R('DgytIcWIj-W')), '2026-12-15'),
    # dalla lettura completa dei 3 profili (15 dicembre 2026)
    'cls': (['addome', 'cardio'], 'cardio', ('Lok Ram', R('DcfKjMZzrB7')), '2026-12-15'),
    'bsg': (['addome', 'cardio'], 'cardio', ('Lok Ram', R('DbGKH0Qz3fC')), '2026-12-15'),
    'ttg': (['addome', 'schiena'], 'forza', ('Corpo Sostenibile', R('DdOTBu9iuaq')), '2026-12-15'),
    'cbi': (['addome'], 'forza', ('Lok Ram', R('DfqpU0BhD30')), '2026-12-15'),
    'tru': (['addome'], 'forza', ('Lok Ram', R('DfqpU0BhD30')), '2026-12-15'),
    'ssd': (['gambe', 'glutei', 'cardio'], 'cardio', ('Lok Ram', R('DVsAQBtEy4m')), '2026-12-15'),
    'gtp': (['tutto il corpo', 'addome'], 'forza', ('Dr. Godric', R('DEnHfuNNzLd')), '2026-12-15'),
    'sfb': (['addome'], 'forza', ('Lok Ram', R('DZKCq-1RqoJ')), '2026-12-15'),
    'gbg': (['addome', 'cardio'], 'cardio', ('Lok Ram', R('DXM3oaJE4Hx')), '2026-12-15'),
    'cqz': (['glutei', 'schiena'], 'forza', ('Lok Ram', R('DV46bIukc6Z')), '2026-12-15'),
    'bfe': (['glutei', 'schiena'], 'allungamento', ('Lok Ram', R('DWiioSQkcQA')), '2026-12-15'),
    'aig': (['gambe', 'addome'], 'allungamento', ('Lok Ram', R('DWiioSQkcQA')), '2026-12-15'),
    'amu': (['spalle', 'postura'], 'allungamento', ('Kivenro', R('Dd9_MPYtbMl')), '2026-12-25'),
    'sse': (['schiena', 'postura'], 'allungamento', ('Kivenro', R('DXXB4HTjaNJ')), '2026-12-25'),
    'cag': (['gambe', 'schiena', 'spalle'], 'allungamento', ('Kivenro', R('DUOXA_BjZHE')), '2026-12-25'),
    'fab': (['gambe', 'anche'], 'allungamento', ('Kivenro', R('DN9AM4xDfWb')), '2026-12-25'),
    'pav': (['gambe', 'schiena'], 'allungamento', ('Kivenro', R('DYw0oHsN3Jc')), '2026-12-25'),
    'pag': (['gambe', 'schiena'], 'allungamento', ('Kivenro', R('DWCAUSzDKoc')), '2026-12-25'),
    'pic': (['glutei', 'anche'], 'allungamento', ('Kivenro', R('DdJleF-t94w')), '2026-12-25'),
    'tsd': (['schiena', 'glutei'], 'allungamento', ('Kivenro', R('DVrRPQNja1x')), '2026-12-25'),
    'afl': (['gambe', 'anche'], 'allungamento', ('Kivenro', R('DN9AM4xDfWb')), '2026-12-25'),
    'bic': (['spalle'], 'allungamento', ('Kivenro', R('DAJcH_Io1yY')), '2026-12-25'),
    'gmu': (['schiena', 'postura'], 'forza', ('Marco Sergi', R('DcZD2D-MFTH')), '2026-12-25'),
    'pol': (['spalle', 'postura'], 'mobilità', ('Marco Sergi', R('DcZD2D-MFTH')), '2026-12-25'),
    'mid': (['spalle', 'postura'], 'allungamento', ('Marco Sergi', R('DcZD2D-MFTH')), '2026-12-25'),
    'tin': (['glutei', 'spalle', 'postura'], 'forza', ('Marco Sergi', R('DcZD2D-MFTH')), '2026-12-25'),
    'ago': (['schiena', 'mobilità'], 'mobilità', ('Marco Sergi', R('DfhVc6yIT6q')), '2026-12-25'),
    # lettura completa di _markour_ (1573 video) e mentafitcoach (24 video), 26 dicembre 2026
    'mnt': (['collo', 'postura'], 'forza', ('Marco Sergi', R('DQ6scFwDN2-')), '2026-12-26'),
    'rbt': (['addome', 'schiena', 'postura'], 'forza', ('Marco Sergi', R('DBBghtuoc2s')), '2026-12-26'),
    'smr': (['addome', 'postura'], 'forza', ('Marco Sergi', R('DBBghtuoc2s')), '2026-12-26'),
    'rra': (['addome'], 'forza', ('Marco Sergi', R('DBBghtuoc2s')), '2026-12-26'),
    'bar': (['addome'], 'forza', ('Marco Sergi', R('DGf9KNdITVm')), '2026-12-26'),
    'cri': (['addome'], 'forza', ('Marco Sergi', R('DHlVFYAIImn')), '2026-12-26'),
    'cru': (['addome'], 'forza', ('Marco Sergi', R('DHlVFYAIImn')), '2026-12-26'),
    'sgdx': (['gambe', 'glutei'], 'forza', ('Marco Sergi', R('DG597a-I0gg')), '2026-12-26'),
    'sgsx': (['gambe', 'glutei'], 'forza', ('Marco Sergi', R('DG597a-I0gg')), '2026-12-26'),
    'idr': (['glutei', 'anche'], 'forza', ('Marco Sergi', R('DG597a-I0gg')), '2026-12-26'),
    'p1g': (['glutei', 'schiena'], 'forza', ('Marco Sergi', R('DG597a-I0gg')), '2026-12-26'),
    's90': (['glutei', 'anche'], 'allungamento', ('Marco Sergi', R('DHdG4McMVmc')), '2026-12-26'),
    'pgi': (['addome', 'spalle'], 'forza', ('Marco Sergi', R('DOQpwK1DC8k')), '2026-12-26'),
    'cuc': (['spalle', 'schiena', 'postura'], 'allungamento', ('Marco Sergi', R('DN5etCajCC0')), '2026-12-26'),
    'cnc': (['anche', 'mobilità'], 'mobilità', ('Marco Sergi', R('C3Kyl_jolz8')), '2026-12-26'),
    'pin': (['glutei', 'schiena', 'spalle'], 'forza', ('spingere_forte', R('DhnO_XQoqim')), '2027-01-01'),
    'rno': (['gambe', 'ginocchia'], 'forza', ('spingere_forte', R('DhiPgS-o_oa')), '2027-01-01'),
    'fty': (['petto', 'spalle', 'braccia'], 'forza', ('spingere_forte', R('DhivYsZo9JZ')), '2027-01-01'),
    'ftv': (['petto', 'braccia'], 'forza', ('spingere_forte', R('DhaDX73IJh_')), '2027-01-01'),
    'eqdx': (['gambe', 'polpacci'], 'equilibrio', ('spingere_forte', R('DhccybGodix')), '2027-01-01'),
    'eqsx': (['gambe', 'polpacci'], 'equilibrio', ('spingere_forte', R('DhccybGodix')), '2027-01-01'),
    'fadx': (['anche', 'postura'], 'allungamento', ('spingere_forte', R('DhnJHI9oKM3')), '2027-01-01'),
    'fasx': (['anche', 'postura'], 'allungamento', ('spingere_forte', R('DhnJHI9oKM3')), '2027-01-01'),
    'sqp': (['gambe', 'anche', 'mobilità'], 'mobilità', ('spingere_forte', R('DhZU5kOotTb')), '2027-01-01'),
    'hts': (['glutei', 'gambe'], 'forza', ('kaliworkouten', R('DhaonVesNl4')), '2027-01-01'),
    'fdi': (['braccia', 'petto'], 'forza', ('kaliworkouten', R('DhZZ10JRDSC')), '2027-01-01'),
    'ors': (['tutto il corpo', 'spalle'], 'forza', ('kaliworkouten', R('DhYELsFx-hE')), '2027-01-01'),
    'val': (['addome'], 'forza', ('kaliworkouten', R('DhD0F-mxHen')), '2027-01-01'),
    'trg': (['addome'], 'forza', ('kaliworkouten', R('DhD0F-mxHen')), '2027-01-01'),
    'tcp': (['addome'], 'forza', ('kaliworkouten', R('DhD0F-mxHen')), '2027-01-01'),
    'cfdx': (['addome'], 'forza', ('kaliworkouten', R('DgWHvdfRQkO')), '2027-01-01'),
    'cfsx': (['addome'], 'forza', ('kaliworkouten', R('DgWHvdfRQkO')), '2027-01-01'),
    'stl': (['addome'], 'forza', ('kaliworkouten', R('Dg0yV2bRalA')), '2027-01-01'),
    'cmdx': (['anche', 'postura'], 'allungamento', ('raffcaria.coach', R('DV5ZpnoiDvx')), '2027-01-01'),
    'cmsx': (['anche', 'postura'], 'allungamento', ('raffcaria.coach', R('DV5ZpnoiDvx')), '2027-01-01'),
    'rana': (['anche', 'mobilità'], 'mobilità', ('raffcaria.coach', R('DOQHI1WiM1R')), '2027-01-01'),
    'addx': (['gambe', 'anche'], 'forza', ('raffcaria.coach', R('DD5FsE7omUc')), '2027-01-01'),
    'adsx': (['gambe', 'anche'], 'forza', ('raffcaria.coach', R('DD5FsE7omUc')), '2027-01-01'),
    'bru': (['tutto il corpo', 'addome'], 'forza', ('raffcaria.coach', R('C9nQU4eo5kg')), '2027-01-01'),
    'gwdx': (['anche', 'addome'], 'forza', ('raffcaria.coach', R('DduByBTomCC')), '2027-01-01'),
    'gwsx': (['anche', 'addome'], 'forza', ('raffcaria.coach', R('DduByBTomCC')), '2027-01-01'),
    'cvdx': (['gambe', 'mobilità'], 'mobilità', ('raffcaria.coach', R('C87gZ4CIUJj')), '2027-01-01'),
    'cvsx': (['gambe', 'mobilità'], 'mobilità', ('raffcaria.coach', R('C87gZ4CIUJj')), '2027-01-01'),
    'vuo': (['addome', 'postura'], 'forza', ('raffcaria.coach', R('DLF36hfIwMh')), '2027-01-01'),
    'aqdx': (['anche', 'mobilità'], 'allungamento', ('raffcaria.coach', R('DTpNXlFCO3g')), '2027-01-01'),
    'aqsx': (['anche', 'mobilità'], 'allungamento', ('raffcaria.coach', R('DTpNXlFCO3g')), '2027-01-01'),
    'sfi': (['schiena', 'postura'], 'allungamento', 'nhs_cuh', '2027-01-02'),
    'ay': (['schiena', 'spalle', 'postura'], 'forza', 'nhs_wwl', '2027-01-02'),
    'esd': (['schiena', 'postura'], 'allungamento', 'nhs_tims', '2027-01-02'),
    'scd': (['schiena', 'postura'], 'allungamento', 'nhs_cuh', '2027-01-02'),
    'ats': (['schiena', 'petto', 'postura'], 'allungamento', 'chcp', '2027-01-02'),
    # andrea_perico_wellnesscoach89 (ultimi 108 post, 2 gennaio 2027): schiena e petto chiuso
    'fsd': (['petto', 'anche', 'schiena', 'postura'], 'allungamento', ('andrea_perico_wellnesscoach89', R('DXo9gBfkQkd')), '2027-01-02'),
    'lbdx': (['schiena', 'petto', 'postura'], 'allungamento', ('andrea_perico_wellnesscoach89', R('DVwAUwxDCNy')), '2027-01-02'),
    'lbsx': (['schiena', 'petto', 'postura'], 'allungamento', ('andrea_perico_wellnesscoach89', R('DVwAUwxDCNy')), '2027-01-02'),
    'apd': (['petto', 'spalle', 'postura'], 'allungamento', ('andrea_perico_wellnesscoach89', R('DWCC47QDLos')), '2027-01-02'),
    'ovdx': (['collo', 'spalle', 'postura'], 'allungamento', ('andrea_perico_wellnesscoach89', R('DezKv_oxQat')), '2027-01-02'),
    'ovsx': (['collo', 'spalle', 'postura'], 'allungamento', ('andrea_perico_wellnesscoach89', R('DezKv_oxQat')), '2027-01-02'),
    'gmw': (['gambe', 'circolazione'], 'allungamento', ('francescosforza_pt', R('DhnOx7GMhrp')), '2027-01-01'),
    'ttl': (['addome'], 'forza', ('francescosforza_pt', R('Dg8RCs0I9tr')), '2027-01-01'),
    'mgi': (['addome'], 'forza', ('francescosforza_pt', R('Dg8RCs0I9tr')), '2027-01-01'),
    'arc': (['schiena', 'mobilità'], 'allungamento', ('francescosforza_pt', R('DhZ3-rVsq_F')), '2027-01-01'),
    'sldx': (['gambe', 'anche'], 'cardio', ('francescosforza_pt', R('DhCrOxhoQuS')), '2027-01-01'),
    'slsx': (['gambe', 'anche'], 'cardio', ('francescosforza_pt', R('DhCrOxhoQuS')), '2027-01-01'),
    'ttd': (['gambe', 'cardio'], 'cardio', ('francescosforza_pt', R('DhCrOxhoQuS')), '2027-01-01'),
}
COPPIE = [('gdx', 'gsx'), ('qdx', 'qsx'), ('f4dx', 'f4sx'), ('pedx', 'pesx'), ('pdx', 'psx'), ('bdx', 'bsx'), ('adx', 'asx'),
          ('edx', 'esx'), ('ndx', 'nsx'), ('hdx', 'hsx'), ('pldx', 'plsx'), ('cldx', 'clsx'), ('sgdx', 'sgsx'), ('eqdx', 'eqsx'), ('fadx', 'fasx'), ('cfdx', 'cfsx'), ('cmdx', 'cmsx'), ('addx', 'adsx'), ('gwdx', 'gwsx'), ('cvdx', 'cvsx'), ('aqdx', 'aqsx'), ('sldx', 'slsx'), ('lbdx', 'lbsx'), ('ovdx', 'ovsx')]

# Programmi "a tema" da 10 minuti: l'app sceglie a caso dai gruppi (un gruppo dx+sx occupa 2 posti).
# Tempo: riscaldamento n×30" + giri × principali × (lavoro+pausa = 60") + defaticamento n×30" = 600".
FOCUS = [
    dict(id='gambe', nome='Gambe e glutei', risc=[['gm'], ['sqh'], ['cw'], ['tal'], ['cel'], ['sed'], ['cnc'], ['sqp'], ['eqdx', 'eqsx'], ['cvdx', 'cvsx'], ['sldx', 'slsx']],
         princ=[['sq'], ['sj'], ['bdx', 'bsx'], ['aff'], ['sqm'], ['pon'], ['tal'], ['edx', 'esx'], ['ssd'], ['cqz'], ['sgdx', 'sgsx'], ['idr'], ['p1g'], ['rno'], ['eqdx', 'eqsx'], ['hts'], ['addx', 'adsx'], ['gwdx', 'gwsx']],
         def_=[['qdx', 'qsx'], ['f4dx', 'f4sx'], ['pdx', 'psx'], ['cel'], ['res'], ['bfe'], ['aig'], ['pic'], ['fab'], ['pav'], ['s90'], ['fadx', 'fasx'], ['cmdx', 'cmsx'], ['rana'], ['aqdx', 'aqsx'], ['gmw']]),
    dict(id='alto', nome='Parte alta e postura', risc=[['cw'], ['asc'], ['gm'], ['psc'], ['ang'], ['scd'], ['esd']],
         princ=[['fl'], ['fm'], ['fg'], ['fp'], ['at'], ['psc'], ['plk'], ['sup'], ['tin'], ['pgi'], ['pin'], ['fty'], ['ftv'], ['fdi'], ['ay']], def_=[['sfi'], ['ats'], ['pedx', 'pesx'], ['bam'], ['res'], ['asc'], ['amu'], ['mid'], ['bic'], ['cuc'], ['gmu'], ['mnt'], ['apd'], ['lbdx', 'lbsx'], ['fsd'], ['ovdx', 'ovsx']]),
    dict(id='addome', nome='Addome', risc=[['gm'], ['bd'], ['asc'], ['db'], ['rbt'], ['smr'], ['ttl']],
         princ=[['ag'], ['hh'], ['plk'], ['pldx', 'plsx'], ['db'], ['mc'], ['sup'], ['gsd'], ['gad'], ['cbi'], ['tru'], ['ttg'], ['gtp'], ['sfb'], ['gbg'], ['bar'], ['cri'], ['cru'], ['rra'], ['pgi'], ['val'], ['trg'], ['tcp'], ['cfdx', 'cfsx'], ['stl'], ['ttl'], ['mgi']], def_=[['bam'], ['gp'], ['cob'], ['res'], ['bfe'], ['aig'], ['rbt'], ['vuo']]),
    dict(id='cardio', nome='Cardio', risc=[['cw'], ['cs'], ['sk'], ['jj'], ['sqh']],
         princ=[['jj'], ['mc'], ['sj'], ['bur'], ['ga'], ['sk'], ['ssd'], ['gbg'], ['ors'], ['bru'], ['ttd']], def_=[['cw'], ['pdx', 'psx'], ['qdx', 'qsx'], ['res']]),
    dict(id='ginocchia', nome='Ginocchia forti (dolce)', risc=[['cw'], ['adx', 'asx'], ['sqh'], ['cvdx', 'cvsx']],
         princ=[['gdx', 'gsx'], ['edx', 'esx'], ['adx', 'asx'], ['sqm'], ['sed'], ['tal'], ['cldx', 'clsx'], ['gwdx', 'gwsx'], ['addx', 'adsx']],
         def_=[['qdx', 'qsx'], ['pdx', 'psx'], ['res']]),
    dict(id='schiena', nome='Schiena e postura', risc=[['gm'], ['cel'], ['asc'], ['cob'], ['ang'], ['mnt'], ['smr'], ['scd'], ['esd'], ['sfi'], ['apd'], ['ovdx', 'ovsx']],
         princ=[['bd'], ['sup'], ['pon'], ['hdx', 'hsx'], ['at'], ['cqz'], ['tin'], ['p1g'], ['pin'], ['ay']], def_=[['ats'], ['sfi'], ['fadx', 'fasx'], ['gmu'], ['ndx', 'nsx'], ['bam'], ['gp'], ['res'], ['bfe'], ['sse'], ['tsd'], ['ago'], ['cuc'], ['rbt'], ['cmdx', 'cmsx'], ['rana'], ['lbdx', 'lbsx'], ['fsd']]),
    dict(id='postura', nome='Postura e flessibilità', risc=[['gm'], ['asc'], ['ago'], ['pol'], ['cel'], ['cw'], ['cnc'], ['mnt'], ['ovdx', 'ovsx']],
         princ=[['amu'], ['gmu'], ['mid'], ['sse'], ['sfi'], ['esd'], ['scd'], ['ats'], ['cag'], ['pav'], ['pag'], ['pic'], ['tsd'], ['fab'], ['afl'], ['bic'], ['ang'], ['s90'], ['cuc'], ['smr'], ['sqp'], ['fadx', 'fasx'], ['cmdx', 'cmsx'], ['rana'], ['aqdx', 'aqsx'], ['cvdx', 'cvsx'], ['vuo'], ['apd'], ['lbdx', 'lbsx'], ['fsd']],
         def_=[['bam'], ['gp'], ['bfe'], ['res'], ['f4dx', 'f4sx'], ['pedx', 'pesx'], ['rbt']], tenuta=True,
         nota='Tutto come lo stretching: ogni esercizio 1 minuto, lento, tieni la posizione e respira, senza molleggiare e mai fino al dolore. Migliora postura ed elasticità; per il grasso della pancia alternalo ai giorni più intensi.'),
    dict(id='tutto', nome='Tutto il corpo', risc=[['cs'], ['gm'], ['asc'], ['sqh']],
         princ=[['bur'], ['fl'], ['sq'], ['mc'], ['aff'], ['plk'], ['pon'], ['gtp'], ['sgdx', 'sgsx'], ['bar'], ['ors'], ['hts'], ['bru']], def_=[['cw'], ['f4dx', 'f4sx'], ['bam'], ['res'], ['cuc']]),
    dict(id='bruciagrassi', nome='Brucia grassi in piedi', risc=[['cw'], ['cs'], ['sqh'], ['cal'], ['bsg']],
         princ=[['gg'], ['scm'], ['ga'], ['jj'], ['sq'], ['aff'], ['cal'], ['cls'], ['bsg'], ['ssd'], ['gbg'], ['sldx', 'slsx'], ['ttd']], def_=[['cw'], ['qdx', 'qsx'], ['pdx', 'psx'], ['res']],
         nota='Tutto in piedi, ritmo svelto e continuo: tiene alto il battito. Il grasso cala su tutto il corpo, non solo dove alleni.'),
    dict(id='circuito', nome='Circuito di Capitan Forma', risc=[['cw'], ['cs'], ['sqh'], ['asc']],
         princ=[['bur'], ['mc'], ['sj'], ['jj']], def_=[], n_princ=4, fisso=True,
         nota='Dal video «circuito di 10 minuti»: burpee, mountain climber, squat con salto, jumping jack, 2 giri.'),
]


def fonte(f):
    if f is None:
        return dict(tipo='base', nome='Esercizio di base', url='')
    if isinstance(f, tuple):
        return dict(tipo='instagram', nome=f[0], url=f[1])
    if f in WEB:
        return dict(tipo='web', nome=WEB[f][0], url=WEB[f][1])
    return dict(tipo='instagram', nome='Capitan Forma', url=f)


def clip(e, out, force):
    mp4, jpg = out + '.mp4', out + '.jpg'
    if not force and os.path.exists(mp4) and os.path.exists(jpg):
        return
    fr = V.render_loop(e, size=(640, 480), floor=440, base=230)
    fr[len(fr) * 2 // 5 if len(fr) > 1 else 0].convert('RGB').save(jpg, quality=82)
    reps = max(1, -(-6 * V.FPS // len(fr)))
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '640x480', '-r', str(V.FPS), '-i', '-',
           '-c:v', 'libx264', '-preset', 'slow', '-tune', 'animation', '-crf', '28', '-pix_fmt', 'yuv420p',
           '-movflags', '+faststart', mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for _ in range(reps):
        for f in fr:
            p.stdin.write(f.tobytes())
    p.stdin.close(); p.wait()


# Personaggi: uno ogni 5 kg.
# Uomo: altezza di riferimento 172 cm; il primo va in clip/, gli altri in corpi/<kg>/.
# Donna: altezza di riferimento 165 cm; tutti in donna/<kg>/ (l'app li scarica quando serve).
CORPI = [90, 85, 80, 75, 70, 65, 60]
ALT_RIF = 1.72
CORPI_D = [70, 65, 60, 55, 50]
ALT_RIF_D = 1.65
SPALLE = dict(uomo=(0.17, 0.09), donna=(0.15, 0.1))   # mezza larghezza di spalle e fianchi


def cartella_corpo(lib, kg, sesso='uomo'):
    if sesso == 'donna':
        return os.path.join(lib, 'donna', str(kg))
    return os.path.join(lib, 'clip') if kg == CORPI[0] else os.path.join(lib, 'corpi', str(kg))


def imposta(sesso, kg):
    V.SESSO = sesso
    V.BMI = kg / (ALT_RIF_D if sesso == 'donna' else ALT_RIF) ** 2
    V.SHW, V.HPW = SPALLE[sesso]


def ritratto(lib, sesso, kg):
    rit = dict(k='rit', kf=[(0, V.P(a=(0, 14), f=(6, 14))), (1, V.P(a=(0, 14), f=(6, 14)))], T=1, view=35, anchor='pel',
               lev=None, props=(), lift=0.0, gj=None, mat=False, roll=0)
    d = os.path.join(lib, 'ritratti', *(['donna'] if sesso == 'donna' else []))
    os.makedirs(d, exist_ok=True)
    V.render_loop(rit, size=(360, 480), floor=455, base=300)[0].save(os.path.join(d, '%d.png' % kg), optimize=True)


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()


RIFAI = set(filter(None, os.environ.get('RIFAI', '').split(',')))


def main(lib, only_new=False):
    V.STILE = 'persona'
    for sx, lv in (('uomo', CORPI), ('donna', CORPI_D)):
        for kg in lv:
            os.makedirs(cartella_corpo(lib, kg, sx), exist_ok=True)
    old = {}
    pj = os.path.join(lib, 'library.json')
    if os.path.exists(pj):
        old = json.load(open(pj))
    es = []
    pair = {a: b for a, b in COPPIE} | {b: a for a, b in COPPIE}
    hc = {}
    hcd = {}
    for sx, lv in (('donna', CORPI_D), ('uomo', CORPI)):
        for kg in lv[::-1]:
            imposta(sx, kg)
            d = cartella_corpo(lib, kg, sx)
            for k, e in V.EX.items():
                clip(e, os.path.join(d, k), not only_new or k in RIFAI)
            if sx == 'donna':
                hcd[str(kg)] = {k: md5(os.path.join(d, k + '.mp4')) for k in V.EX}
            elif kg != CORPI[0]:
                hc[str(kg)] = {k: md5(os.path.join(d, k + '.mp4')) for k in V.EX}
            ritratto(lib, sx, kg)
            print('corpo', sx, kg, 'kg pronto', flush=True)
    imposta('uomo', CORPI[0])
    corpi = dict(livelli=CORPI, base=CORPI[0], altezza_rif=int(ALT_RIF * 100), cartella='corpi/{kg}/', hash=hc,
                 ritratti='ritratti/{kg}.png')
    corpi_d = dict(livelli=CORPI_D, base=0, altezza_rif=int(ALT_RIF_D * 100), cartella='donna/{kg}/', hash=hcd,
                   ritratti='ritratti/donna/{kg}.png')
    for k, e in V.EX.items():
        z, t, f, dt = META[k]
        es.append(dict(id=k, nome=e['name'], voce=e['tts'], spiegazione=e['cue'], zone=z, tipo=t, fonte=fonte(f),
                       categoria='postura' if k in PI.POSTURA else 'fisico', livello=PI.LIVELLO[k],
                       clip='clip/%s.mp4' % k, anteprima='clip/%s.jpg' % k, ciclo=round(e['T'], 2),
                       altro_lato=pair.get(k, ''), aggiunto=dt,
                       hash=hashlib.md5(open(os.path.join(lib, 'clip', k + '.mp4'), 'rb').read()).hexdigest()))
    piano = dict(formato=2, settimane=PI.anno(),
                 fasi=[dict(nome=n, da=(a - 1) * 4 + 1, a=z * 4) for a, z, n in PI.FASI])
    for f in FOCUS:
        for g in f['princ']:
            for k in g:
                assert f.get('tenuta') or k not in PI.POSTURA, (f['id'], k)
    focus = []
    for f in FOCUS:
        g = dict(id=f['id'], nome=f['nome'], riscaldamento=f['risc'], principali=f['princ'], defaticamento=f['def_'],
                 n_principali=f.get('n_princ', 3), giri=2, fisso=f.get('fisso', False), nota=f.get('nota', ''),
                 tenuta=f.get('tenuta', False))
        n_r = 4; n_d = (600 - n_r * 30 - g['giri'] * g['n_principali'] * 60) // 30
        g['n_riscaldamento'], g['n_defaticamento'] = n_r, n_d
        focus.append(g)
    ids = sorted(e['id'] for e in es)
    ver = old.get('versione', 0)
    if [(x['id'], x.get('hash'), x.get('spiegazione')) for x in old.get('esercizi', [])] != [(x['id'], x['hash'], x['spiegazione']) for x in es] or old.get('focus') != focus or old.get('piano') != piano or old.get('corpi') != corpi or old.get('corpi_donna') != corpi_d:
        ver += 1
    lib_json = dict(versione=ver, aggiornata=datetime.date.today().isoformat(), esercizi=es, piano=piano, focus=focus, corpi=corpi, corpi_donna=corpi_d,
                    url_base='https://raw.githubusercontent.com/robyforn94-creator/libreria-allenamento/main/')
    if old and ver == old.get('versione'):
        lib_json['aggiornata'] = old.get('aggiornata')
        lib_json['esercizi'] = es
    json.dump(lib_json, open(pj, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('versione', ver, 'esercizi', len(es))


if __name__ == '__main__':
    main(sys.argv[1], len(sys.argv) > 2)
