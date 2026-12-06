"""
스트리밍 알고리즘 직접 구현: Bloom Filter, Count-Min Sketch, HyperLogLog

- 외부 라이브러리는 해시 함수(mmh3, MurmurHash3)만 사용한다.
- 모든 자료구조는 고정 크기 메모리만 사용하며, 원소를 저장하지 않는다.
"""
import math
import mmh3


def _two_hashes(item: str, seed: int = 0):
    """MurmurHash3 128비트 결과를 64비트 해시 2개(h1, h2)로 나눈다.

    Kirsch & Mitzenmacher(2006)의 double hashing 기법:
    g_i(x) = h1(x) + i * h2(x)  (i = 0..k-1)
    로 k개의 독립적인 해시를 만든 것과 거의 같은 성능을 낸다.
    """
    h1, h2 = mmh3.hash64(item, seed, signed=False)
    return h1, h2 | 1  # h2를 홀수로 만들어 모든 위치를 순회할 수 있게 함


# ---------------------------------------------------------------------------
# 1. Bloom Filter
# ---------------------------------------------------------------------------
class BloomFilter:
    """원소 포함 여부를 근사 판정하는 비트 배열.

    - m: 비트 배열 크기(bit),  k: 해시 함수 개수
    - False Negative는 절대 없고, False Positive만 존재한다.
    - 이론 FPR ≈ (1 - e^(-k n / m))^k
    """

    def __init__(self, m: int, k: int):
        if m <= 0 or k <= 0:
            raise ValueError("m, k는 양수여야 합니다")
        self.m = m
        self.k = k
        self.bits = bytearray((m + 7) // 8)  # m비트를 담는 바이트 배열
        self.n = 0  # 삽입 횟수(이론 FPR 계산용)

    @classmethod
    def from_capacity(cls, n: int, fpr: float):
        """예상 원소 수 n, 목표 FPR로 최적 m, k를 계산해 생성."""
        m = math.ceil(-n * math.log(fpr) / (math.log(2) ** 2))
        k = max(1, round(m / n * math.log(2)))
        return cls(m, k)

    def _positions(self, item: str):
        h1, h2 = _two_hashes(item)
        m = self.m
        for i in range(self.k):
            yield (h1 + i * h2) % m

    def add(self, item: str):
        bits = self.bits
        for p in self._positions(item):
            bits[p >> 3] |= 1 << (p & 7)
        self.n += 1

    def __contains__(self, item: str) -> bool:
        bits = self.bits
        for p in self._positions(item):
            if not bits[p >> 3] & (1 << (p & 7)):
                return False  # 하나라도 0이면 '확실히 없음'
        return True  # 모두 1이면 '아마 있음'

    def theoretical_fpr(self, n: int = None) -> float:
        n = self.n if n is None else n
        return (1 - math.exp(-self.k * n / self.m)) ** self.k

    def size_bytes(self) -> int:
        return len(self.bits)


# ---------------------------------------------------------------------------
# 2. Count-Min Sketch
# ---------------------------------------------------------------------------
class CountMinSketch:
    """항목별 빈도를 근사 추정하는 d x w 카운터 행렬.

    - 추정값은 항상 실제값 이상(과대추정만 발생)
    - 확률 1-δ 이상으로  오차 ≤ ε·N  (w = ⌈e/ε⌉, d = ⌈ln(1/δ)⌉)
    """

    def __init__(self, width: int, depth: int):
        if width <= 0 or depth <= 0:
            raise ValueError("width, depth는 양수여야 합니다")
        self.w = width
        self.d = depth
        # 행마다 고정 크기 정수 리스트 (4바이트 카운터로 가정해 크기 보고)
        self.table = [[0] * width for _ in range(depth)]
        self.N = 0  # 스트림 전체 길이

    @classmethod
    def from_error(cls, eps: float, delta: float):
        return cls(math.ceil(math.e / eps), math.ceil(math.log(1 / delta)))

    def _cols(self, item: str):
        h1, h2 = _two_hashes(item, seed=17)
        w = self.w
        return [(h1 + i * h2) % w for i in range(self.d)]

    def add(self, item: str, count: int = 1):
        for row, c in zip(self.table, self._cols(item)):
            row[c] += count
        self.N += count

    def estimate(self, item: str) -> int:
        return min(row[c] for row, c in zip(self.table, self._cols(item)))

    def error_bound(self) -> float:
        """이론적 오차 상한 ε·N (ε = e / w)"""
        return math.e / self.w * self.N

    def size_bytes(self, counter_bytes: int = 4) -> int:
        return self.w * self.d * counter_bytes


# ---------------------------------------------------------------------------
# 3. HyperLogLog
# ---------------------------------------------------------------------------
class HyperLogLog:
    """고유 원소 개수(cardinality)를 근사 추정.

    - 해시값 앞 p비트로 버킷(레지스터) 선택, 나머지 비트의 선행 0 개수+1 의 최댓값 저장
    - 레지스터 수 m = 2^p, 표준오차 ≈ 1.04 / sqrt(m)
    - 작은 값 보정(Linear Counting) 포함 (Flajolet et al., 2007)
    """

    def __init__(self, p: int):
        if not 4 <= p <= 18:
            raise ValueError("p는 4~18 범위")
        self.p = p
        self.m = 1 << p
        self.registers = bytearray(self.m)  # 레지스터 하나당 1바이트(실제로는 6비트면 충분)
        if self.m == 16:
            self.alpha = 0.673
        elif self.m == 32:
            self.alpha = 0.697
        elif self.m == 64:
            self.alpha = 0.709
        else:
            self.alpha = 0.7213 / (1 + 1.079 / self.m)

    def add(self, item: str):
        x = mmh3.hash64(item, 42, signed=False)[0]  # 64비트 해시
        idx = x >> (64 - self.p)  # 상위 p비트 → 버킷 번호
        w = (x << self.p) & 0xFFFFFFFFFFFFFFFF  # 나머지 비트
        # 선행 0의 개수 + 1  (w가 0이면 최대값)
        rho = (64 - self.p + 1) if w == 0 else (64 - w.bit_length() + 1)
        if rho > self.registers[idx]:
            self.registers[idx] = rho

    def count(self) -> float:
        m = self.m
        z = sum(2.0 ** -r for r in self.registers)
        est = self.alpha * m * m / z
        if est <= 2.5 * m:  # 작은 범위 보정: Linear Counting
            zeros = self.registers.count(0)
            if zeros:
                est = m * math.log(m / zeros)
        return est

    def std_error(self) -> float:
        return 1.04 / math.sqrt(self.m)

    def size_bytes(self) -> int:
        return self.m  # 1바이트 레지스터 기준 (6비트 패킹 시 0.75배)
