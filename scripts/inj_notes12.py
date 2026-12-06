import pandas as pd, json, sys
r=pd.read_parquet(sys.argv[1]); r=r[r.week==r.week.max()]
inj=json.load(open(sys.argv[2]))
def find(team,short):
    ini,last=short.split('.',1) if '.' in short else ('',short)
    c=r[(r.team==team)&(r.last_name.str.replace(' ','',regex=False).str.lower()==last.replace(' ','').lower())]
    if ini: c=c[c.first_name.str[0].str.upper()==ini[0].upper()]
    return (c.iloc[0].position,c.iloc[0].full_name) if len(c) else ('',short)
# curated notes (sources: NFL.com, Yahoo Sports, CBS Sports, Star Tribune, team reports)
CUR={
'2026_12_LV_CLE':["QB Deshaun Watson (CLE): knee injury scrambling late in the 4th, carted off and admitted to hospital as a precaution. CONFIRMED OUT FOR THE SEASON: fractured tibial plateau and lateral ligament damage (surgery Monday), plus a torn ACL to be repaired later. Shedeur Sanders named the starter.",
                  "LV TE Ian Thomas (ankle) and CB Jermod McCoy (knee) were hurt; CLE WR/KR Malachi Corley (thigh)."],
'2026_12_NO_CIN':["QB Joe Burrow (CIN): limping in the 4th with an ankle issue; called it soreness and says he isn't worried. Played the full game in a steady downpour.",
                  "QB Tyler Shough (NO) was banged up in the 3rd but returned. WR Tee Higgins (hamstring) was inactive for CIN."],
'2026_12_SEA_SF':["QB note (SF): Mac Jones started with Brock Purdy out.",
                  "SF WR Deebo Samuel: shoulder, left in the 4th after 109 scrimmage yards; Shanahan said he'll be in pain for a few days. SF RG Dominick Puni (knee) and CB Renardo Green (knee) also went out."],
'2026_12_TEN_JAX':["OL: JAX LT Walker Little (knee) left in the 3rd and is feared to have a season-ending injury (MRI pending). He'd be the second Jaguars LT lost for the year after Anton Harrison; Cole Van Lanen is the likely fill-in at Chicago.",
                   "JAX TE Brenton Strange and CB Jarrian Jones did not return. RB Bhayshul Tuten was inactive."],
'2026_12_BAL_HOU':["QB note (BAL): Jacoby Brissett started (Lamar Jackson on IR).",
                   "HOU DE Will Anderson Jr. (NFL sack leader) was poked in the eye on Baltimore's first drive, did not return and went to a hospital for evaluation; Ryans said Monday he avoided a serious injury and is expected to be available Sunday. HOU was already without DE Danielle Hunter."],
'2026_12_WAS_ARI':["QB note (ARI): Josh Johnson was benched midway through the 4th after four turnovers (3 INTs, lost fumble on a botched snap); Kedon Slovis finished 8/11 for 98 and a TD. ARI RB Bam Knight did not return.",
                   "WAS WR Luke McCaffrey did not return."],
'2026_12_NE_LAC':["QB note: NE started Tommy DeVito with Drake Maye out (fibula); LAC started DJ Uiagalelei with Justin Herbert out (concussion). NE was also without WR A.J. Brown (hamstring, IR).",
                  "LAC RB Kimani Vidal and NE WR Mack Hollins did not return."],
'2026_12_NYJ_MIA':["MIA OT Austin Jackson (knee) was hurt and listed questionable to return; MIA WR Malik Washington was carted off with a knee injury.",
                   "NYJ rookie edge David Bailey hurt his knee after setting the Jets' rookie sack record but is optimistic. NYJ OT Armand Membou was hurt in the 1st but returned."],
'2026_12_NYG_IND':["QB note (IND): Anthony Richardson started. QB note (NYG): J.J. McCarthy started.",
                   "NYG S Tyler Nubin was evaluated for a concussion. IND was without OT Jalen Travis (knee)."],
'2026_12_GB_LA':["OL: GB G Kevin Zeitler (back in the lineup after a triceps injury) left in the 2nd and did not return. LA OL Bill Murray did not return; OL Warren McClendon Jr. was hurt but returned.",
                 "GB WR Christian Watson did not return."],
'2026_12_CAR_TB':["QB Baker Mayfield (TB) was sacked six times and threw two INTs, including one in the red zone. He's playing through a foot injury and the Week 3 thumb dislocation, and says the misses were 'not injury-related at all'. He blamed poor footing on the Raymond James grass.",
                  "No CAR injuries logged. CAR's O-line kept Bryce Young clean on both TD passes (22/29, 304 yards); Chuba Hubbard ran for 198 yards and 3 TDs."],
'2026_12_DEN_PIT':["QB note (PIT): Mason Rudolph started."],
}
out={}
for gid,v in inj.items():
    cur=CUR.get(gid,[])
    blob=' '.join(cur)
    extra=[]
    for i in v['inj']:
        ps,full=find(i['team'],i['short'])
        last=i['short'].split('.',1)[-1]
        if last in blob: continue
        if not ps: ps=i.get('pos','') if i.get('pos','?')!='?' else ''
        if full==i['short'] and i.get('name'): full=i['name']
        extra.append(f"{i['team']} {ps+' ' if ps else ''}{full} (Q{i['q']}{', returned' if i['returned'] else ', no return noted'})")
    lst=list(cur)
    if extra: lst.append("Also logged as injured in the play-by-play: "+'; '.join(extra)+'.')
    out[gid]=lst
json.dump(out,open(sys.argv[3],'w'))
for k,v in out.items(): print(k[8:],v[-1][:160])
