# TXOP use and CF-End frames of the AP

AP traces of `run.sh cfend`: 4.5 Mb/s per AC, pose off, run 1, 1 s after the warm up. A TXOP is a run of data frames of one AC in which each frame starts one SIFS after the ACK of the previous one.

| AC_VI model | TXOP limit | AC | Data frames | TXOPs | Frames per TXOP | CF-End per data frame | CF-End time [ms per s] |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| poisson | 0 | AC_VO | 1117 | 1117 | 1.00 | 0.000 | 0.0 |
| poisson | 0 | AC_VI | 1044 | 1044 | 1.00 | 0.000 | 0.0 |
| poisson | 0 | AC_BE | 849 | 849 | 1.00 | 0.000 | 0.0 |
| poisson | 0 | AC_BK | 229 | 229 | 1.00 | 0.000 | 0.0 |
| poisson | default | AC_VO | 1116 | 620 | 1.80 | 0.556 | 42.2 |
| poisson | default | AC_VI | 1044 | 529 | 1.97 | 0.507 | 36.0 |
| poisson | default | AC_BE | 751 | 751 | 1.00 | 0.000 | 0.0 |
| poisson | default | AC_BK | 190 | 190 | 1.00 | 0.000 | 0.0 |
| xr | 0 | AC_VO | 1115 | 1115 | 1.00 | 0.000 | 0.0 |
| xr | 0 | AC_VI | 1251 | 1251 | 1.00 | 0.000 | 0.0 |
| xr | 0 | AC_BE | 771 | 771 | 1.00 | 0.000 | 0.0 |
| xr | 0 | AC_BK | 210 | 210 | 1.00 | 0.000 | 0.0 |
| xr | default | AC_VO | 1116 | 521 | 2.14 | 0.467 | 35.4 |
| xr | default | AC_VI | 1253 | 136 | 9.21 | 0.107 | 9.1 |
| xr | default | AC_BE | 748 | 748 | 1.00 | 0.000 | 0.0 |
| xr | default | AC_BK | 254 | 254 | 1.00 | 0.000 | 0.0 |
