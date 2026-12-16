import './BusinessPages.css'
import { useState } from 'react'
import {
  Alert, Button, Card, Empty, Select,
  Space, Table, Tag, Typography
} from 'antd'
import {
  AuditOutlined, ReloadOutlined
} from '@ant-design/icons'

const { Text } = Typography

const eventNames = {
  task_created: '采购申请创建',
  approval_requested: '发起审批请求',
  approval_decided: '经理审批决定',
  workflow_finished: '工作流完成',
  workflow_recovered: '工作流故障恢复',
  policy_rejected: '采购规则拒绝',
  purchase_effect_recorded: '采购执行结果保存'
}

function normalizeAudits(data) {
  if (Array.isArray(data)) return data

  for (const key of [
    'logs', 'audit_logs', 'audit',
    'events', 'records', 'items', 'data'
  ]) {
    if (Array.isArray(data?.[key])) {
      return data[key]
    }
  }

  throw new Error('审计接口响应格式不符合预期')
}

function formatDetails(details) {
  if (details == null) return '-'
  if (typeof details === 'string') return details
  return JSON.stringify(details, null, 2)
}

export default function PurchaseAudit({ token, tasks }) {
  const [selectedId, setSelectedId] = useState('')
  const [logs, setLogs] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const task = (
    tasks.find(item => item.task_id === selectedId)
    || tasks[0]
  )

  async function loadAudits() {
    if (!task || loading) return

    setLoading(true)
    setError('')
    setLogs(null)

    try {
      const response = await fetch(
        `/api/v1/purchases/${task.task_id}/audit`,
        {
          headers: {
            Authorization: `Bearer ${token}`
          }
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          typeof data.detail === 'string'
            ? data.detail
            : `HTTP ${response.status}`
        )
      }

      setLogs(normalizeAudits(data))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const columns = [
    {
      title: '操作时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 190,
      render: value => (
        value
          ? new Date(value).toLocaleString('zh-CN')
          : '-'
      )
    },
    {
      title: '事件类型',
      dataIndex: 'event_type',
      key: 'event_type',
      width: 190,
      render: value => (
        <Tag color="blue">
          {eventNames[value] || value}
        </Tag>
      )
    },
    {
      title: '操作人',
      dataIndex: 'actor_id',
      key: 'actor_id',
      width: 160,
      render: value => value || 'system'
    },
    {
      title: '事件详情',
      dataIndex: 'details',
      key: 'details',
      render: details => (
        <pre style={{
          margin: 0,
          whiteSpace: 'pre-wrap',
          overflowWrap: 'anywhere',
          fontSize: 12
        }}>
          {formatDetails(details)}
        </pre>
      )
    }
  ]

  return (
    <div className="ea-audit-page">
      <Card
        title={
          <Space>
            <AuditOutlined />
            采购操作审计
          </Space>
        }
      >
        <Space
          orientation="vertical"
          size="middle"
          style={{ width: '100%' }}
        >
          <Text type="secondary">
            查询 PostgreSQL 中已记录的采购操作。
            包括申请创建、审批、采购完成和故障恢复等事件。
          </Text>

          {tasks.length === 0 ? (
            <Empty description="暂无采购任务" />
          ) : (
            <>
              <Select
                style={{ width: '100%' }}
                value={task?.task_id}
                showSearch={{ optionFilterProp: 'label' }}
                options={tasks.map(item => ({
                  value: item.task_id,
                  label: `${item.title} (${item.task_id.slice(0, 8)})`
                }))}
                onChange={value => {
                  setSelectedId(value)
                  setLogs(null)
                  setError('')
                }}
              />

              <Button
                type="primary"
                icon={<ReloadOutlined />}
                loading={loading}
                onClick={loadAudits}
              >
                查询审计记录
              </Button>
            </>
          )}
        </Space>
      </Card>

      {error && (
        <Alert
          type="error"
          title="审计记录查询失败"
          description={error}
          showIcon
          style={{ marginTop: 20 }}
        />
      )}

      {logs !== null && (
        <Card
          style={{ marginTop: 20 }}
          title={`审计记录（${logs.length} 条）`}
        >
          <Table
            rowKey={(record, index) =>
              String(record.id ?? index)
            }
            columns={columns}
            dataSource={logs}
            loading={loading}
            scroll={{ x: 950 }}
            pagination={{ pageSize: 10 }}
          />
        </Card>
      )}
    </div>
  )
}
