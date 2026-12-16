import json
from pathlib import Path
from uuid import uuid4
from urllib.request import Request, urlopen

import pytest
from purchase_config import purchase_config
from langchain_core.messages import AIMessage

from agents import purchase_ai_agent
from agents.purchase_ai_tools import query_purchase_history


ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8080"


def create_test_purchase(title):
    tokens = purchase_config(".env.purchase_roles")
    token = tokens["EMPLOYEE_TOKEN"]

    payload = json.dumps({
        "title": title,
        "amount_cents": 10000,
    }).encode("utf-8")

    request = Request(
        BASE + "/api/v1/purchases",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )

    with urlopen(request, timeout=60) as response:
        assert response.status == 201
        result = json.load(response)

    assert result["status"] == "completed"
    assert result["purchase_order_no"]

    return result


@pytest.mark.purchase_live
def test_history_excludes_current_task():
    # 使用唯一标题，避免已有数据干扰。
    title = f"pytest历史排除验证-{uuid4().hex}"

    first = create_test_purchase(title)
    second = create_test_purchase(title)

    # 不排除时，应该查到两条同名采购。
    all_history = query_purchase_history.invoke({
        "title_keyword": title,
        "limit": 10,
    })

    assert all_history["count"] == 2

    # 分析第二条时，只能将第一条作为历史记录。
    filtered = query_purchase_history.invoke({
        "title_keyword": title,
        "limit": 10,
        "exclude_task_id": second["task_id"],
    })

    assert filtered["count"] == 1
    assert (
        filtered["records"][0]["purchase_order_no"]
        == first["purchase_order_no"]
    )
    assert (
        filtered["records"][0]["purchase_order_no"]
        != second["purchase_order_no"]
    )

    # 分析第一条时，同样不能包含自己。
    reverse = query_purchase_history.invoke({
        "title_keyword": title,
        "limit": 10,
        "exclude_task_id": first["task_id"],
    })

    assert reverse["count"] == 1
    assert (
        reverse["records"][0]["purchase_order_no"]
        == second["purchase_order_no"]
    )


def test_agent_forces_trusted_task_id(monkeypatch):
    actual_id = str(uuid4())
    fake_id = str(uuid4())

    class SpyTool:
        name = "query_purchase_history"

        def __init__(self):
            self.calls = []

        def invoke(self, args):
            self.calls.append(dict(args))
            return {
                "keyword": "显示器",
                "count": 0,
                "records": [],
            }

    class FakeModel:
        def __init__(self):
            self.responses = [
                AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "query_purchase_history",
                        "args": {
                            "title_keyword": "显示器",
                            "limit": 3,
                            "exclude_task_id": fake_id,
                        },
                        "id": "test_history_call",
                        "type": "tool_call",
                    }],
                ),
                AIMessage(content="采购审核参考报告"),
            ]

        def invoke(self, messages):
            return self.responses.pop(0)

    spy = SpyTool()

    # 完全模拟模型，不调用实际GLM API。
    monkeypatch.setattr(
        purchase_ai_agent,
        "PURCHASE_TOOLS",
        [spy],
    )

    monkeypatch.setattr(
        purchase_ai_agent,
        "build_model",
        lambda: FakeModel(),
    )

    result = purchase_ai_agent.analyze_purchase(
        "请分析显示器采购",
        current_task_id=actual_id,
    )

    assert len(spy.calls) == 1
    assert spy.calls[0]["exclude_task_id"] == actual_id
    assert spy.calls[0]["exclude_task_id"] != fake_id
    assert "query_purchase_history" in result["used_tools"]
