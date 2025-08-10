import streamlit as st
import pandas as pd
import random
import numpy as np
import plotly.express as px

# 1. Load & merge player data
@st.cache_data
def load_players():
    players = pd.read_csv("data/all_players.csv")
    pos_df = pd.read_csv("data/position.csv")
    players.columns = players.columns.str.lower().str.strip()
    pos_df.columns = pos_df.columns.str.lower().str.strip()
    if "position" not in players.columns:
        for alt in ["alternative positions", "play style"]:
            if alt in players.columns:
                players.rename(columns={alt: "position"}, inplace=True)
                break
    pos_df.rename(columns={"position": "primary_position"}, inplace=True)
    merged = players.merge(pos_df, on="name", how="left")
    return merged.drop_duplicates(subset="name")

players = load_players()

# 2. Stats & formations
STATS = ["ovr","pac","sho","pas","dri","def","phy"]
FORMATIONS = {
    "4-4-2":   {"def":4,"mid":4,"att":2},
    "4-3-3":   {"def":4,"mid":3,"att":3},
    "3-5-2":   {"def":3,"mid":5,"att":2},
    "4-2-3-1": {"def":4,"mid":5,"att":1},
    "3-4-3":   {"def":3,"mid":4,"att":3},
    "5-3-2":   {"def":5,"mid":3,"att":2},
    "4-5-1":   {"def":4,"mid":5,"att":1}
}
GK_QUOTA = 1
SIMULATIONS = 20

# 3. Helpers

def position_group(pos):
    defs = {"CB","LB","RB","LWB","RWB"}
    mids = {"CM","CDM","CAM","LM","RM"}
    atts = {"ST","CF","LW","RW"}
    if pd.isna(pos): return "other"
    p = pos.strip().upper()
    if p=="GK": return "gk"
    if p in defs: return "def"
    if p in mids: return "mid"
    if p in atts: return "att"
    return "other"

def sample_team(df, quotas):
    team=[]
    # GK
    gk_pool = df[df["primary_position"].map(position_group)=="gk"]["name"].unique().tolist()
    team += random.sample(gk_pool, GK_QUOTA)
    # other positions
    for grp,cnt in quotas.items():
        pool = df[df["primary_position"].map(position_group)==grp]["name"].unique().tolist()
        team += random.sample(pool, cnt)
    return team

def compare_lineups(home, away, df, stat, quotas):
    def bucket(team):
        b={g:[] for g in quotas}
        for nm in team:
            grp = position_group(df.loc[df["name"]==nm,"primary_position"].iloc[0])
            if grp in b: b[grp].append(nm)
        return b
    h_bkt,a_bkt = bucket(home), bucket(away)
    details,hw,aw = [],0,0
    for grp in quotas:
        for h_nm,a_nm in zip(h_bkt.get(grp,[]),a_bkt.get(grp,[])):
            h_val = df.loc[df["name"]==h_nm,stat].iat[0]
            a_val = df.loc[df["name"]==a_nm,stat].iat[0]
            if h_val>a_val:
                winner, hw = "Home", hw+1
            elif a_val>h_val:
                winner, aw = "Away", aw+1
            else:
                winner = "Draw"
            details.append({
                "Group":grp.capitalize(),
                "HomePlayer":h_nm, f"Home_{stat.upper()}":h_val,
                "AwayPlayer":a_nm, f"Away_{stat.upper()}":a_val,
                "Winner":winner
            })
    return details, hw, aw

def get_heatmap_points(team, quotas, df):
    pos_x={"gk":10,"def":30,"mid":60,"att":85}
    pts=[]
    for grp in quotas:
        names=[nm for nm in team if position_group(df.loc[df["name"]==nm,"primary_position"].iloc[0])==grp]
        n=len(names)
        for i,nm in enumerate(names):
            x=pos_x.get(grp,50)
            y=100*(i+1)/(n+1)
            pts.append({"x":x,"y":y,"Player":nm,"Group":grp.capitalize()})
    return pd.DataFrame(pts)

# --- UI ---
mode = st.sidebar.selectbox("Mode", ["Single Match","Formation Comparison"], key="mode")
stat_choice = st.sidebar.selectbox("Stat to compare", [s.upper() for s in STATS], key="stat")
home_form = st.sidebar.selectbox("Home Formation", list(FORMATIONS.keys()), key="hf")
away_form = st.sidebar.selectbox("Away Formation", list(FORMATIONS.keys()), index=1, key="af")
manual = st.sidebar.checkbox("Manual Team Selection", key="manual")

st.title(f"⚽ FIFA Simulator: {mode}")

if mode=="Single Match":
    quotas=FORMATIONS[home_form]
    home_manual=[]
    away_manual=[]
    if manual:
        # Home manual picks
        gk_pool=players[players["primary_position"].map(position_group)=="gk"]["name"].unique().tolist()
        sel=st.sidebar.multiselect("Home GK (1)", gk_pool, default=gk_pool[:1], key="home_gk")
        if len(sel)==1: home_manual+=sel
        for grp,cnt in quotas.items():
            pool=players[players["primary_position"].map(position_group)==grp]["name"].unique().tolist()
            sel=st.sidebar.multiselect(f"Home {grp.upper()} ({cnt})", pool, default=pool[:cnt], key=f"home_{grp}")
            if len(sel)==cnt: home_manual+=sel
        # Away manual picks (exclude home)
        sel_pool=[p for p in gk_pool if p not in home_manual]
        sel=st.sidebar.multiselect("Away GK (1)", sel_pool, default=sel_pool[:1], key="away_gk")
        if len(sel)==1: away_manual+=sel
        for grp,cnt in quotas.items():
            pool=players[players["primary_position"].map(position_group)==grp]["name"].unique().tolist()
            pool2=[p for p in pool if p not in home_manual]
            sel=st.sidebar.multiselect(f"Away {grp.upper()} ({cnt})", pool2, default=pool2[:cnt], key=f"away_{grp}")
            if len(sel)==cnt: away_manual+=sel
        # Display selected lineups
        if home_manual and away_manual:
            st.subheader("Selected Lineups")
            c1,c2=st.columns(2)
            with c1:
                st.write(f"**Home ({home_form})**")
                for p in home_manual: st.write(f"- {p}")
            with c2:
                st.write(f"**Away ({away_form})**")
                for p in away_manual: st.write(f"- {p}")
    # Simulation button
    if st.sidebar.button("Simulate Match", key="sim"):
        random.seed()
        home_XI = home_manual or sample_team(players,quotas)
        away_XI = away_manual or sample_team(players,quotas)
        # Heatmaps
        st.subheader("Formation Heatmaps")
        df_h=get_heatmap_points(home_XI,quotas,players)
        df_a=get_heatmap_points(away_XI,quotas,players)
        c1,c2=st.columns(2)
        with c1:
            st.write(f"**Home ({home_form})**")
            fig=px.scatter(df_h,x="x",y="y",color="Group",hover_name="Player")
            fig.update_layout(xaxis_range=[0,100],yaxis_range=[0,100])
            st.plotly_chart(fig,use_container_width=True)
        with c2:
            st.write(f"**Away ({away_form})**")
            fig=px.scatter(df_a,x="x",y="y",color="Group",hover_name="Player")
            fig.update_layout(xaxis_range=[0,100],yaxis_range=[0,100])
            st.plotly_chart(fig,use_container_width=True)
        # Head-to-head
        stat=stat_choice.lower()
        details,hw,aw=compare_lineups(home_XI,away_XI,players,stat,quotas)
        st.subheader("Head-to-Head Comparisons")
        st.dataframe(pd.DataFrame(details))
        # Expected Goals & score
        home_att=players.set_index("name").loc[home_XI,["sho","pac"]].mean().mean()
        away_att=players.set_index("name").loc[away_XI,["sho","pac"]].mean().mean()
        home_def=players.set_index("name").loc[home_XI,["def","phy"]].mean().mean()
        away_def=players.set_index("name").loc[away_XI,["def","phy"]].mean().mean()
        k=0.05
        home_xg=max(0,1+k*(home_att-away_def))
        away_xg=max(0,1+k*(away_att-home_def))
        st.subheader("Expected Goals (xG)")
        st.write(f"Home xG: {home_xg:.2f}   Away xG: {away_xg:.2f}")
        hg=np.random.poisson(home_xg)
        ag=np.random.poisson(away_xg)
        st.subheader("Predicted Scoreline")
        st.write(f"**{hg} – {ag}**")
        if hg>ag: st.success("🏆 Predicted Winner: Home Team")
        elif ag>hg: st.error("🏆 Predicted Winner: Away Team")
        else: st.info("🤝 Predicted Result: Draw")
        # Radar
        df_rad=[]
        for team,name in [(home_XI,"Home"),(away_XI,"Away")]:
            for s in STATS:
                df_rad.append({"Team":name,"Stat":s.upper(),"Value":players.set_index("name").loc[team,s].mean()})
        fig_rad=px.line_polar(pd.DataFrame(df_rad),r="Value",theta="Stat",color="Team",line_close=True)
        st.plotly_chart(fig_rad,use_container_width=True)
        # Distribution
        N=200
        hg_dist=np.random.poisson(home_xg,N)
        ag_dist=np.random.poisson(away_xg,N)
        df_dist=pd.DataFrame({"HomeGoals":hg_dist,"AwayGoals":ag_dist})
        fig1=px.histogram(df_dist,x="HomeGoals",nbins=int(hg_dist.max()+1))
        fig2=px.histogram(df_dist,x="AwayGoals",nbins=int(ag_dist.max()+1))
        st.plotly_chart(fig1,use_container_width=True)
        st.plotly_chart(fig2,use_container_width=True)

elif mode=="Formation Comparison":
    quotas_h=FORMATIONS[home_form]
    quotas_a=FORMATIONS[away_form]
    if st.sidebar.button("Compare Formations",key="cmp"):
        random.seed()
        home_XI=sample_team(players,quotas_h)
        away_XI=sample_team(players,quotas_a)
        st.subheader("Sample Lineups")
        cols=st.columns(2)
        with cols[0]:
            st.write(f"**Home ({home_form})**")
            for p in home_XI: st.write(f"- {p}")
        with cols[1]:
            st.write(f"**Away ({away_form})**")
            for p in away_XI: st.write(f"- {p}")
        st.subheader("Formation Heatmaps")
        df_h=get_heatmap_points(home_XI,quotas_h,players)
        df_a=get_heatmap_points(away_XI,quotas_a,players)
        c1,c2=st.columns(2)
        with c1:
            fig_h=px.scatter(df_h,x="x",y="y",color="Group",hover_name="Player")
            fig_h.update_layout(xaxis_range=[0,100],yaxis_range=[0,100])
            st.plotly_chart(fig_h,use_container_width=True)
        with c2:
            fig_a=px.scatter(df_a,x="x",y="y",color="Group",hover_name="Player")
            fig_a.update_layout(xaxis_range=[0,100],yaxis_range=[0,100])
            st.plotly_chart(fig_a,use_container_width=True)
        counts={"Home Wins":0,"Draws":0,"Away Wins":0}
        stat=stat_choice.lower()
        for _ in range(SIMULATIONS):
            h2=sample_team(players,quotas_h)
            a2=sample_team(players,quotas_a)
            _,h2w,a2w=compare_lineups(h2,a2,players,stat,quotas_h)
            if h2w>a2w: counts["Home Wins"]+=1
            elif a2w>h2w: counts["Away Wins"]+=1
            else: counts["Draws"]+=1
        st.subheader("Formation Comparison Results")
        st.bar_chart(pd.DataFrame.from_dict(counts,orient="index",columns=["Count"]))
        total=SIMULATIONS
        prob_df=pd.DataFrame({"Outcome":[f"Home ({home_form})","Draw",f"Away ({away_form})"],"Probability":[counts["Home Wins"]/total,counts["Draws"]/total,counts["Away Wins"]/total]})
        fig=px.pie(prob_df,names="Outcome",values="Probability",color_discrete_sequence=["#1f77b4","#aaaaaa","#ff7f0e"],title="Win Probabilities")
        fig.update_traces(textinfo="label+percent",textposition="inside")
        st.plotly_chart(fig,use_container_width=True)
else:
    st.write("Select a mode and simulate.")
