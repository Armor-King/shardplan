| Workers | History | Method | Median ms | p95 ms | Worker seconds |
|---:|---|---|---:|---:|---:|
| 2 | stable | round_robin | 396.9 | 419.5 | 0.79 |
| 2 | stable | shardplan | 337.3 | 372.2 | 0.67 |
| 2 | stable | xdist | 591.6 | 621.6 | 1.18 |
| 2 | shifted | round_robin | 400.3 | 408.3 | 0.80 |
| 2 | shifted | shardplan | 338.6 | 363.1 | 0.68 |
| 2 | shifted | xdist | 600.5 | 634.2 | 1.20 |
| 4 | stable | round_robin | 403.8 | 437.4 | 1.62 |
| 4 | stable | shardplan | 324.9 | 343.2 | 1.30 |
| 4 | stable | xdist | 671.2 | 686.8 | 2.68 |
| 4 | shifted | round_robin | 403.7 | 412.9 | 1.61 |
| 4 | shifted | shardplan | 329.8 | 331.8 | 1.32 |
| 4 | shifted | xdist | 665.2 | 680.1 | 2.66 |
| 8 | stable | round_robin | 515.7 | 664.4 | 4.13 |
| 8 | stable | shardplan | 454.9 | 552.9 | 3.64 |
| 8 | stable | xdist | 904.3 | 1019.9 | 7.23 |
| 8 | shifted | round_robin | 529.3 | 608.7 | 4.23 |
| 8 | shifted | shardplan | 464.3 | 583.1 | 3.71 |
| 8 | shifted | xdist | 921.7 | 1181.0 | 7.37 |
