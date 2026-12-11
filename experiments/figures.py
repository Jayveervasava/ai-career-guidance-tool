import json, os, sys
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); OUT = sys.argv[1] if len(sys.argv) > 1 else H
R = json.load(open(H + "/results.json")); S = R["E1_self_retrieval"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.spines.top": False, "axes.spines.right": False})
f, a = plt.subplots(figsize=(4.4, 2.8)); L = ["0", "1", "2", "3"]
for m, c, lab, mk in (("engine", "#eb6834", "Engine (interest+skills+subjects)", "o"), ("skills_subjects_only", "#2a78d6", "Skills + subjects only", "s"), ("interest_only", "#1baf7a", "Interest code only", "^"), ("random", "#999", "Random", "x")):
    a.plot([int(l) for l in L], [S[m][l]["hit@1"] * 100 for l in L], marker=mk, color=c, lw=2, label=lab)
a.set_xticks([0, 1, 2, 3]); a.set_xticklabels(["none", "low", "medium", "high"]); a.set_xlabel("Noise added to the ideal student profile"); a.set_ylabel("Correct career ranked 1st (%)"); a.legend(frameon=False, fontsize=7)
f.tight_layout(); f.savefig(OUT + "/fig_retrieval.png", dpi=230); plt.close()
cnt = sorted(R["E3_coverage"]["counts"].items(), key=lambda kv: -kv[1]); sel = cnt[:8] + cnt[-8:]
f, a = plt.subplots(figsize=(4.4, 3.6)); y = np.arange(len(sel))
a.barh(y, [v / R["E3_coverage"]["students"] * 100 for _, v in sel], color=["#eb6834"] * 8 + ["#2a78d6"] * 8)
a.set_yticks(y); a.set_yticklabels([k[:34] for k, _ in sel], fontsize=7); a.invert_yaxis(); a.axhline(7.5, color="#999", ls=":")
a.set_xlabel("Random students with this career in their top 5 (%)")
f.tight_layout(); f.savefig(OUT + "/fig_coverage.png", dpi=230); plt.close(); print("ok")
