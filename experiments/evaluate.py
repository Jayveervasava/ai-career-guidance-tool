"""Offline evaluation of the career recommender (no real students; synthetic profiles only).

E1  Self-retrieval: an 'ideal' student built from each career's own profile, with increasing noise.
    Compared with three baselines: interest code only (Holland matching), skills+subjects only, random.
E2  Stability: change one quiz answer by one step; overlap of the top-5 list.
E3  Coverage: 10,000 random students; how often each career reaches the top 5.
E4  Weight sensitivity and the stream rule.
Usage: python experiments/evaluate.py  -> experiments/results.json
"""
import json, os, random, sys
from collections import Counter
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import careerguide.engine as E  # noqa: E402
from careerguide.engine import Profile, load_careers, recommend, score  # noqa: E402
from careerguide.quiz import QUESTIONS, riasec_scores  # noqa: E402
from careerguide.vocab import SKILLS, SUBJECTS, STREAMS  # noqa: E402
def _fast_cos(a, b):  # same value as sklearn cosine_similarity, without per-call overhead
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return 0.0 if na == 0 or nb == 0 else float(a.dot(b) / (na * nb))
E._cos = _fast_cos
C = load_careers(); IDS = [c["id"] for c in C]; rng = random.Random(11); OUT = {}
SUB, SK, ST = list(SUBJECTS), list(SKILLS), [s for s in STREAMS if s != "ANY"]


def ideal_answers(c):
    w = {ch: wt for wt, ch in zip(E.LETTER_WEIGHTS, c["riasec"])}
    return [max(1, min(5, round(1 + 4 * w.get(t, 0.1)))) for t, _ in QUESTIONS]


def noisy(c, level):
    """level 0..3: quiz answers jitter by up to `level` steps; subjects/skills: each kept with p, random extra with q."""
    ans = [max(1, min(5, a + rng.randint(-level, level))) for a in ideal_answers(c)]
    keep, extra = (1.0, 0.9, 0.8, 0.7)[level], (0.0, 0.05, 0.1, 0.2)[level]
    subj = [s for s in c["subjects"] if rng.random() < keep] + [s for s in SUB if s not in c["subjects"] and rng.random() < extra]
    sk = [s for s in c["skills"] if rng.random() < keep] + [s for s in SK if s not in c["skills"] and rng.random() < extra]
    return Profile(interest=riasec_scores(ans), subjects=subj, skills=sk, stream=c["streams"][0])


def ranked(p, method):
    if method == "engine":
        return [r["career"]["id"] for r in recommend(p, C, top=len(C))]
    if method == "interest_only":
        old = dict(E.WEIGHTS); E.WEIGHTS.update(interest=1.0, skills=0.0, subjects=0.0)
        out = [r["career"]["id"] for r in recommend(p, C, top=len(C))]; E.WEIGHTS.clear(); E.WEIGHTS.update(old); return out
    if method == "skills_subjects_only":
        old = dict(E.WEIGHTS); E.WEIGHTS.update(interest=0.0, skills=0.6, subjects=0.4)
        out = [r["career"]["id"] for r in recommend(p, C, top=len(C))]; E.WEIGHTS.clear(); E.WEIGHTS.update(old); return out
    ids = IDS[:]; rng.shuffle(ids); return ids


def self_retrieval(method, level, reps=25):
    h1 = h5 = mrr = 0; n = 0
    for c in C:
        for _ in range(reps):
            r = ranked(noisy(c, level), method); k = r.index(c["id"]) + 1
            h1 += k == 1; h5 += k <= 5; mrr += 1 / k; n += 1
    return {"hit@1": h1 / n, "hit@5": h5 / n, "mrr": mrr / n}


OUT["E1_self_retrieval"] = {m: {str(l): self_retrieval(m, l) for l in range(4)} for m in ("engine", "interest_only", "skills_subjects_only", "random")}
# near-duplicate careers: which careers are confused with each other at noise 0
conf = Counter()
for c in C:
    r = ranked(noisy(c, 0), "engine")
    if r[0] != c["id"]: conf[(c["name"], next(x["name"] for x in C if x["id"] == r[0]))] += 1
OUT["E1_confusions_noise0"] = [list(k) for k in conf]


def random_student():
    ans = [rng.randint(1, 5) for _ in QUESTIONS]
    return Profile(interest=riasec_scores(ans), subjects=rng.sample(SUB, rng.randint(2, 5)), skills=rng.sample(SK, rng.randint(2, 6)), stream=rng.choice(ST + ["ANY"])), ans


# E2 stability
jac = []; top1_same = 0; N2 = 2000
for _ in range(N2):
    p, ans = random_student(); a = [r["career"]["id"] for r in recommend(p, C)]
    i = rng.randrange(len(ans)); ans2 = ans[:]; ans2[i] = max(1, min(5, ans2[i] + rng.choice([-1, 1])))
    if ans2 == ans: ans2[i] = 2 if ans[i] == 1 else ans[i] - 1
    p2 = Profile(interest=riasec_scores(ans2), subjects=p.subjects, skills=p.skills, stream=p.stream)
    b = [r["career"]["id"] for r in recommend(p2, C)]
    jac.append(len(set(a) & set(b)) / len(set(a) | set(b))); top1_same += a[0] == b[0]
OUT["E2_stability"] = {"profiles": N2, "mean_top5_jaccard": float(np.mean(jac)), "identical_top5": float(np.mean([j == 1 for j in jac])), "same_top1": top1_same / N2}

# E3 coverage + stream rule
cnt = Counter(); inel = 0; N3 = 10000; per_stream = Counter()
for _ in range(N3):
    p, _a = random_student(); rs = recommend(p, C)
    for r in rs:
        cnt[r["career"]["id"]] += 1; inel += not r["eligible"]
x = np.sort(np.array([cnt.get(i, 0) for i in IDS], dtype=float)); n = len(x)
gini = float((2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum()))
OUT["E3_coverage"] = {"students": N3, "careers": len(C), "never_in_top5": [c["name"] for c in C if cnt.get(c["id"], 0) == 0],
                      "gini": gini, "top5_share_of_most_common_5": float(sum(sorted(cnt.values())[-5:]) / (5 * N3)),
                      "counts": {c["name"]: cnt.get(c["id"], 0) for c in C}, "ineligible_share_of_top5": inel / (5 * N3),
                      "by_category": dict(Counter(c["category"] for c in C))}

# E4 weight sensitivity (self-retrieval hit@5 at noise 2)
sens = {}
for wi in (0.3, 0.4, 0.5, 0.6, 0.7):
    rest = 1 - wi; old = dict(E.WEIGHTS); E.WEIGHTS.update(interest=wi, skills=rest * 0.6, subjects=rest * 0.4)
    sens[str(wi)] = self_retrieval("engine", 2, reps=15); E.WEIGHTS.clear(); E.WEIGHTS.update(old)
OUT["E4_weight_sensitivity"] = sens
json.dump(OUT, open(os.path.join(HERE, "results.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in OUT.items() if k != "E3_coverage"}, indent=1)); print({k: v for k, v in OUT["E3_coverage"].items() if k != "counts"})
