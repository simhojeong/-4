# 스트리밍 알고리즘 비교 실험 (Bloom Filter · Count-Min Sketch · HyperLogLog)

MovieLens 1M 평점 스트림(1,000,209건)을 한 줄씩 읽으며 세 가지 스트리밍 알고리즘을 직접 구현하고,
정확한 결과(Ground Truth: `set`, `dict`)와 정확도·메모리·처리시간을 비교한다.

| 알고리즘 | 스트림에서 묻는 질문 | Ground Truth |
|---|---|---|
| Bloom Filter | 사용자 u가 영화 m을 평가한 적이 있는가? | `set` of (user, movie) |
| Count-Min Sketch | 영화 m은 평점을 몇 번 받았는가? | `Counter` (dict) |
| HyperLogLog | 고유 사용자 / 영화 / (사용자,영화) 쌍은 몇 개인가? | `set` 크기 |

## 파일 구성
- `algorithms.py` — 세 알고리즘 구현 (해시 함수로 `mmh3`만 사용, 나머지는 직접 구현)
- `experiments.py` — 기본 실험 + 파라미터 비교 실험, `results/results.json` 생성
- `plots.py` — 결과 그래프 `results/fig_*.png` 생성

## 실행 방법
```bash
pip install -r requirements.txt
# https://files.grouplens.org/datasets/movielens/ml-1m.zip 다운로드 후 압축 해제
python experiments.py --data ml-1m/ratings.dat --out results
python plots.py results
python build_report.py   # 보고서 HTML 생성 (선택)
```

## 주요 결과 (MovieLens 1M, 기본 파라미터)
| | 스트리밍 자료구조 | 정확 계산 | 정확도 |
|---|---|---|---|
| Bloom Filter (m/n≈9.6, k=7) | 1.1 MB | set 79 MB | FPR 0.98% (이론 1.00%), FN 0 |
| Count-Min Sketch (w=2719, d=5) | 53 KB | Counter 300 KB | 100% 영화가 εN 상한 이내 |
| HyperLogLog (p=12) | 4 KB | set 79 MB | 고유 쌍 100만 개 오차 -1.0% |

그래프와 전체 수치는 `results/` 폴더 참고.
