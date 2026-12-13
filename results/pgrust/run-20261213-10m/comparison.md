# PostgreSQL vs pgrust — 10,000,000 rows, 30 runs per query

![mean-sd](mean-sd.png)

| Query | PostgreSQL 17.5 ms | pgrust (row) ms | pgrust (columnar) ms | row ÷ PG | columnar ÷ PG | Same checksum |
|---|---:|---:|---:|---:|---:|---|
| Point lookup (id =) | 100.6 ± 2.8 | 208.8 ± 63.1 | 0.1 ± 0.1 | 0.5x | 928.6x | yes |
| Filter + group (100 days) | 302.6 ± 7.8 | 164.8 ± 3.8 | 99.7 ± 1.2 | 1.8x | 3.0x | yes |
| Full-scan group | 1,305.6 ± 13.5 | 992.1 ± 8.7 | 880.1 ± 8.2 | 1.3x | 1.5x | yes |
| Join + group | 1,999.5 ± 14.5 | 984.7 ± 7.8 | 880.1 ± 10.6 | 2.0x | 2.3x | yes |

`÷ PG` = PostgreSQL mean ÷ pgrust mean (above 1x means pgrust is faster).
