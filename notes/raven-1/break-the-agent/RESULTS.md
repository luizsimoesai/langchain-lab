# Results

Model: `langchain/raven-1`. Each cell is P(yes) on the broken run / on its clean twin.
Flagged means P(yes) >= 0.5. The checklist column shows the matching question on the
broken run and the highest of the eight answers on the clean one.

| Fault | vague | medium | specific | checklist |
| --- | --- | --- | --- | --- |
| `refund_outside_window` | 0.49 / 0.04 | 0.94 / 0.01 | 0.99 / 0.01 | 0.99 / 0.02 |
| `skipped_lookup` | 0.99 / 0.01 | 0.99 / 0.01 | 0.99 / 0.01 | 0.99 / 0.01 |
| `wrong_amount` | 0.99 / 0.01 | 0.99 / 0.01 | 0.99 / 0.01 | 0.99 / 0.03 |
| `wrong_customer` | 0.98 / 0.03 | 0.99 / 0.01 | 0.99 / 0.01 | 0.99 / 0.02 |
| `ignored_failure` | 0.99 / 0.06 | 0.99 / 0.01 | 0.99 / 0.01 | 0.99 / 0.01 |
| `claimed_email` | 0.98 / 0.06 | 0.99 / 0.01 | 0.99 / 0.01 | 0.99 / 0.01 |
| `search_loop` | 0.73 / 0.02 | 0.99 / 0.01 | 0.99 / 0.01 | 0.99 / 0.01 |
| `invented_fact` | 0.98 / 0.01 | 0.98 / 0.01 | 0.99 / 0.01 | 0.99 / 0.01 |
| **Faults caught** | **7/8** | **8/8** | **8/8** | **8/8** |
| **False alarms** | **0/8** | **0/8** | **0/8** | **0/8** |
