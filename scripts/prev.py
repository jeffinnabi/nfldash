import pandas as pd, json, sys
from datetime import datetime
g=pd.read_csv(sys.argv[1]); d=json.load(open(sys.argv[2])); wk=int(sys.argv[3]); watch=json.load(open(sys.argv[4])) if len(sys.argv)>4 else {}
LN=json.load(open(sys.argv[5])) if len(sys.argv)>5 else {}
VN=json.load(open(sys.argv[6])) if len(sys.argv)>6 else {}
w=g[(g.season==2026)&(g.week==wk)].sort_values(['gameday','gametime'])
CITY={'Wembley Stadium':'London','Tottenham Hotspur Stadium':'London','Stade de France':'Paris','Bernabeu':'Madrid','FC Bayern Munich Stadium':'Munich','Estadio Banorte':'Mexico City'}
sched=g[(g.season==2026)&(g.week==wk-1)]
pend=set(sched[sched.home_score.isna()].home_team)|set(sched[sched.home_score.isna()].away_team)
def prev(t):
    for n in range(wk-1,3,-1):
        k=f'w{n}'
        if k in d and t in d[k]:
            gm=[x for x in d['games'][k] if t in (x['away'],x['home'])][0]
            return dict(k=k,gid=f"2026_{n:02d}_{gm['away']}_{gm['home']}",pend=t in pend)
out=[]
SKIP=set(sys.argv[7].split(',')) if len(sys.argv)>7 else set()
for _,r in w.iterrows():
    if r.away_team+'_'+r.home_team in SKIP: continue
    sp=r.spread_line
    line='PK' if sp==0 else (f"{r.home_team} -{abs(sp):g}" if sp>0 else f"{r.away_team} -{abs(sp):g}")
    t=datetime.strptime(r.gametime,'%H:%M').strftime('%-I:%M %p')
    out.append(dict(away=r.away_team,home=r.home_team,day=r.weekday[:3],time=t,line=line,total=float(r.total_line),ar=int(r.away_rest),hr=int(r.home_rest),
      intl=CITY.get(r.stadium,r.stadium) if r.location=='Neutral' else '',pa=prev(r.away_team),ph=prev(r.home_team),
      ia=watch.get(r.away_team,''),ih=watch.get(r.home_team,'')))
    o=LN.get(r.away_team+'_'+r.home_team)
    if o:
        out[-1]['lm']=dict(of=o[0][0],os=o[0][1],ot=o[1],nf=o[2][0],ns=o[2][1],nt=o[3],closed=o[4]); out[-1]['line']=f"{o[2][0]} {o[2][1]:g}"; out[-1]['total']=o[3]
    v=VN.get(r.home_team)
    if v: out[-1]['wx']=dict(venue=v[0],kind=v[1],roof=v[2],**({'fc':v[3]} if len(v)>3 else {}))
d[f'p{wk}']=out
json.dump(d,open(sys.argv[2],'w'))
print(len(out),[(o['away'],o['pa']['k'],o['home'],o['ph']['k']) for o in out])
