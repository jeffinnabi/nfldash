import pandas as pd, re, json, sys
p=pd.read_parquet(sys.argv[1]); r=pd.read_parquet(sys.argv[2]); wk=int(sys.argv[3])
r=r[r.week==r[r.week<=wk].week.max()] if (r.week==wk).sum()==0 else r[r.week==wk]
pos={(a.team,str(int(a.jersey_number)) if pd.notna(a.jersey_number) else ''):(a.position,a.full_name) for _,a in r.iterrows()}
out={}
for gid,x in p[p.week==wk].groupby('game_id'):
    x=x.sort_values(['qtr','game_seconds_remaining'],ascending=[True,False])
    lst=[]
    for i,a in x.iterrows():
        d=str(a.desc)
        for m in re.finditer(r'([A-Z]{2,3})-(\d+)-([A-Za-z\.\'\- ]+?) was injured during the play',d):
            t,j,nm=m.groups(); ps,full=pos.get((t,j),('?',nm))
            later=x[x.index>i] if False else x[(x.qtr>a.qtr)|((x.qtr==a.qtr)&(x.game_seconds_remaining<a.game_seconds_remaining))]
            ret=later.desc.str.contains(re.escape(f'{t}-{j}-{nm} has returned'),na=False).any()
            # did they record a play later (passer/rusher/receiver)?
            act=later[(later.passer_player_name==nm)|(later.rusher_player_name==nm)|(later.receiver_player_name==nm)]
            lst.append(dict(team=t,pos=ps,name=full,short=nm,q=int(a.qtr),time=a.time,returned=bool(ret or len(act)>0),later_plays=int(len(act))))
    # QB changes: dropbacks per passer per team
    qb={}
    for t,y in x[x.qb_dropback==1].groupby('posteam'):
        c=y.groupby('passer_player_name').size().sort_values(ascending=False)
        qb[t]={k:int(v) for k,v in c.items() if pd.notna(k)}
    out[gid]=dict(inj=lst,qb=qb)
json.dump(out,open(sys.argv[4],'w'))
for k,v in out.items():
    print(k[8:], [(i['team'],i['pos'],i['name'],f"Q{i['q']} {i['time']}",'ret' if i['returned'] else 'NO RETURN',i['later_plays']) for i in v['inj']])
    print('   QBs',{t:q for t,q in v['qb'].items() if len(q)>1})
