# PostgreSQL vs pgrust — 1,000만 행 비교 (측정 2026-12-13)

## 결론

- **이 워크로드에서 pgrust는 PostgreSQL보다 1.3~3.0배 빨랐다.** "수백~1,600배" 수준의 차이는 재현되지 않았다.
- 열 저장(`pgrcolumnar`)이 행 저장보다 조금 더 빨랐다. 저장 크기는 2.85 GiB → 0.07 GiB로 줄었다.
- 점 조회는 예외다. 열 저장의 0.1ms는 zone map이 id 범위를 건너뛴 결과다. PostgreSQL은 인덱스 없이 전체를 읽었다. 공정한 엔진 비교 수치가 아니다.
- 네 쿼리 모두 세 경로의 결과 체크섬이 같았다.

![평균 ± 표본 SD](mean-sd.png)

| 쿼리 | PostgreSQL 17.5 | pgrust 행 저장 | pgrust 열 저장 | 행 ÷ PG | 열 ÷ PG |
|---|---:|---:|---:|---:|---:|
| 점 조회 (`id =`) | 100.6 ± 2.8 | 208.8 ± 63.1 | 0.1 ± 0.1 | 0.5x | (zone map, 비교 제외) |
| 필터 + 그룹 (100일) | 302.6 ± 7.8 | 164.8 ± 3.8 | 99.7 ± 1.2 | 1.8x | 3.0x |
| 전체 스캔 그룹 | 1,305.6 ± 13.5 | 992.1 ± 8.7 | 880.1 ± 8.2 | 1.3x | 1.5x |
| 조인 + 그룹 | 1,999.5 ± 14.5 | 984.7 ± 7.8 | 880.1 ± 10.6 | 2.0x | 2.3x |

단위: ms, 평균 ± 표본 SD, 쿼리당 30회. `÷ PG`는 PostgreSQL 평균 ÷ pgrust 평균이다. 생성 스크립트: [`scripts/pgrust_report.py`](../../../scripts/pgrust_report.py), 자동 생성 표: [comparison.md](comparison.md).

## 설정

| 항목 | 값 |
|---|---|
| 데이터 | 기존 결정론적 `benchmark` 1,000만 행 × 20열, `account_dim` 100만 행 |
| 쿼리 | 기존 4개(`small`·`medium`·`large`·`join`), 변경 없음. 금액 합계는 행마다 `NUMERIC` 변환을 한다 |
| 엔진 | `postgres:17.5`, `malisper/pgrust:v0.4-beta` (PostgreSQL 18.6 호환, build 20911cc, arm64) |
| 자원 | 세 컨테이너 모두 4 CPU · 8 GiB, `shm_size` 1 GiB. Docker VM 14 CPU · 30.8 GiB, Apple Silicon Mac |
| PostgreSQL 튜닝 | `shared_buffers=2GB`, `effective_cache_size=6GB`, `work_mem=64MB`, 병렬 작업자 4 |
| pgrust 설정 | 기본값. 메모리 예산은 pgrust가 스스로 정한다 |
| 측정 | 한 번에 한 엔진. 검증 1회(예열) 후 쿼리별 30회 연속. 결과 전체 fetch 포함, 체크섬 계산 제외 |
| 인덱스 | 없음(baseline 프로필) |

## 해석

- **차이가 작은 이유(추정):** 금액 합계가 행마다 `NUMERIC`으로 변환한다. 이 계산은 벡터화의 이점이 작다. ClickBench는 정수·문자열 집계 위주라 결과가 다를 수 있다.
- **첫 실행 비용:** pgrust의 조인 첫 실행(검증 단계)은 4.2~4.8초였다. 이후 반복은 약 0.9~1.0초였다. JIT 컴파일 같은 초기 비용으로 보인다. PostgreSQL은 첫 실행 1.9초, 반복 2.0초였다. 한 번만 도는 쿼리에서는 pgrust가 더 느릴 수 있다.
- **pgrust 행 저장 점 조회의 큰 SD:** 첫 반복은 약 70ms였다. 이후 일부 반복이 느려져 평균 209ms, SD 63ms가 되었다. 원인은 확인하지 않았다.
- **조건 캐시 확인:** `pgrust.condition_cache = off`로 열 저장을 다시 쟀다. 결과는 0.11 / 100.2 / 875.0 / 880.8 ms로 거의 같았다. 반복 측정의 캐시 재사용이 결과를 부풀리지 않았다. 원자료: [run-20261213-10m-condcache-off](../run-20261213-10m-condcache-off/).
- 열 저장 확인: `pg_class`·`pg_am`에서 두 테이블이 `pgrcolumnar`임을 확인했다.

## 한계

- 한 대의 Mac, 한 번의 실행, 1,000만 행만 쟀다. 더 큰 데이터(1억 행 이상)나 디스크를 읽는 경우는 측정하지 않았다.
- 동시 접속, 쓰기·트랜잭션(`pgbench`), 적재 속도는 측정하지 않았다. 적재 시간은 기록하지 않았다.
- PostgreSQL 튜닝은 일반적인 값이다. 최적값을 찾지 않았다. PostgreSQL 18이 아니라 17.5다.
- pgrust는 베타다(실서비스 목표 2027년 1분기). 버전마다 결과가 바뀔 수 있다.
