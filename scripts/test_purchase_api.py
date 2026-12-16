import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
tokens = dotenv_values(ROOT / ".env.purchase_roles")

BASE = "http://127.0.0.1:8080/api/v1/purchases"


def call(method, path, role, data=None):
    headers = {
        "Authorization": f"Bearer {tokens[role]}",
        "Content-Type": "application/json",
    }

    request = Request(
        BASE + path,
        method=method,
        headers=headers,
        data=json.dumps(data).encode() if data is not None else None,
    )

    try:
        with urlopen(request, timeout=30) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


print("===== 测试1：小额采购自动完成 =====")

code, result = call("POST", "", "EMPLOYEE_TOKEN", {
    "title": "采购办公鼠标",
    "amount_cents": 20000,
})

assert code == 201, (code, result)
assert result["status"] == "completed"
print("通过：", result["status"])


print("\n===== 测试2：大额采购等待审批 =====")

code, result = call("POST", "", "EMPLOYEE_TOKEN", {
    "title": "采购研发服务器",
    "amount_cents": 200000,
})

assert code == 201, (code, result)
assert result["status"] == "pending_approval"

task_id = result["task_id"]

print("任务ID：", task_id)
print("状态：", result["status"])


print("\n===== 测试3：员工不能审批 =====")

code, result = call(
    "POST",
    f"/{task_id}/review",
    "EMPLOYEE_TOKEN",
    {"decision": "approve"},
)

assert code == 403, (code, result)
print("通过：员工越权审批被拒绝")


print("\n===== 测试4：经理批准采购 =====")

code, result = call(
    "POST",
    f"/{task_id}/review",
    "MANAGER_TOKEN",
    {"decision": "approve"},
)

assert code == 200, (code, result)
assert result["status"] == "completed"

print("状态：", result["status"])
print("采购单号：", result["purchase_order_no"])


print("\n===== 测试5：查询最终状态 =====")

code, result = call(
    "GET",
    f"/{task_id}",
    "EMPLOYEE_TOKEN",
)

assert code == 200, (code, result)
assert result["status"] == "completed"

print("通过：", result["status"])

print("\n✅ 五项采购 API 测试全部通过")
