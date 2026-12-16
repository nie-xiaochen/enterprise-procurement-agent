import { useMemo } from 'react'
import {
  Button, Empty, Space, Table, Tag
} from 'antd'
import {
  ArrowRightOutlined,
  PlusOutlined,
  ReloadOutlined
} from '@ant-design/icons'

import './DashboardOverview.css'

const statusInfo = {
  created: ['处理中', 'blue'],
  pending_approval: ['待经理审批', 'orange'],
  approved: ['已批准', 'blue'],
  completed: ['已完成', 'green'],
  rejected: ['已拒绝', 'red'],
  rejected_by_policy: ['规则拒绝', 'red']
}

const formatMoney = cents =>
  new Intl.NumberFormat('zh-CN', {
    style: 'currency',
    currency: 'CNY'
  }).format(Number(cents || 0) / 100)

function StatusTag({ status }) {
  const [label, color] =
    statusInfo[status] || [status, 'default']

  return <Tag color={color}>{label}</Tag>
}

export default function DashboardOverview({
  tasks,
  role,
  loading,
  onRefresh,
  onNavigate,
  onCreate
}) {
  const summary = useMemo(() => {
    const pending = tasks.filter(
      task => task.status === 'pending_approval'
    )

    const completed = tasks.filter(
      task => task.status === 'completed'
    )

    const rejected = tasks.filter(
      task => [
        'rejected',
        'rejected_by_policy'
      ].includes(task.status)
    )

    const other = tasks.length -
      pending.length -
      completed.length -
      rejected.length

    return {
      total: tasks.length,
      pending,
      completed,
      rejected,
      other
    }
  }, [tasks])

  const recentTasks = useMemo(() =>
    [...tasks]
      .sort((a, b) =>
        new Date(b.created_at) -
        new Date(a.created_at)
      )
      .slice(0, 6),
    [tasks]
  )

  const metrics = [
    {
      label: '采购申请',
      value: summary.total,
      caption: '当前已加载记录'
    },
    {
      label: '等待审批',
      value: summary.pending.length,
      caption: '待经理处理'
    },
    {
      label: '已完成采购',
      value: summary.completed.length,
      caption: '工作流执行完成'
    },
    {
      label: '已拒绝申请',
      value: summary.rejected.length,
      caption: '含预算规则拒绝'
    }
  ]

  const distribution = [
    {
      label: '已完成',
      value: summary.completed.length,
      color: '#38876b'
    },
    {
      label: '等待审批',
      value: summary.pending.length,
      color: '#d79b43'
    },
    {
      label: '已拒绝',
      value: summary.rejected.length,
      color: '#bf6262'
    },
    {
      label: '其他状态',
      value: summary.other,
      color: '#7d91ab'
    }
  ]

  const columns = [
    {
      title: '采购申请',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
      render: (title, record) => (
        <div className="ea-overview-purchase">
          <strong>{title}</strong>
          <span>ID {record.task_id?.slice(0, 8)}</span>
        </div>
      )
    },
    {
      title: '申请金额',
      dataIndex: 'amount_cents',
      key: 'amount',
      width: 145,
      align: 'right',
      render: value => (
        <strong className="ea-overview-money">
          {formatMoney(value)}
        </strong>
      )
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 155,
      render: value => <StatusTag status={value} />
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created',
      width: 190,
      render: value => value
        ? new Date(value).toLocaleString('zh-CN')
        : '—'
    }
  ]

  const primaryAction =
    role === 'manager'
      ? {
          label: '处理审批',
          action: () => onNavigate('approvals')
        }
      : role === 'employee'
      ? {
          label: '新建采购申请',
          action: onCreate
        }
      : {
          label: '查看采购任务',
          action: () => onNavigate('purchases')
        }

  return (
    <div className="ea-overview">
      <div className="ea-overview-heading">
        <div>
          <h2>采购工作台</h2>
          <p>
            汇总当前采购申请、审批进度与近期业务记录。
          </p>
        </div>

        <Space>
          <Button
            icon={<ReloadOutlined />}
            onClick={onRefresh}
            loading={loading}
          >
            刷新数据
          </Button>

          <Button
            type="primary"
            icon={
              role === 'employee'
                ? <PlusOutlined />
                : <ArrowRightOutlined />
            }
            onClick={primaryAction.action}
          >
            {primaryAction.label}
          </Button>
        </Space>
      </div>

      <div className="ea-overview-metrics">
        {metrics.map(metric => (
          <div
            key={metric.label}
            className="ea-overview-metric"
          >
            <span>{metric.label}</span>
            <strong>{metric.value}</strong>
            <small>{metric.caption}</small>
          </div>
        ))}
      </div>

      <div className="ea-overview-middle">
        <section className="ea-overview-panel">
          <div className="ea-overview-panel-heading">
            <div>
              <h3>待处理与关注</h3>
              <p>当前等待经理审批的采购申请</p>
            </div>

            <button
              type="button"
              onClick={() => onNavigate('approvals')}
            >
              审批中心 <ArrowRightOutlined />
            </button>
          </div>

          {summary.pending.length === 0 ? (
            <div className="ea-overview-empty">
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="当前没有待审批的采购申请"
              />
            </div>
          ) : (
            <div className="ea-overview-pending-list">
              {summary.pending.slice(0, 4).map(task => (
                <div
                  className="ea-overview-pending-item"
                  key={task.task_id}
                >
                  <div>
                    <strong>{task.title}</strong>
                    <span>
                      {task.requester_id || '未知申请人'}
                    </span>
                  </div>

                  <div className="ea-overview-pending-right">
                    <strong>
                      {formatMoney(task.amount_cents)}
                    </strong>
                    <StatusTag status={task.status} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="ea-overview-panel">
          <div className="ea-overview-panel-heading">
            <div>
              <h3>任务状态分布</h3>
              <p>基于当前已加载的采购记录</p>
            </div>
          </div>

          <div className="ea-overview-distribution">
            {distribution.map(item => {
              const percent = summary.total
                ? item.value / summary.total * 100
                : 0

              return (
                <div
                  key={item.label}
                  className="ea-overview-distribution-row"
                >
                  <div className="ea-overview-distribution-label">
                    <span>{item.label}</span>
                    <strong>{item.value}</strong>
                  </div>

                  <div className="ea-overview-bar">
                    <div
                      style={{
                        width: `${percent}%`,
                        background: item.color
                      }}
                    />
                  </div>
                </div>
              )
            })}
          </div>
        </section>
      </div>

      <section className="ea-overview-panel ea-overview-recent">
        <div className="ea-overview-panel-heading">
          <div>
            <h3>最近采购申请</h3>
            <p>按创建时间展示最近的业务记录</p>
          </div>

          <button
            type="button"
            onClick={() => onNavigate('purchases')}
          >
            查看全部 <ArrowRightOutlined />
          </button>
        </div>

        <Table
          rowKey="task_id"
          columns={columns}
          dataSource={recentTasks}
          pagination={false}
          loading={loading}
          scroll={{ x: 780 }}
          locale={{
            emptyText: '暂无采购记录'
          }}
        />
      </section>

      <p className="ea-overview-footnote">
        数据说明：当前指标基于采购列表 API 返回的记录统计，
        不代表数据库全量历史数据。
      </p>
    </div>
  )
}
