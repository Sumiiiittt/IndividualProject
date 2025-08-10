import pandas as pd
import numpy as np

def generate_teams(df, formation, seed=None):
    """
    Randomly generate two teams from df according to formation.
    Each team gets exactly formation[pos] players at each position.
    """
    if seed is not None:
        np.random.seed(seed)

    teamA_records = []
    teamB_records = []

    for pos, count in formation.items():
        # filter players who list this as their best position
        df_pos = df[df['Best Position'] == pos]
        if len(df_pos) < 2 * count:
            raise ValueError(
                f"Not enough players for position {pos}: need {2*count}, have {len(df_pos)}"
            )

        # sample 2*count players without replacement
        sampled = df_pos.sample(n=2 * count)
        recs = sampled.to_dict('records')

        # first `count` go to Team A, next `count` go to Team B
        teamA_records.extend(recs[:count])
        teamB_records.extend(recs[count:])

    return pd.DataFrame(teamA_records), pd.DataFrame(teamB_records)

def compare_head_to_head(teamA, teamB, formation, stat_col='OVR'):
    """
    For each position slot, sort both teams by stat_col desc and compare one-to-one.
    Returns a list of matchup dicts and the total wins/draws.
    """
    matchups = []
    a_wins = b_wins = draws = 0

    for pos, count in formation.items():
        # extract and sort each team's players at this position
        dfA = (
            teamA[teamA['Best Position'] == pos]
            .sort_values(stat_col, ascending=False)
            .reset_index(drop=True)
        )
        dfB = (
            teamB[teamB['Best Position'] == pos]
            .sort_values(stat_col, ascending=False)
            .reset_index(drop=True)
        )

        for i in range(count):
            pA = dfA.loc[i]
            pB = dfB.loc[i]

            if pA[stat_col] > pB[stat_col]:
                winner = 'Team A'
                a_wins += 1
            elif pB[stat_col] > pA[stat_col]:
                winner = 'Team B'
                b_wins += 1
            else:
                winner = 'Draw'
                draws += 1

            slot_label = pos if count == 1 else f"{pos}{i+1}"
            matchups.append({
                'Slot': slot_label,
                'Team A': pA['Name'],
                'A OVR': pA[stat_col],
                'Team B': pB['Name'],
                'B OVR': pB[stat_col],
                'Winner': winner
            })

    return matchups, a_wins, b_wins, draws

if __name__ == "__main__":
    # 1) Load your full-player CSV; ensure it has columns: Name, Best Position, OVR
    df = pd.read_csv("all_players.csv")

    # 2) Define the 4-4-2 formation
    formation = {
        'GK': 1,
        'LB': 1,
        'CB': 2,
        'RB': 1,
        'LM': 1,
        'CM': 2,
        'RM': 1,
        'ST': 2
    }

    # 3) Build two random teams (seed for reproducibility)
    teamA, teamB = generate_teams(df, formation, seed=42)

    # 4) Compare head‑to‑head
    matchups, a_wins, b_wins, draws = compare_head_to_head(teamA, teamB, formation)

    # 5) Print each slot’s comparison
    print("\nHEAD‑TO‑HEAD COMPARISONS\n" + "-"*30)
    for m in matchups:
        print(
            f"{m['Slot']}: "
            f"{m['Team A']} ({m['A OVR']}) vs "
            f"{m['Team B']} ({m['B OVR']}) -> "
            f"{m['Winner']}"
        )

    # 6) Summary
    print("\nSUMMARY\n" + "-"*30)
    print(f"Team A wins: {a_wins}")
    print(f"Team B wins: {b_wins}")
    print(f"Draws       : {draws}")

    if a_wins > b_wins:
        overall = "Team A wins the match!"
    elif b_wins > a_wins:
        overall = "Team B wins the match!"
    else:
        overall = "The match is predicted to be a draw."

    print("\nPREDICTION\n" + "-"*30)
    print(overall)
