"""Build advanced team stats for the Megadash Stats tab.
usage: python3 -I stats_build.py PBP FTN GAMES out.js
Output: window.ADV = {weeks, teams, sits, f (field names), cells, team (drive/situational), games}
cells[team][week] = {"O": {sit: {pt: [fields...]}}, "D": {...}}  (sparse: only non-empty)
"""
import sys, json
import pandas as pd, numpy as np

PBP, FTN, GAMES, OUT = sys.argv[1:5]
p = pd.read_parquet(PBP)
p = p[(p.season_type == 'REG')]
f = pd.read_parquet(FTN)[['nflverse_game_id', 'nflverse_play_id', 'n_blitzers', 'n_pass_rushers', 'is_play_action', 'is_screen_pass', 'is_rpo', 'n_defense_box', 'is_motion', 'is_qb_out_of_pocket']]
f = f.rename(columns={'nflverse_game_id': 'game_id', 'nflverse_play_id': 'play_id'})
p = p.merge(f, on=['game_id', 'play_id'], how='left')

# ---- scrimmage plays: runs + dropbacks, no kneels/spikes/2pt/aborted; penalties-only plays excluded
s = p[(p.play_type.isin(['run', 'pass'])) & (p.two_point_attempt != 1) & (p.qb_kneel != 1) & (p.qb_spike != 1) & p.epa.notna() & p.posteam.notna()].copy()
s['db'] = (s.qb_dropback == 1)
s['ru'] = ~s['db']
s['expl'] = np.where(s.db, s.yards_gained >= 20, s.yards_gained >= 10)
s['to'] = ((s.interception == 1) | (s.fumble_lost == 1)).astype(int)
s['press'] = s.db & ((s.sack == 1) | (s.qb_hit == 1) | (s.qb_scramble == 1))
s['charted'] = s.db & (s.n_pass_rushers.fillna(0) > 0)
s['blitz'] = s.charted & (s.n_blitzers.fillna(0) > 0)
s['rush5'] = s.charted & (s.n_pass_rushers.fillna(0) >= 5)
s['pa'] = s.db & (s.is_play_action == True)
s['box'] = s.n_defense_box.fillna(0)
garbage = (s.game_half == 'Half2') & (((s.score_differential.abs() >= 17)) | ((s.score_differential.abs() >= 14) & (s.game_seconds_remaining <= 600)))
s['garbage'] = garbage

SITS = [
    ('all', 'All plays', None),
    ('neutral', 'Neutral (WP 20–80%, no garbage time)', (s.wp.between(0.2, 0.8)) & ~s.garbage),
    ('nogarb', 'Excluding garbage time', ~s.garbage),
    ('early', 'Early downs (1st & 2nd)', s.down.isin([1, 2])),
    ('d1', '1st down', s.down == 1),
    ('d3', '3rd down', s.down == 3),
    ('d4', '4th down', s.down == 4),
    ('rz', 'Red zone (inside 20)', s.yardline_100 <= 20),
    ('h1', '1st half', s.game_half == 'Half1'),
    ('h2', '2nd half + OT', s.game_half != 'Half1'),
    ('q4close', '4th quarter, within 8', (s.qtr == 4) & (s.score_differential.abs() <= 8)),
    ('blitz', 'Vs blitz / when blitzing (dropbacks)', s.blitz),
    ('noblitz', 'No blitz (dropbacks)', s.charted & ~s.blitz),
    ('rush5', '5+ pass rushers (dropbacks)', s.rush5),
    ('press', 'Pressured (sack, hit or scramble)', s.press),
    ('clean', 'Clean pocket (no sack, hit or scramble)', s.db & ~s.press),
    ('pa', 'Play action', s.pa),
    ('nopa', 'No play action (dropbacks)', s.db & ~s.pa),
    ('screen', 'Screens', s.db & (s.is_screen_pass == True)),
    ('shotgun', 'Shotgun', s.shotgun == 1),
    ('uc', 'Under center', s.shotgun == 0),
    ('heavybox', 'Stacked box (8+ defenders)', s.box >= 8),
    ('lightbox', 'Light box (6 or fewer)', (s.box > 0) & (s.box <= 6)),
    ('motion', 'With pre-snap motion', s.is_motion == True),
    ('nohuddle', 'No huddle', s.no_huddle == 1),
]
# fields summed per cell
F = ['n', 'epa', 'succ', 'yds', 'expl', 'fd', 'to', 'sack', 'cpoe_s', 'cpoe_n', 'press', 'charted', 'blitz', 'pa', 'att', 'cmp', 'int', 'ay', 'td', 'proe_s', 'proe_n', 'xp_s']
s['fd_'] = s.first_down.fillna(0)
s['cpoe_s'] = s.cpoe.fillna(0) / 100.0
s['cpoe_n'] = s.cpoe.notna().astype(int)
s['att'] = s.pass_attempt.fillna(0) * (s.sack != 1)
s['cmp'] = s.complete_pass.fillna(0)
s['ay'] = s.air_yards.where(s.pass_attempt == 1).fillna(0)
s['tdo'] = ((s.touchdown == 1) & (s.td_team == s.posteam)).astype(int)
s['proe_s'] = s.pass_oe.fillna(0) / 100.0
s['proe_n'] = s.pass_oe.notna().astype(int)
s['xp_s'] = s.xpass.fillna(0)

s['one']=1; s['succ_']=s.success.fillna(0); s['sk']=(s.sack==1).astype(int); s['intc']=(s.interception==1).astype(int)
for c in ['expl','press','charted','blitz','pa','to']: s[c]=s[c].astype(int)
COLS=['one','epa','succ_','yards_gained','expl','fd_','to','sk','cpoe_s','cpoe_n','press','charted','blitz','pa','att','cmp','intc','ay','tdo','proe_s','proe_n','xp_s']
RND={'epa':2,'cpoe_s':2,'proe_s':2,'xp_s':2}
cells = {}
for sk, _, mask in SITS:
    sub = s if mask is None else s[mask]
    for side, col in (('O', 'posteam'), ('D', 'defteam')):
        for pt, gg in (('a', sub), ('r', sub[sub.ru]), ('p', sub[sub.db])):
            if len(gg)==0: continue
            G = gg.groupby([col, 'week'])[COLS].sum()
            for (tm, wk), row in G.iterrows():
                v=[round(float(row[c]),RND[c]) if c in RND else int(row[c]) for c in COLS]
                cells.setdefault(tm, {}).setdefault(str(wk), {}).setdefault(side, {}).setdefault(sk, {})[pt] = v

# ---- team/game-level situational stats (per team-week, O and D)
TF = ['games', 'pts', 'drives', 'dpts', 'rz_trips', 'rz_td', 'd3_att', 'd3_conv', 'd4_att', 'd4_conv', 'd4_go_opps', 'takeaways', 'giveaways',
      'pen', 'pen_yds', 'top', 'three_out', 'td_drives', 'plays']
team = {}
# drives
dr = p[p.posteam.notna() & p.fixed_drive.notna() & (p.play_type != 'kickoff')].copy()
dg = dr.groupby(['game_id', 'week', 'posteam', 'defteam', 'fixed_drive'])
drv = dg.agg(start=('posteam_score', 'first'), end=('posteam_score_post', 'last'), res=('fixed_drive_result', 'last'),
             in20=('drive_inside20', 'max'), plays=('play_id', 'count'), fdn=('drive_first_downs', 'max'), top=('drive_time_of_possession', 'first')).reset_index()
drv['pts'] = (drv.end - drv.start).clip(lower=0)
drv = drv[~drv.res.isin(['End of half', 'End of game']) | (drv.pts > 0)]
def secs(x):
    try:
        m, s_ = str(x).split(':'); return int(m) * 60 + int(s_)
    except Exception:
        return 0
drv['tops'] = drv.top.map(secs)
drv['three_out'] = (drv.res == 'Punt') & (drv.fdn.fillna(0) == 0)
# 4th down decisions: "go opportunities" = 4th downs with <=4 to go outside own 30? simpler: all 4th downs not in garbage; go = run/pass
fd4 = p[(p.down == 4) & p.posteam.notna() & p.play_type.isin(['run', 'pass', 'punt', 'field_goal']) & (p.two_point_attempt != 1)]
games = pd.read_csv(GAMES)
gw = games[(games.season == 2026) & (games.game_type == 'REG') & games.home_score.notna()]
for _, r in gw.iterrows():
    wk = str(int(r.week))
    for tm, op, pf, pa in ((r.home_team, r.away_team, r.home_score, r.away_score), (r.away_team, r.home_team, r.away_score, r.home_score)):
        for side, me, them, pts in (('O', tm, op, pf), ('D', op, tm, pa)):
            d = drv[(drv.game_id == r.game_id) & (drv.posteam == me)]
            pl = s[(s.game_id == r.game_id) & (s.posteam == me)]
            allp = p[(p.game_id == r.game_id)]
            d4 = fd4[(fd4.game_id == r.game_id) & (fd4.posteam == me)]
            d3 = pl[pl.down == 3]
            pen = allp[(allp.penalty == 1) & (allp.penalty_team == me)]
            take = allp[(allp.defteam == me) & ((allp.interception == 1) | (allp.fumble_lost == 1))] if False else None
            gives = int(((allp.posteam == me) & ((allp.interception == 1) | (allp.fumble_lost == 1))).sum())
            # punt/kick fumbles lost by the receiving team count as giveaways for that team
            gives += int(((allp.play_type.isin(['punt', 'kickoff'])) & (allp.fumble_lost == 1) & (allp.defteam == me)).sum())
            takes = int(((allp.posteam == them) & ((allp.interception == 1) | (allp.fumble_lost == 1))).sum())
            takes += int(((allp.play_type.isin(['punt', 'kickoff'])) & (allp.fumble_lost == 1) & (allp.defteam == them)).sum())
            v = [1, int(pts), len(d), int(d.pts.sum()), int(d.in20.fillna(0).sum()), int(((d.in20 == 1) & (d.res == 'Touchdown')).sum()),
                 len(d3), int((d3.first_down == 1).sum() + 0), int(d4.play_type.isin(['run', 'pass']).sum()),
                 int(((d4.play_type.isin(['run', 'pass'])) & (d4.fourth_down_converted == 1)).sum()), len(d4),
                 takes, gives, len(pen), int(pen.penalty_yards.fillna(0).sum()), int(d.tops.sum()), int(d.three_out.sum()),
                 int((d.res == 'Touchdown').sum()), len(pl)]
            team.setdefault(tm, {}).setdefault(wk, {})[side] = v

# game list per team-week for labels
gl = {}
for _, r in gw.iterrows():
    wk = str(int(r.week))
    gl.setdefault(r.home_team, {})[wk] = ['vs', r.away_team, int(r.home_score), int(r.away_score)]
    gl.setdefault(r.away_team, {})[wk] = ['@', r.home_team, int(r.away_score), int(r.home_score)]

weeks = sorted(int(w) for w in s.week.unique())
out = dict(generated=pd.Timestamp.utcnow().isoformat(), through=str(p.game_date.max()), weeks=weeks, teams=sorted(cells),
           sits=[[k, lab] for k, lab, _ in SITS], f=F, tf=TF, cells=cells, team=team, games=gl,
           ftn_weeks=sorted(int(w) for w in f.merge(p[['game_id','week']].drop_duplicates(), on='game_id').week.unique()))
js = 'window.ADV=' + json.dumps(out, separators=(',', ':')) + ';'
open(OUT, 'w').write(js)
print(len(js) // 1024, 'KB', weeks, out['ftn_weeks'])
