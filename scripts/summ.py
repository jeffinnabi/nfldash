import pandas as pd, numpy as np, json, sys, re, warnings; warnings.filterwarnings('ignore')
p=pd.read_parquet(sys.argv[1]); g=pd.read_csv(sys.argv[2]); out_path=sys.argv[3]; weeks=[int(x) for x in sys.argv[4].split(',')]
g=g[(g.season==2026)&g.week.isin(weeks)&g.home_score.notna()]
def clock(r):
    q=int(r.qtr); return f"{'OT' if q==5 else 'Q'+str(q)} {r.time}" if isinstance(r.time,str) else f"Q{q}"
def spot(r):
    y=r.yardline_100
    if pd.isna(y): return ''
    y=int(y)
    if y==50: return 'midfield'
    return f"{r.defteam} {y}" if y<50 else f"{r.posteam} {100-y}"
def clean(d,n=120):
    d=re.sub(r'^\(\s*:?[\d:]*\)\s*','',str(d)); d=re.sub(r'\((Shotgun|No Huddle|No Huddle, Shotgun|Run formation)\)\s*','',d)
    d=re.sub(r'\s+',' ',d).strip()
    return d if len(d)<=n else d[:n].rsplit(' ',1)[0]+'…'
def sc(a,b,A,B): return f"{A} {int(a)}-{int(b)}" if a>b else (f"{B} {int(b)}-{int(a)}" if b>a else f"tied {int(a)}-{int(a)}")
res={}
for _,G in g.iterrows():
    gid=G.game_id; H,A=G.home_team,G.away_team
    x=p[p.game_id==gid].sort_values(['qtr','game_seconds_remaining','play_id'],ascending=[True,False,True]).reset_index(drop=True)
    if x.empty: continue
    hs,as_=int(G.home_score),int(G.away_score)
    W,L=(H,A) if hs>as_ else (A,H) if as_>hs else (None,None)
    m=abs(hs-as_)
    x['hm']=x.total_home_score-x.total_away_score
    x['pre_hm']=x.hm.shift(1).fillna(0)
    h1=x[x.qtr<=2].iloc[-1]; q3=x[x.qtr<=3].iloc[-1]
    half=sc(h1.total_home_score,h1.total_away_score,H,A); after3=sc(q3.total_home_score,q3.total_away_score,H,A)
    maxH=int(max(0,x.hm.max())); maxA=int(max(0,-x.hm.min()))
    lead=0;changes=0
    for v in x.hm:
        s=np.sign(v)
        if s!=0:
            if lead!=0 and s!=lead: changes+=1
            lead=s
    sc_=x[x.play_type.isin(['pass','run'])&(x.two_point_attempt!=1)]
    def tstats(t,d):
        o=d[d.posteam==t]; return dict(y=int(o.yards_gained.sum()),n=len(o),ypp=o.yards_gained.sum()/max(len(o),1),sr=o.success.mean()*100)
    st={t:tstats(t,sc_) for t in (H,A)}
    gt_mask=((x.qtr>=3)&(x.pre_hm.abs()>=17))|((x.qtr>=4)&(x.pre_hm.abs()>=14)&(x.game_seconds_remaining<=600))
    gt=x[gt_mask]; gts=sc_[gt_mask.loc[sc_.index]]
    ng=sc_[~gt_mask.loc[sc_.index]]
    stn={t:tstats(t,ng) for t in (H,A)}
    tos=[]
    for i,r in x[(x.interception==1)|(x.fumble_lost==1)].iterrows():
        who=r.passer_player_name if r.interception==1 else (r.fumbled_1_player_name or '')
        kind='INT' if r.interception==1 else 'fumble'
        loser=r.posteam; rec=r.defteam
        if r.fumble_lost==1 and r.interception!=1:
            if isinstance(r.fumbled_1_team,str): loser=r.fumbled_1_team
            rec=r.fumble_recovery_1_team if isinstance(r.fumble_recovery_1_team,str) else (H if loser==A else A)
        if rec==loser: continue
        st_play=r.play_type in ('punt','kickoff')
        pre={H:r.total_home_score,A:r.total_away_score}
        nxt=x[(x.index>i)&(x.posteam==rec)&x.play_type.notna()]
        pts=0; how=''
        if r.return_touchdown==1 or (r.touchdown==1 and r.td_team==rec):
            how=f'{rec} returned it for a TD'
        elif not nxt.empty:
            dr=nxt.iloc[0].fixed_drive; dd=x[(x.fixed_drive==dr)]
            endp=dd.index.max()
            after=x.loc[endp]
            nxt2=x[(x.index>endp)]
            if not nxt2.empty and nxt2.iloc[0].extra_point_attempt==1: after=nxt2.iloc[0]
            if nxt2.shape[0]>1 and nxt2.iloc[0].two_point_attempt==1: after=nxt2.iloc[0]
            gain=(after.total_home_score-r.total_home_score) if rec==H else (after.total_away_score-r.total_away_score)
            pts=int(gain); res_=dd.iloc[0].fixed_drive_result
            how=f"{rec} turned it into {pts} pts" if pts>0 else f"{rec} came away empty ({str(res_).lower()})"
        rz=' in the red zone' if (r.yardline_100<=20 and not st_play and loser==r.posteam) else ''
        where=f"at {spot(r)}"
        if st_play: kind='muffed/fumbled ' + ('punt' if r.play_type=='punt' else 'kickoff'); where=''
        tos.append(dict(t=loser,txt=f"{clock(r)}: {loser} {kind}{(' ('+who+')') if who else ''}{(' '+where) if where else ''}{rz}, score {sc(pre[H],pre[A],H,A)}.{(' '+how+'.') if how else ''}",pts=pts,rec=rec))
    misc=[]
    for _,r in x[x.field_goal_result.isin(['missed','blocked'])].iterrows():
        misc.append((r.posteam,f"{clock(r)}: {r.posteam} {int(r.kick_distance) if not pd.isna(r.kick_distance) else ''}-yd FG {'blocked' if r.field_goal_result=='blocked' else 'missed'}, score {sc(r.total_home_score,r.total_away_score,H,A)}."))
    for _,r in x[(x.fourth_down_failed==1)&((x.yardline_100<=45)|(x.qtr>=4))].iterrows():
        misc.append((r.posteam,f"{clock(r)}: {r.posteam} stopped on 4th-and-{int(r.ydstogo)} at {spot(r)}, score {sc(r.total_home_score,r.total_away_score,H,A)}."))
    for _,r in x[(x.touchdown==1)&x.td_team.notna()&(x.td_team!=x.posteam)&(x.interception!=1)&(x.fumble_lost!=1)].iterrows():
        misc.append((r.td_team,f"{clock(r)}: {r.td_team} non-offensive TD — {clean(r.desc,90)}"))
    kp=x[x.wpa.notna()&(x.extra_point_attempt!=1)&(x.play_type!='no_play')|( (x.play_type=='no_play')&x.wpa.notna()&(x.penalty==1))]
    kp=kp.reindex(kp.wpa.abs().sort_values(ascending=False).index).head(3)
    keys=[]
    for _,r in kp.iterrows():
        ben=r.posteam if r.wpa>0 else r.defteam
        keys.append(f"{clock(r)} (+{abs(r.wpa)*100:.0f}% win prob {ben}): {clean(r.desc)}")
    scoring=x[(x.sp==1)&(x.extra_point_attempt!=1)&(x.two_point_attempt!=1)]
    end=[]
    if not scoring.empty:
        r=scoring.iloc[-1]; tm=r.td_team if r.touchdown==1 else r.posteam
        kind='TD' if r.touchdown==1 else ('FG' if r.field_goal_result=='made' else 'safety' if r.safety==1 else 'score')
        pre=r.pre_hm; post_side=np.sign(r.hm)
        late=(r.qtr>=4 and r.game_seconds_remaining<=300) or r.qtr==5
        tag=''
        if late and W and np.sign(pre)!=post_side and ((post_side>0)==(W==H)): tag=' (go-ahead / game-winner)'
        end.append(f"Last score: {tm} {kind}, {clock(r)}{tag}.")
    if L:
        ld=x[(x.posteam==L)&x.play_type.isin(['pass','run','field_goal','punt'])]
        if not ld.empty:
            dr=ld.fixed_drive.iloc[-1]; dd=x[(x.fixed_drive==dr)&(x.posteam==L)]; f=dd.iloc[0]
            deficit=(f.pre_hm if L==A else -f.pre_hm)
            if f.game_seconds_remaining<=360 and deficit<=8 and f.qtr>=4:
                end.append(f"{L}'s last drive: started {clock(f)} at {spot(f)} {'tied' if deficit==0 else 'down '+str(int(deficit))} — ended in {str(dd.fixed_drive_result.iloc[0]).lower().replace('end of half','time running out')}.")
    wdef=0
    if W: wdef=int(maxA if W==H else maxH)
    flow=f"Halftime {half}. After 3Q {after3}. Largest lead: {H} {maxH}, {A} {maxA}. Lead changes: {changes}."
    if W and wdef>=10: flow+=f" {W} came back from {wdef} down."
    give={H:sum(1 for t in tos if t['t']==H),A:sum(1 for t in tos if t['t']==A)}
    ptsoff={H:sum(t['pts'] for t in tos if t['rec']==H),A:sum(t['pts'] for t in tos if t['rec']==A)}
    box=f"Yards {A} {st[A]['y']} ({st[A]['ypp']:.1f}/play, {st[A]['sr']:.0f}% success) vs {H} {st[H]['y']} ({st[H]['ypp']:.1f}/play, {st[H]['sr']:.0f}% success). Turnovers {A} {give[A]}, {H} {give[H]}."
    gtxt=None
    if len(gts)>=8:
        f=gt.iloc[0]
        ph=int(x.total_home_score.iloc[-1]-(x.loc[f.name-1].total_home_score if f.name>0 else 0)); pa=int(x.total_away_score.iloc[-1]-(x.loc[f.name-1].total_away_score if f.name>0 else 0))
        gtxt=f"Started {clock(f)} with the score {sc(f.total_home_score if f.name==0 else x.loc[f.name-1].total_home_score, f.total_away_score if f.name==0 else x.loc[f.name-1].total_away_score,H,A)} ({len(gts)} snaps). Points after that: {A} {pa}, {H} {ph}. YPP without garbage time: {A} {stn[A]['ypp']:.2f}, {H} {stn[H]['ypp']:.2f} (full game {st[A]['ypp']:.2f} / {st[H]['ypp']:.2f})."
    vibe=''
    if W is None:
        vibe=f"Tie. {A if st[A]['ypp']>st[H]['ypp'] else H} had the better per-play numbers ({max(st[A]['ypp'],st[H]['ypp']):.2f} vs {min(st[A]['ypp'],st[H]['ypp']):.2f})."
    else:
        yd=st[W]['ypp']-st[L]['ypp']; tom=give[L]-give[W]
        reasons=[]
        if tom>=2 or (tom>=1 and ptsoff[W]>0): reasons.append(f"turnovers ({W} +{tom}, {ptsoff[W]} pts off them)")
        mL=[t for t,s in misc if t==L and ('FG' in s)]; fL=[t for t,s in misc if t==L and 'stopped' in s]
        if mL: reasons.append(f"{len(mL)} missed/blocked {L} FG{'s' if len(mL)>1 else ''}")
        if fL: reasons.append(f"{len(fL)} failed {L} 4th down{'s' if len(fL)>1 else ''}")
        dW=[s for t,s in misc if t==W and 'non-offensive' in s]
        if dW: reasons.append(f"{W} non-offensive TD")
        why=(' — '+'; '.join(reasons)) if reasons else ''
        gpL=0
        if gtxt:
            gpL=int(re.search(rf"{L} (\d+)",gtxt.split('Points after that:')[1]).group(1))
        if yd<=-0.75: vibe=f"{L} won the box score ({st[L]['ypp']:.2f} vs {st[W]['ypp']:.2f} YPP) and still lost{why}."
        elif m<=8 and yd>=1.25:
            kL=give[W]
            vibe=f"Closer on the scoreboard than on the field: {W} out-gained {L} {st[W]['ypp']:.2f} to {st[L]['ypp']:.2f} per play"+(f"; {L} stayed in it with {kL} takeaway{'s' if kL>1 else ''} worth {ptsoff[L]} pts" if kL else '')+"."
        elif m>=14 and tom>=3 and yd<1.0: vibe=f"Turnover-fueled blowout: {W} was +{tom} in turnovers ({ptsoff[W]} pts off them) but only {yd:+.2f} YPP."
        elif wdef>=10: vibe=f"Comeback: {W} trailed by {wdef} and won by {m}. Per play {W} {yd:+.2f} YPP{why}."
        elif m>=17 and abs(q3.hm)<=7: vibe=f"Close into the 4th ({after3} after three), then {W} pulled away. Per play {W} {yd:+.2f} YPP{why}."
        elif m>=17 and gtxt and gpL>=7: vibe=f"Blowout. {L} scored {gpL} of its points in garbage time, so the final is kinder to {L} than the game was."
        elif m>=10 and yd>=1.0: vibe=f"Dominant, and the numbers agree: {W} {yd:+.2f} YPP{why}."
        elif m>=14 and yd<0.75: vibe=f"Lopsided score, much closer per play ({W} {yd:+.2f} YPP){why}."
        elif any('game-winner' in e for e in end): vibe=f"Decided late"+(f"; {W} was the better team per play ({yd:+.2f} YPP)" if yd>=0.5 else f"; close to even per play ({W} {yd:+.2f} YPP)")+f"{why}."
        elif yd<0.3 and reasons: vibe=f"Even per play ({W} {yd:+.2f} YPP); the difference was{why[2:]}."
        else: vibe=f"The score fit the game: {W} {yd:+.2f} YPP{why}."
    res[gid]=dict(vibe=vibe,flow=flow,end=end,box=box,tos=[t['txt'] for t in tos],misc=[s for _,s in misc],keys=keys,gt=gtxt,wk=int(G.week),away=A,home=H)
json.dump(res,open(out_path,'w'))
print(len(res))
