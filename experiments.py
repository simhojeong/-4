"""
MovieLens 1M 평점 스트림으로 Bloom Filter / Count-Min Sketch / HyperLogLog 비교 실험

사용법:
    python experiments.py --data ml-1m/ratings.dat --out results

ratings.dat 한 줄 형식:  UserID::MovieID::Rating::Timestamp
파일은 매 실험마다 한 줄씩 다시 읽는다 (전체를 메모리에 올리지 않음).
"""
import argparse
import json
import math
import os
import platform
import random
import sys
import time
import tracemalloc
from collections import Counter

from algorithms import BloomFilter, CountMinSketch, HyperLogLog


# ---------------------------------------------------------------------------
# 스트림 입력
# ---------------------------------------------------------------------------
def stream(path):
    """ratings.dat를 한 줄씩 읽어 (user, movie, rating) 를 내보내는 제너레이터."""
    with open(path, "r", encoding="latin-1") as f:
        for line in f:
            u, m, r, _ = line.rstrip("\n").split("::")
            yield u, m, r


def pair_key(u, m):
    return f"{u}:{m}"


def timed(fn):
    t0 = time.perf_counter()
    out = fn()
    return out, time.perf_counter() - t0


def traced(fn):
    """fn 실행 동안 새로 할당되어 남아 있는 메모리(byte)를 tracemalloc으로 측정."""
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    obj = fn()
    after = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return obj, after - before


# ---------------------------------------------------------------------------
# 기준선: 파싱만 했을 때의 시간 (I/O + split 비용)
# ---------------------------------------------------------------------------
def baseline(path):
    def run():
        n = 0
        for _ in stream(path):
            n += 1
        return n
    n, t = timed(run)
    return {"n": n, "time_s": t, "throughput": n / t}


# ---------------------------------------------------------------------------
# 1) Bloom Filter: (user, movie) 쌍이 스트림에 등장했는지
# ---------------------------------------------------------------------------
def make_negatives(truth, n_neg, seed=0, max_user=6040, max_movie=3952):
    """스트림에 없는 (user, movie) 쌍을 무작위로 생성 (FPR 측정용 질의)."""
    rnd = random.Random(seed)
    neg = []
    while len(neg) < n_neg:
        k = pair_key(rnd.randint(1, max_user), rnd.randint(1, max_movie))
        if k not in truth:
            neg.append(k)
    return neg


def bloom_build(path, m, k):
    bf = BloomFilter(m, k)
    for u, mv, _ in stream(path):
        bf.add(pair_key(u, mv))
    return bf


def exact_set(path):
    s = set()
    for u, mv, _ in stream(path):
        s.add(pair_key(u, mv))
    return s


def bloom_eval(bf, positives_iter, negatives):
    fn = sum(1 for x in positives_iter if x not in bf)
    fp = sum(1 for x in negatives if x in bf)
    return fn, fp / len(negatives)


def exp_bloom_main(path, n, target_fpr, n_neg):
    tmpl = BloomFilter.from_capacity(n, target_fpr)
    bf, t_bf = timed(lambda: bloom_build(path, tmpl.m, tmpl.k))
    truth, t_gt = timed(lambda: exact_set(path))
    _, mem_bf = traced(lambda: bloom_build(path, tmpl.m, tmpl.k))
    _, mem_gt = traced(lambda: exact_set(path))
    negatives = make_negatives(truth, n_neg)
    (fn, fpr), t_q = timed(lambda: bloom_eval(bf, (pair_key(u, m) for u, m, _ in stream(path)), negatives))
    return {
        "target_fpr": target_fpr, "m_bits": bf.m, "k": bf.k, "n_inserted": bf.n,
        "n_unique": len(truth), "n_negative_queries": n_neg,
        "false_negatives": fn, "measured_fpr": fpr, "theoretical_fpr": bf.theoretical_fpr(len(truth)),
        "size_bytes_theory": bf.size_bytes(), "mem_traced_bytes": mem_bf,
        "gt_mem_traced_bytes": mem_gt,
        "time_s": t_bf, "throughput": n / t_bf, "gt_time_s": t_gt, "gt_throughput": n / t_gt,
        "query_time_s": t_q,
    }


def exp_bloom_sweep(path, n, truth_size, negatives):
    # (a) 비트/원소(m/n) 변화, k는 최적값
    by_bits = []
    for bpe in [2, 4, 6, 8, 10, 12, 16, 20]:
        m = bpe * truth_size
        k = max(1, round(bpe * math.log(2)))
        bf, t = timed(lambda: bloom_build(path, m, k))
        fpr = sum(1 for x in negatives if x in bf) / len(negatives)
        by_bits.append({"bits_per_elem": bpe, "m_bits": m, "k": k, "measured_fpr": fpr,
                        "theoretical_fpr": bf.theoretical_fpr(truth_size),
                        "size_bytes": bf.size_bytes(), "time_s": t, "throughput": n / t})
        print(f"  bloom m/n={bpe:>2} k={k:>2}  FPR={fpr:.5f}  t={t:.2f}s", flush=True)
    # (b) m 고정(8 bit/원소), 해시 개수 k 변화
    by_k = []
    m = 8 * truth_size
    for k in range(1, 13):
        bf, t = timed(lambda: bloom_build(path, m, k))
        fpr = sum(1 for x in negatives if x in bf) / len(negatives)
        by_k.append({"k": k, "m_bits": m, "measured_fpr": fpr,
                     "theoretical_fpr": bf.theoretical_fpr(truth_size),
                     "time_s": t, "throughput": n / t})
        print(f"  bloom m/n=8 k={k:>2}  FPR={fpr:.5f}  t={t:.2f}s", flush=True)
    return {"by_bits_per_elem": by_bits, "by_k": by_k}


# ---------------------------------------------------------------------------
# 2) Count-Min Sketch: 영화(MovieID)별 평점 개수
# ---------------------------------------------------------------------------
def cms_build(path, w, d):
    cms = CountMinSketch(w, d)
    for _, mv, _ in stream(path):
        cms.add(mv)
    return cms


def exact_counter(path):
    c = Counter()
    for _, mv, _ in stream(path):
        c[mv] += 1
    return c


def cms_metrics(cms, truth):
    abs_err, rel_err = [], []
    exact = 0
    bound = cms.error_bound()
    within = 0
    for item, true in truth.items():
        est = cms.estimate(item)
        e = est - true
        abs_err.append(e)
        rel_err.append(e / true)
        exact += (e == 0)
        within += (e <= bound)
    # 빈도 구간별 상대오차 (희귀 항목 vs 인기 항목)
    buckets = {"1-9": [], "10-99": [], "100-999": [], "1000+": []}
    for item, true in truth.items():
        e = (cms.estimate(item) - true) / true
        key = "1-9" if true < 10 else "10-99" if true < 100 else "100-999" if true < 1000 else "1000+"
        buckets[key].append(e)
    n = len(truth)
    return {
        "mean_abs_err": sum(abs_err) / n, "max_abs_err": max(abs_err),
        "mean_rel_err": sum(rel_err) / n, "exact_ratio": exact / n,
        "within_bound_ratio": within / n, "eps_N_bound": bound,
        "rel_err_by_freq": {k: (sum(v) / len(v) if v else None, len(v)) for k, v in buckets.items()},
    }


def exp_cms_main(path, n, eps, delta):
    tmpl = CountMinSketch.from_error(eps, delta)
    cms, t = timed(lambda: cms_build(path, tmpl.w, tmpl.d))
    truth, t_gt = timed(lambda: exact_counter(path))
    _, mem = traced(lambda: cms_build(path, tmpl.w, tmpl.d))
    _, mem_gt = traced(lambda: exact_counter(path))
    top = [{"movie": mv, "true": c, "est": cms.estimate(mv)} for mv, c in truth.most_common(10)]
    res = {"eps": eps, "delta": delta, "width": cms.w, "depth": cms.d, "N": cms.N,
           "n_unique": len(truth),
           "size_bytes_theory": cms.size_bytes(), "mem_traced_bytes": mem, "gt_mem_traced_bytes": mem_gt,
           "time_s": t, "throughput": n / t, "gt_time_s": t_gt, "gt_throughput": n / t_gt,
           "top10": top}
    res.update(cms_metrics(cms, truth))
    return res, truth


def exp_cms_sweep(path, n, truth):
    by_w = []
    for w in [64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384]:
        cms, t = timed(lambda: cms_build(path, w, 5))
        r = cms_metrics(cms, truth)
        r.update({"width": w, "depth": 5, "size_bytes": cms.size_bytes(), "time_s": t, "throughput": n / t})
        by_w.append(r)
        print(f"  cms w={w:>5} d=5  MAE={r['mean_abs_err']:.1f}  MRE={r['mean_rel_err']:.3f}  t={t:.2f}s", flush=True)
    by_d = []
    for d in [1, 2, 3, 4, 5, 6, 8, 10]:
        cms, t = timed(lambda: cms_build(path, 512, d))
        r = cms_metrics(cms, truth)
        r.update({"width": 512, "depth": d, "size_bytes": cms.size_bytes(), "time_s": t, "throughput": n / t})
        by_d.append(r)
        print(f"  cms w=512 d={d:>2}  MAE={r['mean_abs_err']:.1f}  MRE={r['mean_rel_err']:.3f}  t={t:.2f}s", flush=True)
    # 같은 메모리(셀 수 w*d = 4096)에서 모양만 바꾸기
    same_mem = []
    for d in [1, 2, 4, 8, 16]:
        w = 4096 // d
        cms, t = timed(lambda: cms_build(path, w, d))
        r = cms_metrics(cms, truth)
        r.update({"width": w, "depth": d, "size_bytes": cms.size_bytes(), "time_s": t, "throughput": n / t})
        same_mem.append(r)
        print(f"  cms w={w:>5} d={d:>2} (w*d=4096)  MAE={r['mean_abs_err']:.1f}", flush=True)
    return {"by_width": by_w, "by_depth": by_d, "same_memory": same_mem}


# ---------------------------------------------------------------------------
# 3) HyperLogLog: 고유 사용자 수 / 고유 영화 수 / 고유 (사용자,영화) 쌍 수
# ---------------------------------------------------------------------------
TARGETS = {
    "users": lambda u, m, r: u,
    "movies": lambda u, m, r: m,
    "pairs": lambda u, m, r: pair_key(u, m),
}


def hll_build(path, p, target, salt=""):
    h = HyperLogLog(p)
    f = TARGETS[target]
    for u, m, r in stream(path):
        h.add(salt + f(u, m, r))
    return h


def exact_unique_set(path, target):
    f = TARGETS[target]
    s = set()
    for u, m, r in stream(path):
        s.add(f(u, m, r))
    return s


def exact_unique(path, target):
    return len(exact_unique_set(path, target))


def exp_hll_main(path, n, p):
    out = {}
    for tg in TARGETS:
        h, t = timed(lambda: hll_build(path, p, tg))
        true, t_gt = timed(lambda: exact_unique(path, tg))
        _, mem = traced(lambda: hll_build(path, p, tg))
        _, mem_gt = traced(lambda: exact_unique_set(path, tg))  # set 자체의 메모리
        est = h.count()
        out[tg] = {"p": p, "registers": h.m, "true": true, "est": est,
                   "rel_err": (est - true) / true, "std_error_theory": h.std_error(),
                   "size_bytes_theory": h.size_bytes(), "mem_traced_bytes": mem,
                   "gt_mem_traced_bytes": mem_gt,
                   "time_s": t, "throughput": n / t, "gt_time_s": t_gt, "gt_throughput": n / t_gt}
        print(f"  hll {tg:<6} true={true} est={est:.0f} err={(est-true)/true:+.4f}", flush=True)
    return out


def exp_hll_sweep(path, n, trues, seeds=5):
    """p=4..16 을 한 번의 스트림 통과로 동시에 갱신 (서로 다른 salt = 다른 해시 시드로 5회 반복)."""
    ps = list(range(4, 17))
    res = {tg: {p: [] for p in ps} for tg in ("users", "pairs")}
    times = {p: [] for p in ps}
    for s in range(seeds):
        salt = f"s{s}|"
        for tg in ("users", "pairs"):
            f = TARGETS[tg]
            for p in ps:
                h = HyperLogLog(p)
                t0 = time.perf_counter()
                for u, m, r in stream(path):
                    h.add(salt + f(u, m, r))
                times[p].append(time.perf_counter() - t0)
                res[tg][p].append((h.count() - trues[tg]) / trues[tg])
        print(f"  hll sweep seed {s} done", flush=True)
    out = []
    for p in ps:
        row = {"p": p, "registers": 1 << p, "size_bytes": 1 << p, "std_error_theory": 1.04 / math.sqrt(1 << p),
               "time_s": sum(times[p]) / len(times[p])}
        for tg in ("users", "pairs"):
            errs = res[tg][p]
            row[f"{tg}_mean_abs_rel_err"] = sum(abs(e) for e in errs) / len(errs)
            row[f"{tg}_rel_errs"] = errs
        out.append(row)
    return out


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="ml-1m/ratings.dat 경로")
    ap.add_argument("--out", default="results")
    ap.add_argument("--neg", type=int, default=200_000, help="Bloom FPR 측정용 음성 질의 수")
    ap.add_argument("--skip-sweep", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    env = {"python": sys.version.split()[0], "platform": platform.platform(),
           "processor": platform.processor() or platform.machine(), "cpu_count": os.cpu_count()}
    print("환경:", env, flush=True)

    base = baseline(args.data)
    n = base["n"]
    print(f"레코드 수 {n:,}, 파싱만 {base['time_s']:.2f}s", flush=True)

    print("[Bloom Filter]", flush=True)
    bloom = exp_bloom_main(args.data, n, 0.01, args.neg)
    print(f"  m={bloom['m_bits']:,} k={bloom['k']} FN={bloom['false_negatives']} FPR={bloom['measured_fpr']:.5f}", flush=True)

    print("[Count-Min Sketch]", flush=True)
    cms, movie_truth = exp_cms_main(args.data, n, 0.001, 0.01)
    print(f"  w={cms['width']} d={cms['depth']} MAE={cms['mean_abs_err']:.2f} MRE={cms['mean_rel_err']:.4f}", flush=True)

    print("[HyperLogLog]", flush=True)
    hll = exp_hll_main(args.data, n, 12)

    results = {"env": env, "baseline": base, "bloom": bloom, "cms": cms, "hll": hll}

    if not args.skip_sweep:
        print("[파라미터 실험]", flush=True)
        truth = exact_set(args.data)
        negatives = make_negatives(truth, args.neg)
        results["bloom_sweep"] = exp_bloom_sweep(args.data, n, len(truth), negatives)
        del truth
        results["cms_sweep"] = exp_cms_sweep(args.data, n, movie_truth)
        trues = {tg: hll[tg]["true"] for tg in ("users", "pairs")}
        results["hll_sweep"] = exp_hll_sweep(args.data, n, trues)

    with open(os.path.join(args.out, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("저장:", os.path.join(args.out, "results.json"))


if __name__ == "__main__":
    main()
