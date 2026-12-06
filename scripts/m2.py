import pandas as pd, sys, json
p=pd.read_parquet(sys.argv[1]); g=pd.read_csv(sys.argv[2]); g=g[(g.season==2026)&(g.game_type=='REG')]
LAST=int(sys.argv[4]); FIRST_WK=4
done=set(p.game_id.unique())
sc=p[p.play_type.isin(['pass','run'])&(p.two_point_attempt!=1)&p.posteam.notna()]
gv=pd.concat([p.loc[p.interception==1,['game_id','week','posteam']].rename(columns={'posteam':'team'}).assign(kind='INT'),
              p.loc[(p.fumble_lost==1)&(p.interception!=1),['game_id','week','fumbled_1_team']].rename(columns={'fumbled_1_team':'team'}).assign(kind='FUM')])
gm=pd.concat([g[['game_id','week','home_team','away_team','home_score','away_score']].rename(columns={'home_team':'team','away_team':'opp','home_score':'pf','away_score':'pa'}).assign(loc='vs'),
              g[['game_id','week','away_team','home_team','away_score','home_score']].rename(columns={'away_team':'team','home_team':'opp','away_score':'pf','home_score':'pa'}).assign(loc='@')])
gm=gm[gm.game_id.isin(done)]
cols=['YPP','YPP_Diff','YPP_Allowed','SR','SR_D','TO_Diff']; lo={'YPP_Allowed','SR_D'}
def calc(weeks):
    s=sc[sc.week.isin(weeks)]; out=[]
    for t in sorted(gm.team.unique()):
        gl=gm[(gm.team==t)&gm.week.isin(weeks)]
        if gl.empty: continue
        o=s[s.posteam==t]; d=s[s.defteam==t]
        mine=gv[(gv.team==t)&gv.week.isin(weeks)]
        give=len(mine); take=len(gv[gv.game_id.isin(gl.game_id)&(gv.team!=t)])
        r=dict(Team=t,G=len(gl),YPP=o.yards_gained.sum()/len(o),YPP_Allowed=d.yards_gained.sum()/len(d),SR=o.success.mean()*100,SR_D=d.success.mean()*100,TO_Diff=take-give)
        r['YPP_Diff']=r['YPP']-r['YPP_Allowed']
        pp=p[(p.posteam==t)&p.week.isin(weeks)]
        r['FGM']=int((pp.field_goal_result=='made').sum()); r['FGA']=int((pp.field_goal_attempt==1).sum())
        r['INT']=int((mine.kind=='INT').sum()); r['FUM']=int((mine.kind=='FUM').sum()); r['TOD']=int((pp.fourth_down_failed==1).sum())
        if len(weeks)==1:
            x=gl.iloc[0]; res='W' if x.pf>x.pa else 'L' if x.pf<x.pa else 'T'
            r['game']=f"{x['loc']} {x.opp} ({res} {int(x.pf)}-{int(x.pa)})"
        out.append(r)
    df=pd.DataFrame(out)
    for c in cols: df[c+'_rk']=df[c].rank(ascending=c in lo,method='min').astype(int)
    d={}
    for _,r in df.iterrows():
        e={c:(int(r[c]) if c=='TO_Diff' else round(float(r[c]),2 if 'YPP' in c else 1)) for c in cols}
        e.update({c+'_rk':int(r[c+'_rk']) for c in cols}); e['G']=int(r.G); e.update({k:int(r[k]) for k in ['FGM','FGA','INT','FUM','TOD']})
        if 'game' in r and isinstance(r['game'],str): e['wk']=r['game']
        d[r.Team]=e
    return d
out=dict(season=calc(list(range(1,LAST+1))))
for w in range(FIRST_WK,LAST+1): out[f'w{w}']=calc([w])
# game lists
CITY={'Wembley Stadium':'London','Tottenham Hotspur Stadium':'London','Stade de France':'Paris','Bernabeu':'Madrid','FC Bayern Munich Stadium':'Munich','Estadio Banorte':'Mexico City','Maracana Stadium':'Rio','Melbourne Cricket Ground':'Melbourne'}
gg=g[g.week.isin(range(FIRST_WK,LAST+1))&g.home_score.notna()&g.game_id.isin(done)].sort_values(['gameday','gametime','game_id'])
out['games']={f'w{w}':[dict(away=r.away_team,home=r.home_team,as_=int(r.away_score),hs=int(r.home_score),day=r.weekday[:3],intl=(CITY.get(r.stadium,r.stadium) if r.location=='Neutral' else '')) for _,r in gg[gg.week==w].iterrows()] for w in range(FIRST_WK,LAST+1)}
json.dump(out,open(sys.argv[3],'w'))
print({k:len(v) for k,v in out.items() if k!='games'})
