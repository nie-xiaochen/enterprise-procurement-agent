import { useMemo, useState } from 'react'
import {
  Button, Card, Descriptions, Drawer, Empty,
  Input, Select, Space, Table, Tag, Typography
} from 'antd'
import {
  EyeOutlined, PlusOutlined, ReloadOutlined
} from '@ant-design/icons'
import './PurchaseTasks.css'

const { Text } = Typography

const statuses = {
  created: ['处理中', 'processing'],
  pending_approval: ['待经理审批', 'orange'],
  approved: ['已批准', 'blue'],
  completed: ['已完成', 'green'],
  rejected: ['已拒绝', 'red'],
  rejected_by_policy: ['规则拒绝', 'red']
}

const filters = [
  { label: '全部状态', value: 'all' },
  { label: '待经理审批', value: 'pending_approval' },
  { label: '已完成', value: 'completed' },
  { label: '已拒绝', value: 'rejected' },
  { label: '规则拒绝', value: 'rejected_by_policy' },
  { label: '处理中', value: 'created' }
]

const money = cents =>
  new Intl.NumberFormat('zh-CN', {
    style: 'currency',
    currency: 'CNY'
  }).format(Number(cents || 0) / 100)

function StatusTag({ status }) {
  const [label, color] = statuses[status] || [status, 'default']

  return (
    <Tag color={color} className="ea-task-status">
      {label}
    </Tag>
  )
}

function formatDate(value) {
  return value
    ? new Date(value).toLocaleString('zh-CN')
    : '—'
}

export default function PurchaseTasks({
  tasks,
  loading,
  role,
  onCreate,
  onRefresh
}) {
  const [keyword, setKeyword] = useState('')
  const [status, setStatus] = useState('all')
  const [activeTask, setActiveTask] = useState(null)

  const counts = useMemo(() => ({
    total: tasks.length,
    pending: tasks.filter(
      item => item.status === 'pending_approval'
    ).length,
    completed: tasks.filter(
      item => item.status === 'completed'
    ).length,
    rejected: tasks.filter(
      item => ['rejected', 'rejected_by_policy']
        .includes(item.status)
    ).length
  }), [tasks])

  const filteredTasks = useMemo(() => {
    const query = keyword.trim().toLowerCase()

    return tasks.filter(task => {
      const matchesStatus =
        status === 'all' ||
        task.status === status

      const searchable = [
        task.task_id,
        task.title,
        task.requester_id,
        task.purchase_order_no
      ].filter(Boolean).join(' ').toLowerCase()

      return matchesStatus &&
        (!query || searchable.includes(query))
    })
  }, [tasks, status, keyword])

  const columns = [
    {
      title: '采购申请',
      key: 'purchase',
      width: 280,
      render: (_, task) => (
        <div className="ea-task-primary">
          <button
            type="button"
            className="ea-task-title-button"
            onClick={() => setActiveTask(task)}
          >
            {task.title}
          </button>
          <span className="ea-task-subtitle">
            ID {task.task_id?.slice(0, 8)}
          </span>
        </div>
      )
    },
    {
      title: '申请金额',
      dataIndex: 'amount_cents',
      key: 'amount',
      width: 140,
      align: 'right',
      render: value => (
        <span className="ea-task-amount">{money(value)}</span>
      )
    },
    {
      title: '当前状态',
      dataIndex: 'status',
      key: 'status',
      width: 150,
      render: value => <StatusTag status={value} />
    },
    {
      title: '申请人',
      dataIndex: 'requester_id',
      key: 'requester',
      width: 145,
      render: value => value || '—'
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created',
      width: 190,
      render: formatDate
    },
    {
      title: '',
      key: 'action',
      width: 92,
      align: 'right',
      render: (_, task) => (
        <Button
          type="text"
          size="small"
          icon={<EyeOutlined />}
          onClick={() => setActiveTask(task)}
        >
          详情
        </Button>
      )
    }
  ]

  return (
    <div className="ea-purchases-page">
      <div className="ea-task-metrics">
        <div className="ea-task-metric">
          <span>当前任务</span>
          <strong>{counts.total}</strong>
          <small>已加载的采购记录</small>
        </div>
        <div className="ea-task-metric">
          <span>等待审批</span>
          <strong>{counts.pending}</strong>
          <small>需要经理处理</small>
        </div>
        <div className="ea-task-metric">
          <span>已完成</span>
          <strong>{counts.completed}</strong>
          <small>工作流执行结束</small>
        </div>
        <div className="ea-task-metric">
          <span>已拒绝</span>
          <strong>{counts.rejected}</strong>
          <small>含预算规则拒绝</small>
        </div>
      </div>

      <Card className="ea-task-list-card">
        <div className="ea-task-section-head">
          <div>
            <h2>采购申请</h2>
            <p>
              查看申请状态、执行结果与任务详情
            </p>
          </div>

          <Space wrap>
            <Button
              icon={<ReloadOutlined />}
              onClick={onRefresh}
              loading={loading}
            >
              刷新
            </Button>

            {role === 'employee' && (
              <Button
                type="primary"
                icon={<PlusOutlined />}
                onClick={onCreate}
              >
                新建采购申请
              </Button>
            )}
          </Space>
        </div>

        <div className="ea-task-toolbar">
          <Input.Search
            allowClear
            placeholder="搜索采购标题、申请人或任务 ID"
            value={keyword}
            onChange={event => setKeyword(event.target.value)}
            className="ea-task-search"
          />

          <Select
            value={status}
            onChange={setStatus}
            options={filters}
            style={{ width: 164 }}
          />

          <span className="ea-task-result">
            共 {filteredTasks.length} 条结果
          </span>
        </div>

        <Table
          rowKey="task_id"
          dataSource={filteredTasks}
          columns={columns}
          loading={loading}
          scroll={{ x: 980 }}
          locale={{
            emptyText: (
              <Empty description="没有符合条件的采购任务" />
            )
          }}
          pagination={{
            pageSize: 8,
            showSizeChanger: false,
            showTotal: total => `共 ${total} 条`
          }}
        />
      </Card>

      <Drawer
        title="采购任务详情"
        open={Boolean(activeTask)}
        onClose={() => setActiveTask(null)}
        width={520}
      >
        {activeTask && (
          <div className="ea-task-detail">
            <div className="ea-detail-heading">
              <span>采购申请</span>
              <h3>{activeTask.title}</h3>
              <StatusTag status={activeTask.status} />
            </div>

            <Descriptions
              column={1}
              size="middle"
              bordered
              items={[
                {
                  key: 'id',
                  label: '任务 ID',
                  children: (
                    <Text copyable={{
                      text: activeTask.task_id
                    }}>
                      {activeTask.task_id}
                    </Text>
                  )
                },
                {
                  key: 'amount',
                  label: '采购金额',
                  children: (
                    <Text strong>
                      {money(activeTask.amount_cents)}
                    </Text>
                  )
                },
                {
                  key: 'requester',
                  label: '申请人',
                  children: activeTask.requester_id || '—'
                },
                {
                  key: 'status',
                  label: '任务状态',
                  children: (
                    <StatusTag status={activeTask.status} />
                  )
                },
                {
                  key: 'order',
                  label: '采购单号',
                  children: activeTask.purchase_order_no
                    ? (
                      <Text copyable={{
                        text: activeTask.purchase_order_no
                      }}>
                        {activeTask.purchase_order_no}
                      </Text>
                    )
                    : '尚未生成'
                },
                {
                  key: 'created',
                  label: '创建时间',
                  children: formatDate(activeTask.created_at)
                }
              ]}
            />

            <p className="ea-detail-note">
              以上信息来自业务数据库。审批操作请前往
              「审批管理」，风险分析请前往「AI 智能分析」。
            </p>
          </div>
        )}
      </Drawer>
    </div>
  )
}
