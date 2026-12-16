-- 1. 模拟采购幂等执行账本
CREATE TABLE IF NOT EXISTS purchase_effects (
    task_id UUID PRIMARY KEY
        REFERENCES tasks(task_id),

    operation_key VARCHAR(100) NOT NULL UNIQUE,

    purchase_order_no VARCHAR(100) NOT NULL UNIQUE,

    amount_cents BIGINT NOT NULL
        CHECK (amount_cents > 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. 自动恢复任务队列
CREATE TABLE IF NOT EXISTS purchase_recovery_jobs (
    task_id UUID PRIMARY KEY
        REFERENCES tasks(task_id),

    attempt_count INTEGER NOT NULL DEFAULT 0
        CHECK (attempt_count >= 0),

    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    lease_until TIMESTAMPTZ,

    completed_at TIMESTAMPTZ,

    last_error TEXT,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. 扫描待恢复任务的索引
CREATE INDEX IF NOT EXISTS idx_purchase_recovery_due
ON purchase_recovery_jobs(next_attempt_at)
WHERE completed_at IS NULL;

-- 4. 审批提交时自动创建恢复任务
CREATE OR REPLACE FUNCTION enqueue_purchase_recovery()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO purchase_recovery_jobs(task_id)
    VALUES (NEW.task_id)
    ON CONFLICT (task_id) DO NOTHING;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_purchase_approval_recovery
ON approval_records;

CREATE TRIGGER trg_purchase_approval_recovery
AFTER INSERT ON approval_records
FOR EACH ROW
EXECUTE FUNCTION enqueue_purchase_recovery();

-- 5. 补录尚未完成的历史审批任务
INSERT INTO purchase_recovery_jobs(task_id)
SELECT t.task_id
FROM tasks t
JOIN approval_records a
    ON a.task_id = t.task_id
WHERE t.status IN ('approved', 'rejected')
ON CONFLICT (task_id) DO NOTHING;
