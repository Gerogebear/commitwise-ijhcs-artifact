# Stage 1 特征缩写说明

## baseline

| 字段 | 含义 |
| --- | --- |
| `HRB` | baseline HR mean |
| `PRB` | baseline PRM |
| `IKB` | baseline IKM |
| `BSB` | baseline BSR |
| `PBB` | baseline PBS |

## window features

| 字段 | 含义 | 计算定义 |
| --- | --- | --- |
| `PIM` | mean pulse interval | 从 `ppg_raw` 提取脉搏间期后取均值 |
| `PIS` | std pulse interval | 同一组脉搏间期的标准差 |
| `PRM` | PRV RMSSD | `sqrt(mean((PI_i - PI_{i-1})^2))` |
| `HRM` | mean heart rate | `mean(hr_bpm)` |
| `HRS` | std heart rate | `std(hr_bpm)` |
| `DHR` | delta HR from baseline | `HRM - HRB` |
| `DPR` | delta PRM from baseline | `PRM - PRB` |
| `IKM` | median inter-key latency | `median(P_{i+1} - P_i)` |
| `HOM` | median hold time | `median(R_i - P_i)` |
| `BSR` | backspace ratio | `count(backspace) / count(valid_keys)` |
| `BSM` | median backspace burst size | `median(runlen(backspace bursts))` |
| `PBS` | pre-backspace slowing | `median(preBS_IKI - IKM)` |
| `DIK` | delta IKM from baseline | `IKM - IKB` |
| `DBS` | delta BSR from baseline | `BSR - BSB` |
| `DPB` | delta PBS from baseline | `PBS - PBB` |

## 相关约束

- `WORK_THINKING` 允许键盘特征为 `null`
- `REST_OFFTASK` 不进入训练样本表
- Stage 2 继续沿用这 15 个特征定义
