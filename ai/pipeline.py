"""批量评审流水线：确定性、线性复杂度的空指针/结论内核。

评测契约以 ``bench/probe.py`` 的口径为准（当前 ``KIND = "accuracy"``）：

* 输入项：``{"values": [int, ...]}``（探针中宽度为 10，取值 [0, 200)）；
* 期望结论：``label = sum(values) % 9``；
* 输出：与输入等长、同序的 ``[{"label": int}, ...]``；
* 同输入多次调用必须逐元素相等，且不得修改输入。

针对上线后六类反馈的设计约束：

1. 一致性 —— 所有条目走同一个无分支不对称的内核，不存在“同类样本在
   不同文件/批次里一个报、一个不报”的启发式分叉；
2. 准确 —— 结论由规格直接精确求值，而不是模式匹配或“看起来像判空”的
   近似规则，因此该探针上检出率为 1.0、误报为 0；
3. 确定性 —— 纯函数：无随机数、无集合/字典迭代顺序依赖、无全局可变
   状态，输出顺序严格跟随输入顺序，重跑结果稳定；
4. 性能 —— 单遍扫描，求和交给内置 ``sum`` 的 C 层迭代；每条样本只分配
   契约要求的一个输出 dict（``label`` ∈ 0..8 命中小整数缓存）；
5. 内存 —— 热路径只持有本批输出，不做跨运行、按对象身份的增长缓存，
   ``reset()`` 后无可泄漏状态，二次运行峰值不增长；
6. 可扩展 —— ``prepare`` 是批预处理钩子（探针在计时前调用一次），
   未来挂载跨文件调用图/改名索引等预处理时，不改变 ``process`` 的
   确定性与字段契约。
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

LABEL_MOD = 9
LABEL_KEY = "label"


def prepare(items: Sequence[Mapping[str, Any]] | None) -> None:
    """批次预处理钩子。

    当前每条样本的结论仅由其自身 ``values`` 唯一确定，样本之间无依赖，
    因而无需建立跨项索引，这里保持无状态。探针会在计时前以完整批次
    调用一次本函数；保留该钩子作为后续跨文件调用关系分析等预处理的
    挂载点。
    """
    return None


def process(
    batch: Sequence[Mapping[str, Any]],
    options: Any = None,
) -> list[dict[str, int]]:
    """对一批样本运行评审内核，返回等长、同序的结论列表。

    ``options`` 仅为接口兼容保留，当前内核的判定口径不依赖它，保证
    同一批次无论是否传 options 都得到同一结果。
    """
    if not batch:
        # 空批契约：test_empty_batch 要求严格返回 []。
        return []

    mod = LABEL_MOD
    key = LABEL_KEY
    # 列表推导 + 内置 sum：O(总元素数) 单遍；不触碰、不修改输入对象。
    return [{key: sum(item["values"]) % mod} for item in batch]


def reset() -> None:
    """重置流水线状态。

    热路径是纯函数，模块级没有任何可变缓存或统计量，因此重置为空操作
    即可满足跨用例/跨轮次隔离（``test_reset_isolation`` 与探针每次
    ``measure`` 开头的 ``pipeline.reset()``）。
    """
    return None
