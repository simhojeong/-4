"""results/results.json → results/fig_*.png"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

for name in ["Noto Sans CJK KR", "NanumGothic", "Malgun Gothic", "AppleGothic"]:
    if any(name in f.name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 150})
C1, C2, C3 = "#2a6fdb", "#e0703a", "#3a9e6b"

out = sys.argv[1] if len(sys.argv) > 1 else "results"
R = json.load(open(os.path.join(out, "results.json"), encoding="utf-8"))


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(out, name), bbox_inches="tight")
    plt.close(fig)


# --- Bloom: m/n vs FPR -------------------------------------------------------
b = R["bloom_sweep"]["by_bits_per_elem"]
fig, ax = plt.subplots(figsize=(5.5, 3.6))
x = [r["bits_per_elem"] for r in b]
ax.semilogy(x, [r["measured_fpr"] for r in b], "o-", color=C1, label="측정 FPR")
ax.semilogy(x, [r["theoretical_fpr"] for r in b], "--", color=C2, label="이론 FPR")
ax.set_xlabel("원소당 비트 수 (m/n), k는 최적값")
ax.set_ylabel("False Positive Rate (log)")
ax.set_title("Bloom Filter: 메모리 대비 FPR")
ax.legend()
save(fig, "fig_bloom_bits.png")

# --- Bloom: k vs FPR (m 고정) -----------------------------------------------
b = R["bloom_sweep"]["by_k"]
fig, ax1 = plt.subplots(figsize=(5.5, 3.6))
x = [r["k"] for r in b]
ax1.plot(x, [r["measured_fpr"] * 100 for r in b], "o-", color=C1, label="측정 FPR")
ax1.plot(x, [r["theoretical_fpr"] * 100 for r in b], "--", color=C2, label="이론 FPR")
ax1.set_xlabel("해시 함수 개수 k  (m/n = 8 고정)")
ax1.set_ylabel("FPR (%)")
ax2 = ax1.twinx()
ax2.bar(x, [r["throughput"] / 1e3 for r in b], alpha=0.18, color=C3, label="처리량")
ax2.set_ylabel("처리량 (천 건/초)")
ax2.grid(False)
ax1.set_zorder(ax2.get_zorder() + 1); ax1.patch.set_visible(False)
h1, l1 = ax1.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, loc="upper right")
ax1.set_title("Bloom Filter: 해시 개수 k의 영향")
save(fig, "fig_bloom_k.png")

# --- CMS: width ---------------------------------------------------------------
c = R["cms_sweep"]["by_width"]
fig, ax = plt.subplots(figsize=(5.5, 3.6))
x = [r["width"] for r in c]
ax.loglog(x, [max(r["mean_abs_err"], 1e-2) for r in c], "o-", color=C1, label="평균 절대오차 (측정)")
ax.loglog(x, [r["eps_N_bound"] for r in c], "--", color=C2, label="이론 상한 εN")
ax.set_xlabel("width w  (depth = 5)")
ax.set_ylabel("오차 (평점 개수, log)")
ax.set_title("Count-Min Sketch: width의 영향")
ax.legend()
save(fig, "fig_cms_width.png")

# --- CMS: depth ---------------------------------------------------------------
c = R["cms_sweep"]["by_depth"]
fig, ax1 = plt.subplots(figsize=(5.5, 3.6))
x = [r["depth"] for r in c]
ax1.plot(x, [r["mean_abs_err"] for r in c], "o-", color=C1, label="평균 절대오차")
ax1.set_yscale("log")
ax1.set_xlabel("depth d  (width = 512)")
ax1.set_ylabel("평균 절대오차 (log)")
ax2 = ax1.twinx()
ax2.plot(x, [r["throughput"] / 1e3 for r in c], "s--", color=C3, label="처리량")
ax2.set_ylabel("처리량 (천 건/초)")
ax2.grid(False)
h1, l1 = ax1.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, loc="upper right")
ax1.set_title("Count-Min Sketch: depth의 영향")
save(fig, "fig_cms_depth.png")

# --- CMS: same memory ---------------------------------------------------------
c = R["cms_sweep"]["same_memory"]
fig, ax = plt.subplots(figsize=(5.5, 3.4))
lbl = [f"{r['width']}×{r['depth']}" for r in c]
ax.bar(lbl, [r["mean_abs_err"] for r in c], color=C1)
ax.set_yscale("log")
ax.set_xlabel("width × depth  (셀 수 4096으로 동일)")
ax.set_ylabel("평균 절대오차 (log)")
ax.set_title("Count-Min Sketch: 같은 메모리, 다른 모양")
save(fig, "fig_cms_shape.png")

# --- HLL: p ------------------------------------------------------------------
h = R["hll_sweep"]
fig, ax = plt.subplots(figsize=(5.5, 3.6))
x = [r["registers"] for r in h]
ax.loglog(x, [r["pairs_mean_abs_rel_err"] * 100 for r in h], "o-", color=C1, label="(사용자,영화) 쌍 ≈100만")
ax.loglog(x, [r["users_mean_abs_rel_err"] * 100 for r in h], "s-", color=C3, label="사용자 6,040")
ax.loglog(x, [r["std_error_theory"] * 100 for r in h], "--", color=C2, label="이론 표준오차 1.04/√m")
ax.set_xlabel("레지스터(버킷) 수 m = 2^p  (= 바이트)")
ax.set_ylabel("평균 |상대오차| (%), 5회 평균")
ax.set_title("HyperLogLog: 버킷 수의 영향")
ax.legend()
save(fig, "fig_hll_p.png")

# --- 메모리 비교 (기본 설정) ----------------------------------------------------
B, Cm, H = R["bloom"], R["cms"], R["hll"]["pairs"]
names = ["Bloom Filter\n(쌍 포함 여부)", "Count-Min\n(영화 빈도)", "HyperLogLog\n(고유 쌍 수)"]
alg = [B["size_bytes_theory"], Cm["size_bytes_theory"], H["size_bytes_theory"]]
gt = [B["gt_mem_traced_bytes"], Cm["gt_mem_traced_bytes"], H["gt_mem_traced_bytes"]]
fig, ax = plt.subplots(figsize=(6, 3.6))
import numpy as np
xi = np.arange(3)
ax.bar(xi - 0.2, [v / 1024 for v in alg], 0.4, color=C1, label="스트리밍 자료구조")
ax.bar(xi + 0.2, [v / 1024 for v in gt], 0.4, color=C2, label="정확 계산(set / dict)")
ax.set_yscale("log")
ax.set_xticks(xi, names)
ax.set_ylabel("메모리 (KB, log)")
ax.set_title("메모리 사용량 비교 (기본 파라미터)")
for i, (a, g) in enumerate(zip(alg, gt)):
    ax.text(i - 0.2, a / 1024, f"{a/1024:,.0f}", ha="center", va="bottom", fontsize=8)
    ax.text(i + 0.2, g / 1024, f"{g/1024:,.0f}", ha="center", va="bottom", fontsize=8)
ax.legend()
save(fig, "fig_memory.png")

# --- 처리량 비교 ---------------------------------------------------------------
fig, ax = plt.subplots(figsize=(6, 3.6))
alg = [B["throughput"], Cm["throughput"], H["throughput"]]
gt = [B["gt_throughput"], Cm["gt_throughput"], H["gt_throughput"]]
ax.bar(xi - 0.2, [v / 1e3 for v in alg], 0.4, color=C1, label="스트리밍 자료구조")
ax.bar(xi + 0.2, [v / 1e3 for v in gt], 0.4, color=C2, label="정확 계산(set / dict)")
ax.axhline(R["baseline"]["throughput"] / 1e3, ls=":", color="gray", label="파싱만 (I/O 기준선)")
ax.set_xticks(xi, names)
ax.set_ylabel("처리량 (천 건/초)")
ax.set_title("처리 속도 비교 (기본 파라미터)")
ax.legend(fontsize=8)
save(fig, "fig_time.png")

print("그림 저장 완료:", out)
