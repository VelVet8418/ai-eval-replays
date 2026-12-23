# 让 3FS 启发式校验返回的 Pyomo 模型与实际流量边界一致

[English](README.md) · [候选补丁和测试](bounds.patch) · [实验记录](checks.json) · [3FS 声明](../NOTICE-3FS.txt)

**`validate_incidence` 返回的实例可能通过 `check_solution`，却违反自身的 Pyomo 约束。** 在 8 块盘、每组 4 块盘的样例中，盘 1 和盘 4 共同出现了 3 次。启发式校验已把允许上限调至 3，Pyomo 约束行仍将上限设为 2。

这是基于 [3FS 提交 721c286](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement) 的独立候选补丁，尚未提交上游。它只调整已有布局校验后返回的模型，保留原有搜索过程。现有证据不能据此推断保存的布局有误。

## 两个最小示例

安装项目的 Python 依赖后，在 `deploy/data_placement` 目录运行。两个示例都无需启动外部求解器。

```python
from src.model.data_placement import DataPlacementModel as Model

groups = [(1,2,3,4), (1,4,5,7), (1,4,6,8),
          (2,5,6,7), (2,3,5,8), (3,6,7,8)]
inc = {(d,j): True for j,g in enumerate(groups, 1) for d in g}
m = Model("EC", 8, 4)
x = m.validate_incidence(inc, "fixture")
print(m.check_solution(x), x.peer_recovery_traffic_upper_bound_eqn[1,4].ub)

m = Model("EC", 5, 3, num_targets_per_disk=3, relax_lb=0)
x = m.solve("auto", threads=1, timelimit=1)
print(m.check_solution(x), x.peer_recovery_traffic_lower_bound_eqn[1,3].lb)
```

| 路径 | 两版流量统计（有序总量、最小值、最大值） | 原版约束 | 补丁版约束 |
|---|---|---|---|
| 给定布局，EC 默认参数，每盘参加 3 组，共 6 组 | (72, 1, 3) | 上界 2 | 上界 3 |
| 自动选择循环构造，**显式指定** r = 3，初始下界放宽量为 0 | (30, 1, 2) | 下界 2 | 下界 1 |

第二例有 5 个盘对同组一次，5 个盘对同组两次。原版有 5 行下界约束不成立。此例直接调用 `solve("auto")`。下文的网格实验单独向 `validate_incidence` 输入已有布局。

## 原因与处理

Pyomo 的 `ConcreteModel` 在构建时写入数值边界。为容纳启发式结果，程序随后可能调整 Python 对象上的 `relax_lb` 和 `relax_ub`。校验器读取了新设置，已生成的约束仍使用原值。候选补丁就地更新约束并复用已有流量表达式。恢复窗口时，即使无需进一步放宽，也会核对缓存的循环构造实例。

平衡不完全区组设计（BIBD）的等式约束可能切换为上界不等式，反向切换也可能发生。补丁据此增删单独的下界约束，保留关闭下界的选项。二次目标路径仍不添加盘对流量约束。

## 如何理解分母

对 3 ≤ v ≤ 32、2 ≤ k < v 的每个节点数和组大小组合，各取一份 EC 布局。默认每盘组数 r 是 1 至 99 中首个满足 k 整除 vr 且 r(k−1) ≥ v−1 的整数。初始上下界放宽量为 (1, 0)。样本由[首个窗口的 374 份布局](../intersections/layouts.jsonl)和[后续窗口的 91 份布局](../intersections/retries/later.jsonl)组成，特意覆盖了困难情形。受影响比例仅适用于这些样本。

| 每种公式、每台主机分别统计 | 原版 | 候选补丁 |
|---|---:|---:|
| 有约束行不成立的布局 | 91 / 465 | 0 / 465 |
| 低于下界 | 2,328 | 0 |
| 超过上界 | 3,446 | 0 |
| 各布局中越界的无序盘对合计 | 5,774 / 122,760 | 0 / 122,760 |

61 份布局只有上界越界，30 份同时存在下界和上界越界。乘积公式与线性化公式、两台主机复现的是同一批 5,774 处越界，仅计一次。每台主机在每个版本上分别检查了乘积模型的 271,769 行和线性化模型的 15,163,667 行有效约束。回放保留了输入模型的成员关系，每种公式另核对 25,784 个固定单元。[原始网格](grid.json)逐行保存 [v, k, 乘积结果, 线性化结果]，字段顺序见 [checks.json](checks.json)。

**固定值是独立问题。** 网格回放在输入前重排各布局，使首行和首列符合对称性设置，随后检查这一预处理后的编号。若同时开启两项对称性设置并直接使用 5 盘循环构造，启发式赋值会保留候选布局的编号，9 个固定值中有 5 个与初始设置不同。单独重排盘号而不更新交换机映射可能违反拓扑容错上限。详见[单独的复现与风险说明](symmetry/REVIEW.md)。本补丁不调整编号。

## 核验记录或重跑

在本仓库的完整副本中进入当前目录，用 Python 3.10 或更高版本运行 `python -I -B -S -X utf8 verify.py`，保留断言。脚本只依赖标准库，核对保存的摘要，并根据成员关系重算预期结果。该步骤不执行 Pyomo。

实际重跑需准备上文固定提交的干净 3FS 仓库。将 `BASE` 设为仓库根目录的绝对路径，`FIXED` 设为新工作树的绝对路径。在当前目录使用 POSIX shell，先激活数据布局项目的 Python 环境。实测版本为 Python 3.12.4、Pyomo 6.8.0、pytest 8.2.1 和 HiGHS 1.14.0。

```sh
git -C "$BASE" worktree add --detach "$FIXED" 721c286b1c0ae99b7d2540bf40e2f954514ea707
git -C "$FIXED" apply --check "$PWD/bounds.patch"
git -C "$FIXED" apply "$PWD/bounds.patch"
(cd "$FIXED/deploy/data_placement" && python -m unittest discover -s tests -p test_heuristic_bounds.py)
python -B -X utf8 compare.py "$FIXED"
python -B -X utf8 symmetry/probe.py "$BASE"
```

[compare.py](compare.py) 共做 326 次对照，把 60,380 行有效约束与同参数新建模型的边界进行比较。包含 128 次手动参数校验、192 次缓存窗口切换、2 次自动求解和 4 次目标未全部使用的内部检查。对于这 4 组未用满目标的输入，两个公开入口都在调整边界前拒绝了请求。内部检查并未新增对此类布局的支持。

完整网格回放会写入四个文件，请使用尚未占用的文件名。每个分片也会重复运行上面的自动求解小例子，这些重复不计入 465 份样本。

```sh
for i in 0 1
do
  python -B -X utf8 replay.py "$BASE" base --parts 2 --part "$i" > "base-$i.json"
  python -B -X utf8 replay.py "$FIXED" fixed --parts 2 --part "$i" > "fixed-$i.json"
done
python -c 'import json,pathlib; load=lambda p:json.loads(pathlib.Path(p).read_bytes()); assert [load(f"{a}-{i}.json") for i in (0,1) for a in ("base","fixed")] == load("grid.json"); print("grid OK")'
```

只把新增测试文件复制到原版后，6 个 unittest 测试方法连同子测试共记录 20 处失败，应用补丁后全部通过。在各自的 `deploy/data_placement` 目录运行 `python -m pytest -q tests`，Linux 干净原版通过 91 项，补丁版通过 97 项。Windows 两次均排除 `tests/test_blocksdesign_r.py`，分别通过 90 项和 96 项。此步另需满足上游测试套件的依赖要求。实验未测量集群行为或性能。
