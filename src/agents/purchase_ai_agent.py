import json
import re

from langchain_openai import ChatOpenAI
from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
    ToolMessage,
)

from agents.purchase_ai_tools import PURCHASE_TOOLS
from purchase_config import purchase_config


def clean_business_report(content):
    """清理报告中的 Emoji 和常见 Markdown 装饰。"""
    if not isinstance(content, str):
        raise RuntimeError("GLM 报告不是文本格式")

    content = re.sub(
        r"[\U0001F000-\U0001FAFF\u2600-\u27BF]",
        "",
        content
    )
    content = content.replace("\ufe0f", "").replace("\u200d", "")
    content = re.sub(r"(?m)^[ \t]*#{1,6}[ \t]*", "", content)
    content = re.sub(r"\*\*(.*?)\*\*", r"\1", content)
    content = re.sub(r"(?m)^[ \t]*[-*•][ \t]+", "", content)
    content = re.sub(r"(?m)^[ \t]*-{3,}[ \t]*$", "", content)
    content = re.sub(r"\n{3,}", "\n\n", content)

    return content.strip()


def build_model():
    config = purchase_config(".env.purchase_ai")

    # 兼容常见的环境变量命名。
    key = next(
        (
            config.get(name)
            for name in (
                "AUTODL_API_KEY",
                "PURCHASE_LLM_API_KEY",
                "GLM_API_KEY",
                "OPENAI_API_KEY",
                "API_KEY",
            )
            if config.get(name) and not config[name].startswith("REPLACE_WITH_")
        ),
        None,
    )

    if not key:
        key = next(
            (
                value
                for name, value in config.items()
                if name.endswith("API_KEY") and value and not value.startswith("REPLACE_WITH_")
            ),
            None,
        )

    if not key:
        raise RuntimeError(
            "未在 .env.purchase_ai 中找到 API Key；"
            "请检查配置项名称，不要打印密钥"
        )

    base_url = (
        config.get("AUTODL_BASE_URL")
        or config.get("PURCHASE_LLM_BASE_URL")
        or config.get("OPENAI_BASE_URL")
        or config.get("BASE_URL")
        or "https://www.autodl.art/api/v1"
    )

    model_name = (
        config.get("AUTODL_MODEL")
        or config.get("PURCHASE_LLM_MODEL")
        or config.get("GLM_MODEL")
        or config.get("MODEL_NAME")
        or "GLM-5"
    )

    model = ChatOpenAI(
        model=model_name,
        api_key=key,
        base_url=base_url,
        timeout=120,
        max_retries=1,
    )

    return model.bind_tools(PURCHASE_TOOLS)


def analyze_purchase(
    question: str,
    current_task_id: str | None = None,
) -> dict:
    model = build_model()
    tools = {tool.name: tool for tool in PURCHASE_TOOLS}

    messages = [
        SystemMessage(
            content=(
                "你是企业采购业务分析员，负责撰写企业内部采购审核参考报告。"
                "报告应当像正式业务文档，而不是聊天机器人回答。"

                "在分析前，必须调用 check_purchase_policy 核对采购规则，"
                "并调用 query_purchase_history 查询真实采购历史。"
                "不得编造采购记录、供应商信息或审批结果。"

                "【写作风格】"
                "使用正式、简洁、客观的中文。"
                "禁止使用任何 Emoji、图标、装饰符号。"
                "禁止使用 Markdown 标题符号、加粗标记、分隔线、表格。"
                "避免感叹号、宣传口号和主观夸张的表述。"
                "不得使用'智能赋能'、'全面保障'等空泛措辞。"
                "不要使用大量重复的项目符号。"

                "【报告结构】"
                "按以下五个部分撰写，使用纯文本标题："
                "一、采购基本信息；"
                "二、采购规则核验；"
                "三、历史采购参考；"
                "四、风险评估；"
                "五、处理建议。"
                "各部分用简短段落说明，不要重复相同的金额和结论。"

                "【业务准确性】"
                "金额单位为分，报告中换算为元。"
                "单笔金额除以预算上限，只能称为'单笔限额占比'，"
                "不能称为企业预算使用率。"
                "如果任务已完成，应说明当前状态为已完成；"
                "金额超过自动审批阈值只代表原申请需要经理审批，"
                "不代表已完成任务仍然等待审批。"
                "若历史查询包含当前采购，不得将其作为独立历史采购的证据。"
                "如果没有充分证据，不要武断认定重复采购或风险等级。"

                "【事实依据约束】"
                "只能依据用户明确提供的事实和工具查询结果作出判断。"
                "不得自行推测采购用途、企业资金情况或供应商情况。"
                "10000元是单笔采购金额上限，不是企业总预算。"
                "不得推断企业预算余额、预算执行率或资金周转压力。"
                "金额占单笔限额的百分比，只能称为单笔限额占比。"
                "没有制度依据时，不得将三家比价描述为强制要求。"
                "没有足够证据时，不得断言不存在合规风险。"
                "建议可以提出核实报价、采购必要性和供应商资质，"
                "但必须明确这些属于建议，而不是已确认事实。"
                "报告保持五部分结构，全文尽量控制在500字以内。"

                "【权限约束】"
                "你只能提供辅助分析，不能批准采购、修改预算或执行采购。"
                "最终审批结果以业务系统记录为准。"
            )
        ),
        HumanMessage(content=question),
    ]

    used_tools = []

    for round_number in range(1, 9):
        response = model.invoke(messages)
        messages.append(response)

        invalid_calls = getattr(
            response, "invalid_tool_calls", []
        )

        if invalid_calls:
            raise RuntimeError(
                f"模型返回无法解析的工具调用：{invalid_calls}"
            )

        calls = response.tool_calls or []

        if not calls:
            if not used_tools:
                raise RuntimeError(
                    "模型直接返回了文本，没有触发 Tool Calling"
                )

            return {
                "report": clean_business_report(response.content),
                "used_tools": used_tools,
                "rounds": round_number,
            }

        for call in calls:
            name = call["name"]
            arguments = dict(call["args"])

            # 当前任务ID必须由可信业务后端决定，
            # 不允许模型自行指定或覆盖排除对象。
            if name == "query_purchase_history":
                arguments.pop("exclude_task_id", None)
                if current_task_id is not None:
                    arguments["exclude_task_id"] = str(
                        current_task_id
                    )
            call_id = call["id"]

            if name not in tools:
                raise RuntimeError(
                    f"模型请求了未知工具：{name}"
                )

            print(f"\n[GLM 工具调用] {name}")
            print(
                "参数:",
                json.dumps(
                    arguments,
                    ensure_ascii=False,
                )
            )

            # 真正执行 Python / PostgreSQL 工具。
            result = tools[name].invoke(arguments)

            print(
                "结果:",
                json.dumps(
                    result,
                    ensure_ascii=False,
                    default=str,
                )[:1200]
            )

            used_tools.append(name)

            messages.append(
                ToolMessage(
                    content=json.dumps(
                        result,
                        ensure_ascii=False,
                        default=str,
                    ),
                    tool_call_id=call_id,
                )
            )

    raise RuntimeError("超过最大工具调用轮次")
