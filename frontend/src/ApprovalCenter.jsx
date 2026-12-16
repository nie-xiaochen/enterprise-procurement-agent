import { useState } from 'react'
import {
  Alert, Button, Card, Descriptions, Drawer,
  Empty, Popconfirm, Space, Table, Tag, Typography
} from 'antd'
import {
  CheckOutlined,
  CloseOutlined,
  EyeOutlined,
  ReloadOutlined
} from '@ant-design/icons'
import './ApprovalCenter.css'

const { Text } = Typography

const money = cents =>
  new Intl.NumberFormat('zh-CN', {
    style: 'currency',
    currency: 'CNY'
  }).format(Number(cents || 0) / 100)

const formatDate = value =>
  value ? new Date(value).toLocaleString('zh-CN') : '—'

function ReviewActions({ task, reviewing, onReview }) {
  const busy = Boolean(reviewing)

  return (
    <Space size={8}>
      <Popconfirm
        title="确认批准采购？"
        description="批准后，采购工作流将继续执行。"
        okText="确认批准"
        cancelText="取消"
        onConfirm={() => onReview(task.task_id, 'approve')}
      >
        <Button
          type="primary"
          size="small"
          icon={<CheckOutlined />}
          loading={reviewing === task.task_id}
          disabled={busy && reviewing !== task.task_id}
        >
          批准
        </Button>
      </Popconfirm>

      <Popconfirm
        title="确认拒绝采购？"
        description="拒绝后，本次申请将结束。"
        okText="确认拒绝"
        cancelText="取消"
        onConfirm={() => onReview(task.task_id, 'reject')}
      >
        <Button
          size="small"
          danger
          icon={<CloseOutlined />}
          disabled={busy}
        >
          拒绝
        </Button>
      </Popconfirm>
    </Space>
  )
}

export default function ApprovalCenter({
  tasks,
  role,
  loading,
  reviewing,
  onReview,
  onRefresh
}) {
  const [activeId, setActiveId] = useState(null)

  const pending = tasks.filter(
    task => task.status === 'pending_approval'
  )

  const activeTask = tasks.find(
    task => task.task_id === activeId
  )

  if (role !== 'manager') {
    return (
      <Alert
        style={{ marginTop: 24 }}
        type="info"
        showIcon
        title="审批中心"
        description="只有具有经理审批权限的账号可以处理采购申请。员工可以在采购任务页面查看申请状态。"
      />
    )
  }

  const columns = [
    {
      title: '采购申请',
      key: 'title',
      width: 280,
      render: (_, task) => (
        <div className="ea-approval-task">
          <button
            type="button"
            onClick={() => setActiveId(task.task_id)}
          >
            {task.title}
          </button>
          <span>ID {task.task_id.slice(0, 8)}</span>
        </div>
      )
    },
    {
      title: '申请人',
      dataIndex: 'requester_id',
      key: 'requester',
      width: 150,
      render: value => value || '—'
    },
    {
      title: '申请金额',
      dataIndex: 'amount_cents',
      key: 'amount',
      width: 150,
      align: 'right',
      render: value => (
        <strong className="ea-approval-money">
          {money(value)}
        </strong>
      )
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created',
      width: 185,
      render: formatDate
    },
    {
      title: '状态',
      key: 'status',
      width: 120,
      render: () => <Tag color="orange">待审批</Tag>
    },
    {
      title: '操作',
      key: 'actions',
      width: 235,
      align: 'right',
      render: (_, task) => (
        <Space size={8}>
          <Button
            size="small"
            type="text"
            icon={<EyeOutlined />}
            onClick={() => setActiveId(task.task_id)}
          >
            详情
          </Button>
          <ReviewActions
            task={task}
            reviewing={reviewing}
            onReview={onReview}
          />
        </Space>
      )
    }
  ]

  return (
    <div className="ea-approval-page">
      <div className="ea-approval-intro">
        <div>
          <h2>待办审批</h2>
          <p>
            审核采购申请，确认业务必要性及金额合理性。
          </p>
        </div>
        <Button
          icon={<ReloadOutlined />}
          loading={loading}
          onClick={onRefresh}
        >
          刷新待办
        </Button>
      </div>

      <div className="ea-approval-summary">
        <div>
          <span>等待处理</span>
          <strong>{pending.length}</strong>
          <small>当前已加载任务中的待审批申请</small>
        </div>
        <div className="ea-approval-summary-note">
          <Tag color="blue">经理审批</Tag>
          <p>
            审批决定由服务端校验并记录。
            审批通过后，LangGraph 将继续执行采购工作流。
          </p>
        </div>
      </div>

      <Card className="ea-approval-list">
        <div className="ea-approval-list-heading">
          <div>
            <h3>待审批申请</h3>
            <p>请先查看申请详情，再批准或拒绝。</p>
          </div>
          <span>{pending.length} 项待办</span>
        </div>

        <Table
          rowKey="task_id"
          columns={columns}
          dataSource={pending}
          loading={loading}
          scroll={{ x: 1100 }}
          pagination={{
            pageSize: 8,
            showSizeChanger: false
          }}
          locale={{
            emptyText: (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="当前没有需要处理的采购申请"
              />
            )
          }}
        />
      </Card>

      <div className="ea-approval-footnote">
        <strong>审批说明</strong>
        <span>
          本页面仅执行已有 FastAPI 审批接口。
          AI 分析只提供辅助建议，不能替代经理审批。
        </span>
      </div>

      <Drawer
        title="采购审批详情"
        width={520}
        open={Boolean(activeTask)}
        onClose={() => setActiveId(null)}
      >
        {activeTask && (
          <>
            <div className="ea-approval-detail-title">
              <Text type="secondary">采购申请</Text>
              <h3>{activeTask.title}</h3>
              <Tag color={
                activeTask.status === 'pending_approval'
                  ? 'orange'
                  : 'green'
              }>
                {activeTask.status === 'pending_approval'
                  ? '待审批'
                  : activeTask.status}
              </Tag>
            </div>

            <Descriptions
              column={1}
              bordered
              size="middle"
              items={[
                {
                  key: 'id',
                  label: '任务 ID',
                  children: (
                    <Text copyable>
                      {activeTask.task_id}
                    </Text>
                  )
                },
                {
                  key: 'title',
                  label: '采购标题',
                  children: activeTask.title
                },
                {
                  key: 'amount',
                  label: '申请金额',
                  children: money(activeTask.amount_cents)
                },
                {
                  key: 'requester',
                  label: '申请人',
                  children: activeTask.requester_id || '—'
                },
                {
                  key: 'created',
                  label: '创建时间',
                  children: formatDate(activeTask.created_at)
                }
              ]}
            />

            {activeTask.status === 'pending_approval' && (
              <div className="ea-approval-drawer-actions">
                <ReviewActions
                  task={activeTask}
                  reviewing={reviewing}
                  onReview={onReview}
                />
              </div>
            )}
          </>
        )}
      </Drawer>
    </div>
  )
}
