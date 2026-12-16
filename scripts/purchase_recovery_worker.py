import argparse
import json
import logging
import signal
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import psycopg


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))

from purchase_config import get_purchase_dsn, purchase_config

BASE_URL = (
    "http://127.0.0.1:8080/api/v1/purchases"
)

MAX_ATTEMPTS = 8

stopping = False


def request_stop(*_):
    global stopping
    stopping = True


def claim_jobs(batch_size):
    """
    原子领取到期任务。

    SKIP LOCKED 避免多个 Worker
    同时领取已经被锁住的任务。
    """
    with psycopg.connect(get_purchase_dsn()) as conn:
        rows = conn.execute("""
            WITH picked AS (
                SELECT j.task_id
                FROM purchase_recovery_jobs j
                JOIN tasks t
                  ON t.task_id = j.task_id
                WHERE j.completed_at IS NULL
                  AND j.attempt_count < %s
                  AND j.next_attempt_at <= NOW()
                  AND (
                      j.lease_until IS NULL
                      OR j.lease_until < NOW()
                  )
                  AND t.status IN (
                      'approved',
                      'rejected',
                      'completed'
                  )
                ORDER BY
                    j.next_attempt_at,
                    j.task_id
                FOR UPDATE OF j SKIP LOCKED
                LIMIT %s
            )
            UPDATE purchase_recovery_jobs j
            SET
                attempt_count = j.attempt_count + 1,
                lease_until = NOW()
                    + INTERVAL '3 minutes',
                updated_at = NOW()
            FROM picked
            WHERE j.task_id = picked.task_id
            RETURNING j.task_id, j.attempt_count
        """, (MAX_ATTEMPTS, batch_size)).fetchall()

    return rows


def mark_failure(task_id, attempts, error):
    """
    指数退避，最长等待 1 小时。
    """
    delay = min(
        3600,
        5 * (2 ** min(attempts - 1, 9))
    )

    with psycopg.connect(get_purchase_dsn()) as conn:
        conn.execute("""
            UPDATE purchase_recovery_jobs
            SET
                lease_until = NULL,
                next_attempt_at = NOW()
                    + (%s * INTERVAL '1 second'),
                last_error = %s,
                updated_at = NOW()
            WHERE task_id = %s
              AND attempt_count = %s
              AND completed_at IS NULL
        """, (
            delay,
            error[:500],
            task_id,
            attempts
        ))

    logging.warning(
        "恢复失败 task=%s attempt=%s delay=%ss error=%s",
        task_id,
        attempts,
        delay,
        error[:150]
    )


def recover_task(task_id, token):
    """
    调用现有管理员恢复 API。
    不直接绕过 FastAPI 操作 LangGraph。
    """
    request = Request(
        f"{BASE_URL}/{task_id}/recover",
        method="POST",
        data=b"{}",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
    )

    with urlopen(request, timeout=110) as response:
        result = json.load(response)

    if result.get("status") not in (
        "completed",
        "rejected"
    ):
        raise RuntimeError(
            f"Unexpected recovery status: "
            f"{result.get('status')}"
        )

    # 管理员恢复 API 已负责关闭任务，
    # 此处再次更新，用于幂等确认。
    with psycopg.connect(get_purchase_dsn()) as conn:
        conn.execute("""
            UPDATE purchase_recovery_jobs
            SET
                completed_at = COALESCE(
                    completed_at, NOW()
                ),
                lease_until = NULL,
                last_error = NULL,
                updated_at = NOW()
            WHERE task_id = %s
        """, (task_id,))

    logging.info(
        "自动恢复成功 task=%s status=%s",
        task_id,
        result["status"]
    )


def run_once(token, batch_size):
    jobs = claim_jobs(batch_size)

    if not jobs:
        logging.info("没有需要恢复的任务")
        return

    logging.info(
        "本轮领取 %s 条恢复任务",
        len(jobs)
    )

    for task_id, attempts in jobs:
        try:
            recover_task(task_id, token)

        except HTTPError as error:
            mark_failure(
                task_id,
                attempts,
                f"HTTP {error.code}"
            )

        except (
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            RuntimeError
        ) as error:
            mark_failure(
                task_id,
                attempts,
                f"{type(error).__name__}: {error}"
            )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--once",
        action="store_true"
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=10
    )

    parser.add_argument(
        "--batch",
        type=int,
        default=10
    )

    args = parser.parse_args()

    if args.interval < 1 or args.batch < 1:
        parser.error(
            "interval 和 batch 必须大于 0"
        )

    config = purchase_config(".env.purchase_roles")

    admin_token = config.get("ADMIN_TOKEN")

    if not admin_token:
        raise SystemExit(
            "缺少管理员 Token"
        )

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s "
            "%(levelname)s "
            "%(message)s"
        )
    )

    signal.signal(
        signal.SIGINT,
        request_stop
    )

    signal.signal(
        signal.SIGTERM,
        request_stop
    )

    logging.info("Recovery Worker 启动")

    while not stopping:
        try:
            run_once(admin_token, args.batch)

        except psycopg.Error:
            logging.exception(
                "PostgreSQL 恢复队列访问失败"
            )

        if args.once:
            break

        for _ in range(args.interval):
            if stopping:
                break
            time.sleep(1)

    logging.info("Recovery Worker 已停止")


if __name__ == "__main__":
    main()
