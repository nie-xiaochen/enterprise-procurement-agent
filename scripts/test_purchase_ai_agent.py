import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agents.purchase_ai_agent import analyze_purchase


print("===== GLM-5 采购智能分析测试 =====")

result = analyze_purchase(
    "我们计划采购一批办公显示器，"
    "总金额为200000分，也就是2000元。"
    "请先核对公司的采购预算与审批政策，"
    "再查询最近3条已完成的采购历史记录。"
    "如果没有同类记录，请明确说明。"
    "最后给出采购风险分析和审批建议。"
)

print("\n===== 实际调用的工具 =====")

for name in result["used_tools"]:
    print("工具:", name)

print("\n===== GLM 采购分析报告 =====")
print(result["report"])

assert "check_purchase_policy" in result["used_tools"], (
    "没有调用预算规则工具"
)

assert "query_purchase_history" in result["used_tools"], (
    "没有调用采购历史工具"
)

assert result["report"], "模型没有生成分析报告"

print("\n✅ GLM Tool Calling 测试通过")
print("✅ 模型成功调用两个真实业务工具")
print("✅ GLM 已生成采购分析报告")
