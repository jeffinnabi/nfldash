import json, sys, pandas as pd, numpy as np, re
from datetime import datetime, timezone
old=open(sys.argv[1]).read(); J=json.loads(old[old.index('{'):old.rindex('}')+1])
g=pd.read_csv(sys.argv[2]); g=g[(g.season==2026)&(g.game_type=='REG')]
p=pd.read_parquet(sys.argv[3]); R=pd.read_parquet(sys.argv[4]); OV=json.load(open(sys.argv[5])); WK=int(sys.argv[7])
gall=pd.read_csv(sys.argv[2])
done=g[g.home_score.notna()]
# long form results
rows=[]
for _,r in done.iterrows():
    for t,o,pf,pa,h in ((r.home_team,r.away_team,r.home_score,r.away_score,True),(r.away_team,r.home_team,r.away_score,r.home_score,False)):
        sp=(r.spread_line if h else -r.spread_line)  # + = team favored by
        rows.append(dict(t=t,o=o,wk=r.week,pf=pf,pa=pa,home=h,res='W' if pf>pa else 'L' if pf<pa else 'T',cover=(pf-pa)-sp,margin=pf-pa,gid=r.game_id,date=r.gameday,loc=r.location))
L=pd.DataFrame(rows).sort_values(['t','wk'])
NAME={x['home']['key']:x['home']['name'] for x in J['games'] if x['sport']=='nfl'}; NAME.update({x['away']['key']:x['away']['name'] for x in J['games'] if x['sport']=='nfl'})
def rec(t):
    d=L[L.t==t]; w=(d.res=='W').sum(); l=(d.res=='L').sum(); ti=(d.res=='T').sum()
    return f"{w}-{l}"+(f"-{ti}" if ti else ''), (w+0.5*ti)/max(len(d),1)
REC={t:rec(t) for t in L.t.unique()}
# draft order: lowest win pct
order=sorted(REC, key=lambda t:(REC[t][1], (L[L.t==t].margin.sum())))
DRAFT={t:i+1 for i,t in enumerate(order)}
# turnovers per game
gv=pd.concat([p.loc[p.interception==1,['game_id','posteam']].rename(columns={'posteam':'team'}),
              p.loc[(p.fumble_lost==1)&(p.interception!=1),['game_id','fumbled_1_team']].rename(columns={'fumbled_1_team':'team'})])
# starters by week from dropbacks
db=p[p.qb_dropback==1].groupby(['posteam','week','passer_player_id','passer_player_name']).size().reset_index(name='n')
st=db.sort_values('n').groupby(['posteam','week']).tail(1)
idname=dict(zip(R.gsis_id,R.full_name))
def starter_info(t,name_full):
    s=st[st.posteam==t]; ids=[k for k,v in idname.items() if v==name_full]
    n=s[s.passer_player_id.isin(ids)].shape[0]
    return n
nxt=g[g.week==WK+1]
def next_opp(t):
    r=nxt[(nxt.home_team==t)|(nxt.away_team==t)]
    if r.empty: return None
    r=r.iloc[0]; return (r.away_team if r.home_team==t else r.home_team, bool(r.div_game==1))
out=[]
KEEP0={'coach_former_team','revenge','coach_history','home_after_trip','surface','compressed','long_travel','holiday','rest_adv','holiday_road','after_intl','off_mnf','homestand','qb_former_team'}
KEEP=KEEP0|{'pending'}
TEAM={}
for x in J['games']:
    if x['sport']!='nfl': continue
    for side in ('home','away'): TEAM[x[side]['key']]=dict(x[side])
COORD={'ARI':(33.53,-112.26),'ATL':(33.76,-84.40),'BAL':(39.28,-76.62),'BUF':(42.77,-78.79),'CAR':(35.23,-80.85),'CHI':(41.86,-87.62),'CIN':(39.10,-84.52),'CLE':(41.51,-81.70),'DAL':(32.75,-97.09),'DEN':(39.74,-105.02),'DET':(42.34,-83.05),'GB':(44.50,-88.06),'HOU':(29.68,-95.41),'IND':(39.76,-86.16),'JAX':(30.32,-81.64),'KC':(39.05,-94.48),'LA':(33.95,-118.34),'LAC':(33.95,-118.34),'LV':(36.09,-115.18),'MIA':(25.96,-80.24),'MIN':(44.97,-93.26),'NE':(42.09,-71.26),'NO':(29.95,-90.08),'NYG':(40.81,-74.07),'NYJ':(40.81,-74.07),'PHI':(39.90,-75.17),'PIT':(40.45,-80.02),'SEA':(47.60,-122.33),'SF':(37.40,-121.97),'TB':(27.98,-82.50),'TEN':(36.17,-86.77),'WAS':(38.91,-76.86)}
TZ={'SEA':-8,'SF':-8,'LA':-8,'LAC':-8,'LV':-8,'ARI':-7,'DEN':-7}
import math
def miles(a,b):
    (la1,lo1),(la2,lo2)=a,b; p=math.pi/180
    h=math.sin((la2-la1)*p/2)**2+math.cos(la1*p)*math.cos(la2*p)*math.sin((lo2-lo1)*p/2)**2
    return 3959*2*math.asin(math.sqrt(h))
TURF={'grass':'grass'}
def home_surface(t):
    h=gall[(gall.season==2026)&(gall.home_team==t)&(gall.location=='Home')].surface.dropna()
    return 'grass' if len(h) and (h=='grass').mean()>0.5 else 'turf'
sched=gall[(gall.season==2026)&(gall.game_type=='REG')].copy(); sched['gd']=pd.to_datetime(sched.gameday)
allg=gall[gall.home_score.notna()|((gall.season==2026))].copy(); allg['gd']=pd.to_datetime(allg.gameday)
def team_games(t): return sched[(sched.home_team==t)|(sched.away_team==t)].sort_values('gd')
SKEL=[]
for _,r in gall[(gall.season==2026)&(gall.week==WK)].sort_values(['gameday','gametime']).iterrows():
    A,H=r.away_team,r.home_team
    dt=pd.Timestamp(f"{r.gameday} {r.gametime}").tz_localize('America/New_York')
    G=dict(sport='nfl',gid=r.game_id,week=WK,date=dt.tz_convert('UTC').isoformat(),kick=dt.strftime('%a %b %-d, %-I:%M %p ET'),
           home=dict(TEAM[H]),away=dict(TEAM[A]),neutral=r.location=='Neutral',venue=r.stadium,indoor=(str(r.roof) in ('dome','closed')) or (str(r.roof)=='nan'),
           broadcast='',note='',weather=None,spots=[])
    sp=[]
    # rest
    ar,hr=int(r.away_rest),int(r.home_rest)
    if abs(ar-hr)>=3:
        t,o,(a,b)=(A,H,(ar,hr)) if ar>hr else (H,A,(hr,ar))
        sp.append(dict(team=t,key='rest_adv',label='Rest advantage',cat='Schedule & Travel',why=f"{TEAM[t]['name']} on {a} days rest vs {TEAM[o]['name']} on {b}",strength=2 if a-b>=4 else 1))
    for t,o,isH in ((A,H,False),(H,A,True)):
        tg=team_games(t); prev=tg[tg.gd<pd.Timestamp(r.gameday)]
        if len(prev):
            last=prev.iloc[-1]
            if last.weekday=='Monday' and (pd.Timestamp(r.gameday)-last.gd).days<=6:
                sp.append(dict(team=t,key='off_mnf',label='Short week off Monday night',cat='Schedule & Travel',why=f"Plays Monday ({last.away_team} at {last.home_team}), then {r.weekday} ({(pd.Timestamp(r.gameday)-last.gd).days} days)",strength=1))
            if pd.isna(last.home_score):
                sp.append(dict(team=t,key='pending',label='Last game not played yet',cat='Momentum',why=f"{TEAM[t]['name']} still play Monday night — momentum, turnover and QB spots use the game before it",strength=1,info=True))
            last3=prev.tail(2)
            if len(prev)>=2 and (pd.Timestamp(r.gameday)-prev.iloc[-2].gd).days<=10:
                sp.append(dict(team=t,key='compressed',label='3rd game in 11 days',cat='Schedule & Travel',why='Games on '+', '.join(d.strftime('%a %b %-d') for d in list(prev.tail(2).gd)+[pd.Timestamp(r.gameday)]),strength=2))
            # home/road runs
            locs=['H' if x.home_team==t else 'A' for _,x in prev.iterrows()]
            if isH:
                if locs[-2:]==['H','H']: sp.append(dict(team=t,key='homestand',label='Home game #3 in a row',cat='Schedule & Travel',why='Home game #3 in a row — comfort/flat-spot risk',strength=1))
                n=0
                for x in reversed(locs):
                    if x=='A': n+=1
                    else: break
                if n>=2: sp.append(dict(team=t,key='home_after_trip',label='Home after long road trip',cat='Schedule & Travel',why=f"First home game after {n} straight away games",strength=1))
            else:
                n=0
                for x in reversed(locs):
                    if x=='A': n+=1
                    else: break
                if n>=2: sp.append(dict(team=t,key="road_trip",label=f"Road game #{n+1} in a row",cat="Schedule & Travel",why=f"Third straight road game or longer (road game #{n+1} in a row)",strength=1))
            if last.location=='Neutral': sp.append(dict(team=t,key='after_intl',label='First game after international trip',cat='Schedule & Travel',why='Played abroad last game with no bye since',strength=2))
        if not isH:
            m=miles(COORD[t],COORD[H])
            if m>=1500: sp.append(dict(team=t,key='long_travel',label='Long travel',cat='Schedule & Travel',why=f"{m:,.0f} miles from home",strength=1))
            if TZ.get(t,-5)<=-7 and TZ.get(H,-5)==-5 and r.gametime=='13:00':
                sp.append(dict(team=t,key='body_clock',label='Early body-clock kickoff',cat='Schedule & Travel',why=f"West-coast team playing at 1 PM ET (10 AM {'PT' if TZ[t]==-8 else 'MT'} body clock)",strength=1))
            hs=home_surface(t); gs='grass' if r.surface=='grass' else 'turf'
            if hs!=gs: sp.append(dict(team=t,key='surface',label=f"{hs.title()} team on {gs}",cat='Schedule & Travel',why=f"Home field is {hs}; this game is on {gs}",strength=1))
        # revenge: last meeting
        mt=allg[((allg.home_team==t)&(allg.away_team==o))|((allg.home_team==o)&(allg.away_team==t))]
        mt=mt[mt.home_score.notna()&(mt.gd<pd.Timestamp(r.gameday))].sort_values('gd')
        if len(mt):
            x=mt.iloc[-1]; pf=x.home_score if x.home_team==t else x.away_score; pa=x.away_score if x.home_team==t else x.home_score
            if pf<pa and (pd.Timestamp(r.gameday)-x.gd).days<=400:
                post=x.game_type!='REG'
                sp.append(dict(team=t,key='revenge',label='Revenge game',cat='Motivation',why=f"Lost last meeting {int(pf)}-{int(pa)} {'vs' if x.home_team==t else 'at'} {TEAM[o]['name']} ({x.gd.strftime('%b %-d, %Y')}{', playoffs' if post else ''})",strength=2 if (post or pa-pf<=8) else 1))
    if r.div_game==1: sp.append(dict(team=None,key='division',label='Division game',cat='Motivation',why='Division rivals',strength=0,info=True))
    G['spots']=sp; SKEL.append(G)
for G in SKEL:
    A,H=G['away']['key'],G['home']['key']
    spots=[s for s in G['spots'] if s['key'] in KEEP|{'rest_adv','off_mnf','pending','compressed','homestand','home_after_trip','road_trip','after_intl','long_travel','body_clock','surface','revenge','division'}]
    for side,t,o in (('away',A,H),('home',H,A)):
        G[side]['rec']=REC[t][0]
        lt=st[st.posteam==t].sort_values('week'); latest=idname.get(lt.iloc[-1].passer_player_id) if len(lt) else None
        qb=OV['qb'].get(t, latest or G[side]['qb'])
        G[side]['qb']=qb
        d=L[L.t==t]; last=d.iloc[-1]; on=NAME.get(last.o,last.o)
        lastdesc=f"{last.res} {int(last.pf)}-{int(last.pa)} {'vs' if last.home else 'at'} {on}"
        if abs(last.margin)>=21:
            spots.append(dict(team=t,key='blowout_prev',label='Off blowout '+('win' if last.margin>0 else 'loss'),cat='Momentum',why=f"Last game: {lastdesc} ({int(abs(last.margin))}-point margin)",strength=3 if abs(last.margin)>=35 else 2))
        # streaks
        res=list(d.res); cov=list(d.cover>0)
        def streak(a,v):
            n=0
            for x in reversed(a):
                if x==v: n+=1
                else: break
            return n
        ws=streak(res,'W'); cs=streak(cov,True); ls=streak(res,'L')
        if ws>=4: spots.append(dict(team=t,key='sell_high',label='Sell-high / hot streak',cat='Momentum',why=f"Won {ws} straight"+(f"; covered {cs} straight" if cs>=2 else ''),strength=2 if ws<6 else 3))
        big=d.tail(3); 
        if len(big)==3 and (big.margin<=-14).all(): spots.append(dict(team=t,key='buy_low',label='Buy-low / cold streak',cat='Momentum',why='Lost last 3 by 14+',strength=2))
        elif ls>=4: spots.append(dict(team=t,key='buy_low',label='Buy-low / cold streak',cat='Momentum',why=f"Lost {ls} straight",strength=1))
        tk=len(gv[(gv.game_id==last.gid)&(gv.team!=t)]); gvn=len(gv[(gv.game_id==last.gid)&(gv.team==t)])
        if abs(tk-gvn)>=3: spots.append(dict(team=t,key='turnover_outlier',label=f"Turnover {tk-gvn:+d} last game",cat='Momentum',why=f"{lastdesc}: {gvn} giveaways, {tk} takeaways",strength=2))
        if abs(last.cover)>=17: spots.append(dict(team=t,key='market_outlier',label='Result far from expectations',cat='Momentum',why=f"{lastdesc} — {int(abs(last.cover))} pts {'better' if last.cover>0 else 'worse'} than the closing number",strength=2))
        pf,pa=d.pf.sum(),d.pa.sum(); exp=len(d)*pf**2.37/(pf**2.37+pa**2.37); w=(d.res=='W').sum()+0.5*(d.res=='T').sum()
        one=d[d.margin.abs()<=8]; ow=(one.res=='W').sum(); ol=(one.res=='L').sum()
        if w-exp>=1.5: spots.append(dict(team=t,key='luck_over',label='Record better than scoring margin',cat='Momentum',why=f"{REC[t][0]} but margin says ~{exp:.1f} wins (point differential {int(pf-pa):+d}; {ow}-{ol} in one-score games)",strength=2))
        elif exp-w>=1.5: spots.append(dict(team=t,key='luck_under',label='Record worse than scoring margin',cat='Momentum',why=f"{REC[t][0]} but margin says ~{exp:.1f} wins (point differential {int(pf-pa):+d}; {ow}-{ol} in one-score games)",strength=2))
        if DRAFT[t]<=5: spots.append(dict(team=t,key='tank_watch',label='Tank watch',cat='Motivation',why=f"{REC[t][0]}, currently #{DRAFT[t]} in the draft order",strength=1))
        no=next_opp(t)
        if no and no[1]:
            nrec=REC[no[0]]
            if nrec[1]>=0.6 and REC[o][1]<=0.4:
                prev_strong=REC.get(last.o,('',0))[1]>=0.6
                if prev_strong:
                    spots.append(dict(team=t,key='sandwich',label='Sandwich spot',cat='Motivation',why=f"Between {NAME.get(last.o,last.o)} ({REC[last.o][0]}) ({lastdesc}) and division rival {NAME.get(no[0],no[0])} ({nrec[0]}) next; {NAME.get(o,o)} is {REC[o][0]}",strength=3))
                else:
                    spots.append(dict(team=t,key='lookahead',label='Look-ahead spot',cat='Motivation',why=f"Plays division rival {NAME.get(no[0],no[0])} ({nrec[0]}) next week; {NAME.get(o,o)} is {REC[o][0]}",strength=2))
        # QB situation
        n=starter_info(t,qb)
        if t in OV['qb_note']:
            k,lab,why,stg=OV['qb_note'][t]; spots.append(dict(team=t,key=k,label=lab,cat='Personnel',why=why,strength=stg))
        elif n<=2:
            spots.append(dict(team=t,key='backup_qb',label='Recent QB change',cat='Personnel',why=f"{qb} projected to start — start #{n+1} for this team this season",strength=2))
        for why,stg in OV['out'].get(t,[]):
            spots.append(dict(team=t,key='stars_out',label='Key player(s) newly out',cat='Personnel',why=why,strength=stg))
    # drop qb_former_team if QB changed
    spots=[s for s in spots if not (s['key']=='qb_former_team' and not any(q in s['why'] for q in (G['away']['qb'],G['home']['qb'])))]
    if G['venue'] in ('SoFi Stadium','Ford Field','AT&T Stadium','NRG Stadium','Reliant Stadium','Lucas Oil Stadium','U.S. Bank Stadium','State Farm Stadium'): G['indoor']=True
    w=OV['weather'].get(H)
    if w is not None:
        G['weather']=w['obj']; spots.append(dict(team=None,key='weather',label='Weather',cat='Weather',why=w['why'],strength=w['strength']))
    elif not G.get('indoor'):
        G['weather']=None
    G['spots']=spots; G['score']=sum(s['strength'] for s in spots if not s.get('info'))
    out.append(G)
res=dict(generated=datetime.now(timezone.utc).isoformat(),games=out)
open(sys.argv[6],'w').write('window.SPOTS = '+json.dumps(res)+';\n')
for G in out: print(G['away']['key'],'@',G['home']['key'],G['score'],[(s['team'],s['label']) for s in G['spots'] if s['key'] not in KEEP])
