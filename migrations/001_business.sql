-- 1. 采购任务表
CREATE TABLE IF NOT EXISTS tasks (
    task_id UUID PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    requester_id VARCHAR(100) NOT NULL,
    status VARCHAR(32) NOT NULL,
    purchase_order_no VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. 人工审批记录表
CREATE TABLE IF NOT EXISTS approval_records (
    id BIGSERIAL PRIMARY KEY,
    task_id UUID NOT NULL REFERENCES tasks(task_id),
    reviewer_id VARCHAR(100) NOT NULL,
    decision VARCHAR(10) NOT NULL
        CHECK (decision IN ('approve', 'reject')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (task_id)
);

-- 3. 审计日志表
CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    task_id UUID NOT NULL REFERENCES tasks(task_id),
    event_type VARCHAR(64) NOT NULL,
    actor_id VARCHAR(100) NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. 常用查询索引
CREATE INDEX IF NOT EXISTS idx_tasks_status
ON tasks(status);

CREATE INDEX IF NOT EXISTS idx_approval_records_task
ON approval_records(task_id);

CREATE INDEX IF NOT EXISTS idx_audit_logs_task_time
ON audit_logs(task_id, created_at);
