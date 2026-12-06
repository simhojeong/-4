"""results/results.json + 그림 → report.html (Chrome으로 PDF 변환)"""
import json
import os

R = json.load(open("results/results.json", encoding="utf-8"))
B, C, H, BS = R["bloom"], R["cms"], R["hll"], R["bloom_sweep"]
CS, HS = R["cms_sweep"], R["hll_sweep"]
GITHUB = "https://github.com/&lt;본인아이디&gt;/streaming-algorithms"

kb = lambda b: f"{b/1024:,.1f} KB"
mb = lambda b: f"{b/1024/1024:,.1f} MB"
size = lambda b: mb(b) if b >= 1024 * 1024 else kb(b)
pct = lambda x, d=2: f"{x*100:.{d}f}%"
kps = lambda x: f"{x/1e3:,.0f}천 건/s"


def table(head, rows, cls=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def fig(name, cap):
    return f'<figure><img src="results/{name}"><figcaption>{cap}</figcaption></figure>'


rb = C["rel_err_by_freq"]
k_best = min(BS["by_k"], key=lambda r: r["measured_fpr"])
k12 = BS["by_k"][-1]
sm = CS["same_memory"]
sm_best = min(sm, key=lambda r: r["mean_abs_err"])
d1, d10 = CS["by_depth"][0], CS["by_depth"][-1]
hp = {r["p"]: r for r in HS}
ratio_bloom = B["gt_mem_traced_bytes"] / B["size_bytes_theory"]
ratio_hll = H["pairs"]["gt_mem_traced_bytes"] / H["pairs"]["size_bytes_theory"]

html = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<title>스트리밍 알고리즘 비교 실험 보고서</title>
<style>
@page {{ size: A4; margin: 18mm 17mm; }}
body {{ font-family: 'Noto Sans CJK KR','Noto Sans KR',sans-serif; font-size: 10.5pt; line-height: 1.6; color:#1d1d1f; }}
h1 {{ font-size: 19pt; margin: 0 0 4px; }}
.sub {{ color:#555; margin-bottom: 14px; }}
h2 {{ page-break-after: avoid; font-size: 13.5pt; border-bottom: 2px solid #2a6fdb; padding-bottom: 3px; margin-top: 20px; }}
h3 {{ page-break-after: avoid; font-size: 11.5pt; margin: 14px 0 4px; }}
table {{ page-break-inside: avoid; border-collapse: collapse; width: 100%; margin: 6px 0 10px; font-size: 9.5pt; }}
th, td {{ border: 1px solid #ccd; padding: 4px 6px; text-align: center; }}
th {{ background: #eef3fb; }}
td:first-child {{ text-align: left; }}
figure {{ margin: 8px 0; text-align: center; page-break-inside: avoid; }}
figure img {{ width: 78%; }}
.two {{ page-break-inside: avoid; display: flex; gap: 8px; }} .two figure img {{ width: 90%; }} .two figure {{ flex: 1; }}
figcaption {{ font-size: 9pt; color: #555; }}
.box {{ background: #f6f8fc; border-left: 4px solid #2a6fdb; padding: 8px 12px; margin: 8px 0; page-break-inside: avoid; }}
.qa {{ background: #fff8ec; border-left: 4px solid #e0703a; padding: 8px 12px; margin: 10px 0; page-break-inside: avoid; }}
.qa .q {{ font-weight: 700; font-size: 11pt; }}
code {{ background:#f1f1f4; padding: 0 3px; border-radius: 3px; font-size: 9.5pt; }}
.pb {{ page-break-before: always; }}
ul {{ margin: 4px 0; padding-left: 20px; }}
</style></head><body>

<h1>스트리밍 알고리즘 비교 실험 보고서</h1>
<div class="sub">과제4 · Bloom Filter / Count-Min Sketch / HyperLogLog 구현 및 정확도·메모리·처리시간 트레이드오프 분석<br>
바이오소재공학과 심호정 · 2026.12<br>
<b>소스코드: {GITHUB}</b></div>

<div class="box"><b>요약.</b> MovieLens 1M 평점 {R['baseline']['n']:,}건을 한 줄씩 흘려보내며 세 알고리즘을 직접 구현·비교했다.
Bloom Filter는 정확한 <code>set</code>의 약 <b>1/{ratio_bloom:.0f}</b> 메모리({size(B['size_bytes_theory'])})로 FPR {pct(B['measured_fpr'])}(이론 {pct(B['theoretical_fpr'])}), False Negative 0건을 보였다.
HyperLogLog는 <b>4 KB</b>로 고유 (사용자,영화) 쌍 100만 개를 오차 {pct(abs(H['pairs']['rel_err']))}로 추정했다(set 대비 약 1/{ratio_hll:,.0f}).
Count-Min Sketch는 인기 영화 빈도는 거의 정확했지만 평점 10개 미만 희귀 영화는 평균 상대오차가 {rb['1-9'][0]*100:.0f}%에 달했다.
파라미터를 키운다고 항상 좋아지지 않았다: Bloom Filter의 해시 개수 k가 최적값을 넘으면 FPR이 오히려 증가했다.</div>

<h2>1. 데이터셋 설명</h2>
<p><b>MovieLens 1M</b> (GroupLens, https://files.grouplens.org/datasets/movielens/ml-1m.zip)의 <code>ratings.dat</code>를 사용했다.
한 줄이 평점 이벤트 하나(<code>UserID::MovieID::Rating::Timestamp</code>)이므로 "사용자 평점 이벤트 스트림"으로 그대로 처리할 수 있다.</p>
{table(["항목", "값"], [
    ["레코드(평점) 수", f"{R['baseline']['n']:,} (조건: 100,000 이상 충족)"],
    ["고유 사용자 수", f"{H['users']['true']:,}"],
    ["고유 영화 수", f"{H['movies']['true']:,}"],
    ["고유 (사용자, 영화) 쌍", f"{H['pairs']['true']:,} (모든 평점이 서로 다른 쌍)"],
    ["파일 크기 / 형식", "24.6 MB / 텍스트(구분자 ::)"],
    ["처리 방식", "파일을 한 줄씩 읽는 제너레이터, 전체 적재 없음"],
])}
<p>영화별 평점 수는 롱테일 분포다. 고유 영화 {C['n_unique']:,}개 중 평점 1~9개가 {rb['1-9'][1]}편, 10~99개 {rb['10-99'][1]}편, 100~999개 {rb['100-999'][1]}편, 1000개 이상 {rb['1000+'][1]}편이다. 이 분포가 Count-Min Sketch 오차에 큰 영향을 준다(6절).</p>

<h2>2. 선택한 알고리즘 개요</h2>
<p>과제 요구(2개 이상) 중 추천 알고리즘 2종에 HyperLogLog를 추가해 총 3종을 구현했다. 알고리즘마다 스트림에 서로 다른 질문을 던진다.</p>
{table(["알고리즘", "스트림에 던진 질문", "핵심 아이디어", "오차 특성", "Ground Truth"], [
    ["Bloom Filter", "사용자 u가 영화 m을 평가했는가?", "m비트 배열에 k개 해시 위치를 1로 설정, 질의 시 모두 1이면 '있음'", "False Negative 0, False Positive만 존재<br>FPR ≈ (1−e<sup>−kn/m</sup>)<sup>k</sup>", "(u,m) 문자열 <code>set</code>"],
    ["Count-Min Sketch", "영화 m은 평점을 몇 번 받았나?", "d×w 카운터 행렬, 행마다 해시 위치 +1, 질의 시 d개 중 최솟값", "과대추정만 발생<br>확률 1−δ로 오차 ≤ εN (w=⌈e/ε⌉, d=⌈ln 1/δ⌉)", "<code>Counter</code>(dict)"],
    ["HyperLogLog", "고유 사용자/영화/쌍은 몇 개인가?", "해시 상위 p비트로 버킷 선택, 나머지 비트의 선행 0 개수 최댓값 기록 → 조화평균", "표준오차 ≈ 1.04/√m (m=2<sup>p</sup>)", "<code>set</code> 크기"],
])}

<h2>3. 구현 방식</h2>
<ul>
<li><b>언어/구조:</b> Python으로 세 자료구조를 직접 구현했다(<code>algorithms.py</code>). 외부 라이브러리는 해시 함수 <b>mmh3</b>(MurmurHash3)만 사용했다.</li>
<li><b>해시:</b> 128비트 MurmurHash3를 64비트 두 개(h1, h2)로 나누고 <b>double hashing</b> g<sub>i</sub>(x) = h1 + i·h2 (mod m)로 k개 해시를 만들었다(Kirsch &amp; Mitzenmacher, 2006). 해시를 k번 계산하지 않아도 되므로 빠르고, 독립 해시와 FPR이 거의 같다. h2는 홀수로 강제해 모든 위치를 순회할 수 있게 했다.</li>
<li><b>Bloom Filter:</b> <code>bytearray</code>를 비트 배열로 사용(비트 시프트로 접근). 예상 원소 수 n과 목표 FPR로 최적 m = −n·ln p / (ln 2)², k = (m/n)·ln 2 를 계산하는 생성자를 두었다.</li>
<li><b>Count-Min Sketch:</b> 행마다 다른 열 위치(같은 double hashing, 다른 시드), 추정값은 d개 카운터의 최솟값. 이론 오차 상한 εN 계산 함수를 포함했다.</li>
<li><b>HyperLogLog:</b> 64비트 해시의 상위 p비트로 레지스터를 고르고 나머지 비트의 (선행 0 개수+1) 최댓값을 저장한다. 추정값이 2.5m 이하이면 <b>Linear Counting 보정</b>(빈 레지스터 비율 이용)을 적용했다.</li>
<li><b>스트리밍 처리:</b> <code>stream()</code> 제너레이터가 파일을 한 줄씩 읽어 (user, movie, rating)을 내보낸다. 실험마다 파일을 처음부터 다시 읽으며, 데이터를 리스트로 적재하지 않는다.</li>
<li><b>측정:</b> 시간은 <code>time.perf_counter</code>, 메모리는 자료구조의 이론 크기(바이트)와 <code>tracemalloc</code>으로 측정한 실제 할당량을 함께 기록했다. Bloom FPR은 스트림에 없는 (u,m) 쌍 200,000개를 무작위로 만들어(시드 고정) 질의했다.</li>
</ul>

<h2>4. 실험 환경</h2>
{table(["항목", "내용"], [
    ["CPU / 메모리", "Intel Xeon @ 2.30GHz, 2 vCPU / 7 GB RAM"],
    ["OS", "Linux x86_64 (glibc 2.39)"],
    ["언어 / 라이브러리", f"Python {R['env']['python']}, mmh3 5.3.2, matplotlib 3.11.2 (그래프)"],
    ["실행", "단일 프로세스, 단일 스레드. 각 측정은 1회 실행값(HyperLogLog 파라미터 실험만 5회 평균)"],
    ["기준선", f"파일 읽기+파싱만 할 때 {R['baseline']['time_s']:.2f}초 ({kps(R['baseline']['throughput'])})"],
])}

<h2>5. 파라미터 설정</h2>
<h3>5.1 기본 실험 (6~8절의 비교에 사용)</h3>
{table(["알고리즘", "설정 근거", "결정된 파라미터", "자료구조 크기"], [
    ["Bloom Filter", "n = 1,000,209, 목표 FPR 1%", f"m = {B['m_bits']:,} bit, k = {B['k']}", size(B['size_bytes_theory'])],
    ["Count-Min Sketch", "ε = 0.001, δ = 0.01", f"w = {C['width']:,}, d = {C['depth']}", f"{size(C['size_bytes_theory'])} (4바이트 카운터 기준)"],
    ["HyperLogLog", "표준오차 약 1.6% 목표", "p = 12 (레지스터 4,096개)", "4.0 KB (1바이트 레지스터)"],
])}
<h3>5.2 파라미터 비교 실험 (선택 항목)</h3>
{table(["알고리즘", "변화시킨 파라미터", "고정 조건"], [
    ["Bloom Filter", "원소당 비트 수 m/n = 2, 4, 6, 8, 10, 12, 16, 20", "k = 최적값 round((m/n)·ln2)"],
    ["Bloom Filter", "해시 개수 k = 1 ~ 12", "m/n = 8"],
    ["Count-Min Sketch", "width w = 64 ~ 16,384", "d = 5"],
    ["Count-Min Sketch", "depth d = 1 ~ 10", "w = 512"],
    ["Count-Min Sketch", "(w, d) = (4096,1), (2048,2), (1024,4), (512,8), (256,16)", "셀 수 w·d = 4,096 (같은 메모리)"],
    ["HyperLogLog", "p = 4 ~ 16 (레지스터 16 ~ 65,536)", "해시 시드 5개로 반복, |상대오차| 평균"],
])}

<h2 class="pb">6. 정확도 비교 결과</h2>
<h3>6.1 기본 파라미터 결과</h3>
{table(["알고리즘", "지표", "측정값", "이론값/참고"], [
    ["Bloom Filter", "False Negative", f"{B['false_negatives']}건 / {B['n_inserted']:,}건", "0 (구조상 불가능)"],
    ["", "False Positive Rate", f"<b>{pct(B['measured_fpr'], 3)}</b> (200,000 질의)", f"{pct(B['theoretical_fpr'], 3)}"],
    ["Count-Min Sketch", "평균 절대오차 / 최대오차", f"{C['mean_abs_err']:.1f} / {C['max_abs_err']}", f"상한 εN = {C['eps_N_bound']:.0f}"],
    ["", "오차가 상한 이내인 영화 비율", f"<b>{pct(C['within_bound_ratio'], 1)}</b>", "≥ 99% (δ = 0.01)"],
    ["", "정확히 맞힌 영화 비율", pct(C['exact_ratio'], 1), "-"],
    ["", "평균 상대오차", pct(C['mean_rel_err'], 1), "희귀 영화가 크게 끌어올림"],
    ["HyperLogLog", "고유 사용자 (참값 6,040)", f"{H['users']['est']:,.0f} ({H['users']['rel_err']*100:+.2f}%)", "표준오차 ±1.63%"],
    ["", "고유 영화 (참값 3,706)", f"{H['movies']['est']:,.0f} ({H['movies']['rel_err']*100:+.2f}%)", "표준오차 ±1.63%"],
    ["", "고유 쌍 (참값 1,000,209)", f"{H['pairs']['est']:,.0f} ({H['pairs']['rel_err']*100:+.2f}%)", "표준오차 ±1.63%"],
])}
<p>세 알고리즘 모두 이론에서 예측한 범위 안의 오차를 보였다. Bloom Filter FPR은 이론값과 0.02%p 차이였고, HyperLogLog 세 추정치는 모두 1표준오차(1.63%) 이내였다.</p>

<h3>6.2 Count-Min Sketch: 빈도 구간별 상대오차</h3>
{table(["영화의 실제 평점 수", "영화 수", "평균 상대오차"], [[k, v[1], pct(v[0], 1)] for k, v in rb.items()])}
<p>CMS의 오차는 <b>절대량</b>(εN ≈ {C['eps_N_bound']:.0f})으로 보장되므로, 빈도가 작은 항목일수록 상대오차가 폭발한다. 실제 평점이 3개인 영화에 충돌로 15가 더해지면 상대오차는 500%가 된다.
반면 상위 10개 인기 영화는 대부분 정확히 맞혔다(예: 1위 영화 참값 {C['top10'][0]['true']:,} → 추정 {C['top10'][0]['est']:,}).
즉 CMS는 <b>"자주 나오는 항목(heavy hitter)"을 찾는 용도에 적합</b>하고, 희귀 항목의 정확한 개수에는 부적합하다.</p>

<h3 class="pb">6.3 파라미터에 따른 정확도</h3>
<div class="two">{fig("fig_bloom_bits.png", "그림 1. Bloom Filter: 원소당 비트 수와 FPR")}{fig("fig_bloom_k.png", "그림 2. Bloom Filter: 해시 개수 k와 FPR·처리량")}</div>
<div class="two">{fig("fig_cms_width.png", "그림 3. Count-Min Sketch: width와 평균 절대오차")}{fig("fig_cms_depth.png", "그림 4. Count-Min Sketch: depth와 오차·처리량")}</div>
<div class="two">{fig("fig_cms_shape.png", "그림 5. Count-Min Sketch: 같은 메모리, 다른 모양")}{fig("fig_hll_p.png", "그림 6. HyperLogLog: 버킷 수와 상대오차")}</div>
<ul>
<li><b>Bloom Filter (그림 1, 2):</b> 원소당 비트를 2→20으로 늘리면 FPR이 {pct(BS['by_bits_per_elem'][0]['measured_fpr'],1)} → {pct(BS['by_bits_per_elem'][-1]['measured_fpr'],3)}로 지수적으로 감소했다(약 4.8비트마다 1/10). m/n = 8로 고정하고 k를 바꾸면 <b>k = {k_best['k']}에서 FPR 최소({pct(k_best['measured_fpr'])})</b>, k = 12에서는 {pct(k12['measured_fpr'])}로 다시 증가했다. 이론 최적값 8·ln2 ≈ 5.5와 일치한다.</li>
<li><b>Count-Min Sketch (그림 3~5):</b> width를 2배 늘릴 때마다 오차가 크게 줄어, w = 16,384(고유 영화 수의 4.4배)에서 오차가 0이 되었다. depth는 1→10에서 평균 절대오차가 {d1['mean_abs_err']:.0f} → {d10['mean_abs_err']:.0f}로 줄었지만 감소폭이 점점 작아졌다. <b>같은 메모리(셀 4,096개)</b>에서는 {sm_best['width']}×{sm_best['depth']}가 가장 좋았고(MAE {sm_best['mean_abs_err']:.0f}), 256×16은 {sm[-1]['mean_abs_err']:.0f}로 7배 이상 나빴다. 오차 크기는 width가, 오차 발생 확률은 depth가 결정하므로 width를 너무 줄이면 손해다.</li>
<li><b>HyperLogLog (그림 6):</b> 실측 오차가 이론 곡선 1.04/√m을 잘 따랐다. 버킷을 4배 늘려야 오차가 절반으로 준다. p = 16(64 KB)에서 오차 약 {hp[16]['pairs_mean_abs_rel_err']*100:.2f}%였다. 반대로 p = 4~5(16~32 버킷)에서는 오차가 15~30%로 매우 불안정했다.</li>
</ul>

<h2 class="pb">7. 메모리 사용량 비교 결과</h2>
{fig("fig_memory.png", "그림 7. 기본 파라미터에서 스트리밍 자료구조 vs 정확 계산 메모리 (로그 축)")}
{table(["질문", "스트리밍 자료구조 (이론 / tracemalloc)", "정확 계산 (tracemalloc)", "절감 비율"], [
    ["(u,m) 포함 여부", f"Bloom {size(B['size_bytes_theory'])} / {size(B['mem_traced_bytes'])}", f"set {size(B['gt_mem_traced_bytes'])}", f"약 1/{ratio_bloom:.0f}"],
    ["영화별 빈도", f"CMS {size(C['size_bytes_theory'])} / {size(C['mem_traced_bytes'])}", f"Counter {size(C['gt_mem_traced_bytes'])}", f"이론 1/{C['gt_mem_traced_bytes']/C['size_bytes_theory']:.1f}, 실측 거의 같음"],
    ["고유 사용자 수", f"HLL 4.0 KB / {size(H['users']['mem_traced_bytes'])}", f"set {size(H['users']['gt_mem_traced_bytes'])}", f"약 1/{H['users']['gt_mem_traced_bytes']/4096:.0f}"],
    ["고유 (u,m) 쌍 수", f"HLL 4.0 KB / {size(H['pairs']['mem_traced_bytes'])}", f"set {size(H['pairs']['gt_mem_traced_bytes'])}", f"약 1/{ratio_hll:,.0f}"],
])}
<ul>
<li>Bloom Filter와 HyperLogLog는 메모리 절감 효과가 매우 컸다. 특히 HLL은 <b>고유 원소가 6천 개든 100만 개든 똑같이 4 KB</b>를 쓴다. 정확한 set은 원소 수에 비례해 커진다.</li>
<li><b>CMS는 이 데이터에서 메모리 이점이 거의 없었다.</b> 키(영화)가 3,706개뿐이라 정확한 dict도 300 KB에 불과하다. 게다가 Python 리스트는 카운터 하나당 8바이트 포인터와 정수 객체를 쓰므로 실측({size(C['mem_traced_bytes'])})이 이론값(4바이트×셀 = {size(C['size_bytes_theory'])})보다 5배 컸다. CMS의 이점은 키 공간이 매우 클 때(예: IP, URL, (사용자,영화) 쌍) 나타난다. C 배열이나 <code>numpy</code>로 구현하면 실측도 이론값에 가까워진다.</li>
</ul>

<h2 class="pb">8. 처리 시간 비교 결과</h2>
{fig("fig_time.png", "그림 8. 초당 처리량 (기본 파라미터, 높을수록 빠름)")}
{table(["질문", "스트리밍 자료구조", "정확 계산"], [
    ["(u,m) 포함 여부", f"Bloom {B['time_s']:.2f}s ({kps(B['throughput'])})", f"set {B['gt_time_s']:.2f}s ({kps(B['gt_throughput'])})"],
    ["영화별 빈도", f"CMS {C['time_s']:.2f}s ({kps(C['throughput'])})", f"Counter {C['gt_time_s']:.2f}s ({kps(C['gt_throughput'])})"],
    ["고유 (u,m) 쌍 수", f"HLL {H['pairs']['time_s']:.2f}s ({kps(H['pairs']['throughput'])})", f"set {H['pairs']['gt_time_s']:.2f}s ({kps(H['pairs']['gt_throughput'])})"],
])}
<ul>
<li><b>이 실험에서는 정확 계산이 더 빨랐다.</b> Python의 <code>set</code>/<code>dict</code>는 C로 구현된 해시 테이블이지만, 직접 구현한 스트리밍 자료구조는 원소마다 Python 반복문으로 k개(또는 d개) 위치를 계산·갱신하기 때문이다. Bloom(k=7)과 CMS(d=5)는 3~4배 느렸고, 해시 1번·갱신 1번인 HLL은 set과 비슷했다.</li>
<li>해시 개수가 처리 시간을 직접 결정했다. Bloom의 k를 1→12로 늘리면 구축 시간이 {BS['by_k'][0]['time_s']:.2f}s → {k12['time_s']:.2f}s, CMS의 d를 1→10으로 늘리면 {d1['time_s']:.2f}s → {d10['time_s']:.2f}s로 증가했다. HLL은 p와 무관하게 약 0.5s로 일정했다(원소당 연산이 항상 1회).</li>
<li>그래도 세 알고리즘 모두 초당 60만 건 이상을 처리해 실시간 스트림 처리에 충분하다. 정확 계산의 진짜 한계는 속도가 아니라 <b>메모리가 데이터에 비례해 커진다는 점</b>이다. 데이터가 메모리를 넘어서면 정확 계산은 아예 불가능해진다.</li>
</ul>

<h2 class="pb">9. 알고리즘별 장단점 분석</h2>
{table(["알고리즘", "장점", "단점", "적합한 사용처"], [
    ["Bloom Filter", "False Negative 없음<br>메모리 대비 FPR이 지수적으로 감소<br>이론값과 실측이 정확히 일치", "원소 삭제 불가(Counting BF 필요)<br>원소 목록을 꺼낼 수 없음<br>n을 미리 알아야 m, k 설정 가능", "이미 본 항목 걸러내기, 캐시 앞단 필터, 중복 URL/이벤트 제거"],
    ["Count-Min Sketch", "빈도 추정, 과대추정만 하므로 '최소 이만큼'은 보장<br>두 스케치를 더하면 병합 가능", "희귀 항목의 상대오차가 매우 큼<br>키 공간이 작으면 dict보다 이점 없음<br>어떤 키가 있는지는 모름", "인기 항목(heavy hitter) 탐지, 트래픽 상위 IP/URL"],
    ["HyperLogLog", "4 KB로 수백만~수십억 고유값 추정<br>메모리가 원소 수와 무관<br>레지스터별 max로 병합 가능", "개별 원소 질의 불가<br>버킷이 적으면 매우 불안정<br>작은 값에서는 보정 필요", "DAU/MAU, 고유 방문자 수, 고유 검색어 수"],
])}

<h2>10. 결론 및 최종 분석 질문</h2>

<div class="qa"><div class="q">Q1. 정확도와 메모리 사이에는 어떤 trade-off가 있었는가?</div>
<b>세 알고리즘 모두 메모리를 늘리면 정확도가 올라갔지만, 늘어나는 속도는 알고리즘마다 달랐다.</b>
Bloom Filter는 FPR이 메모리에 <b>지수적으로</b> 감소해 가장 효율적이었다(원소당 약 4.8비트 추가마다 FPR 1/10).
CMS의 오차 상한은 width에 <b>반비례</b>(εN = eN/w)하고, HyperLogLog는 <b>1/√m</b>이라 오차를 절반으로 줄이려면 메모리가 4배 필요했다.
반대로 정확 계산(set)은 오차 0을 얻는 대가로 Bloom Filter의 약 {ratio_bloom:.0f}배, HLL의 약 {ratio_hll:,.0f}배 메모리를 썼다.</div>

<div class="qa"><div class="q">Q2. 파라미터 증가가 항상 성능 향상으로 이어졌는가?</div>
<b>아니다.</b> 세 가지 반례를 관찰했다.
① Bloom Filter의 해시 개수 k는 <b>최적값(k = {k_best['k']})을 넘으면 FPR이 다시 증가</b>했다({pct(k_best['measured_fpr'])} → k=12에서 {pct(k12['measured_fpr'])}). 해시가 많아지면 비트 배열이 너무 빨리 1로 차기 때문이다. 처리 시간도 k에 비례해 늘었다.
② CMS의 depth는 메모리가 고정이면 <b>오히려 해롭다</b>: 같은 4,096셀에서 depth 16은 depth 2보다 오차가 7배 이상 컸다. width가 고정이어도 depth 증가의 효과는 점점 작아지는 반면 처리 시간은 선형으로 늘었다.
③ 모든 알고리즘에서 메모리 증가의 효과는 <b>수확 체감</b>이었다. 예를 들어 HLL을 4 KB에서 64 KB로 16배 늘려도 오차는 약 4배만 줄었다.</div>

<div class="qa"><div class="q">Q3. 어떤 알고리즘이 가장 실용적이라고 판단되는가?</div>
<b>HyperLogLog가 가장 실용적이었다.</b> 4 KB 고정 메모리로 고유 쌍 100만 개를 ±1% 수준으로 추정했고(set 대비 약 1/{ratio_hll:,.0f} 메모리), 해시 1회·갱신 1회라 속도도 정확 계산과 비슷했다. 또한 서버나 날짜별로 따로 만든 HLL을 레지스터별 max로 합칠 수 있어 분산 환경에 바로 쓸 수 있다.
Bloom Filter도 이론값과 실측이 거의 같아 예측 가능성이 높지만, 원소 수 n을 미리 알아야 한다. CMS는 이번 데이터처럼 키 수가 적으면 이점이 적었다.</div>

<div class="qa"><div class="q">Q4. 실제 서비스 로그 분석에 적용한다면 어떤 알고리즘을 선택할 것인가?</div>
<b>"무엇을 묻는가"에 따라 고르고, 보통은 함께 쓴다.</b>
<ul>
<li><b>일일 고유 사용자(DAU)·고유 방문자 수</b> → HyperLogLog. 일별 HLL을 합쳐 주간·월간 값을 바로 구할 수 있다. (예: Redis의 PFCOUNT)</li>
<li><b>요청이 가장 많은 상위 URL·IP(이상 트래픽 탐지)</b> → Count-Min Sketch + 상위 k 힙. 인기 항목에서 정확하다는 이번 결과(빈도 1000+ 구간 상대오차 {pct(rb['1000+'][0])})와 잘 맞는다.</li>
<li><b>이미 처리한 이벤트 중복 제거·"처음 본 사용자인가" 판정</b> → Bloom Filter. False Negative가 없으므로 "없다"는 답은 항상 믿을 수 있다.</li>
</ul>
하나만 고르라면 서비스 지표에서 가장 자주 쓰이는 "고유 개수"를 고정 메모리로 다루는 <b>HyperLogLog</b>를 선택하겠다.</div>

<h3>한계</h3>
<ul>
<li>순수 Python 구현이라 처리 시간 비교가 C로 구현된 set/dict에 불리하다. 언어 수준이 같은 비교를 위해서는 numpy/C 구현이 필요하다.</li>
<li>시간은 1회 측정값이므로 수 % 수준의 변동이 있을 수 있다.</li>
<li>MovieLens 1M은 정확 계산도 메모리에 들어가는 크기다. 데이터가 더 클수록 스트리밍 알고리즘의 이점이 커질 것으로 예상된다.</li>
</ul>

<h3>참고문헌</h3>
<ul style="font-size:9.5pt">
<li>B. H. Bloom, "Space/Time Trade-offs in Hash Coding with Allowable Errors," CACM, 1970.</li>
<li>G. Cormode, S. Muthukrishnan, "An Improved Data Stream Summary: The Count-Min Sketch and its Applications," J. Algorithms, 2005.</li>
<li>P. Flajolet et al., "HyperLogLog: the analysis of a near-optimal cardinality estimation algorithm," AofA, 2007.</li>
<li>A. Kirsch, M. Mitzenmacher, "Less Hashing, Same Performance: Building a Better Bloom Filter," ESA, 2006.</li>
<li>F. M. Harper, J. A. Konstan, "The MovieLens Datasets: History and Context," ACM TiiS, 2015.</li>
</ul>

<h3>부록: AI 활용 내역</h3>
<p style="font-size:9.5pt">코드 초안 작성, 실험 스크립트 및 그래프 생성, 보고서 초안 작성에 생성형 AI(Claude)를 활용했다. 실험 결과 수치는 모두 실제 실행 결과(<code>results/results.json</code>)에서 가져왔다.</p>
</body></html>"""

open("report.html", "w", encoding="utf-8").write(html)
print("report.html 생성")
