import './BusinessPages.css'
import { useState } from 'react'
import {
  Alert,
  Button,
  Card,
  Empty,
  Select,
  Space,
  Tag,
  Typography
} from 'antd'
import {
  RobotOutlined,
  ReloadOutlined
} from '@ant-design/icons'
import './PurchaseAnalysis.css'
import BusinessReport from './BusinessReport'

const { Title, Text } = Typography

const decisionLabels = {
  auto_approve: '符合自动审批条件',
  pending_approval: '需要经理审批',
  rejected_by_policy: '超过预算上限'
}

export default function PurchaseAnalysis({ token, tasks }) {
  const [selectedId, setSelectedId] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const selectedTask = (
    tasks.find(task => task.task_id === selectedId)
    || tasks[0]
  )

  const options = tasks.map(task => ({
    value: task.task_id,
    label: `${task.title} · ${(task.amount_cents / 100).toFixed(2)}元`,
  }))

  async function generateReport() {
    if (!selectedTask || loading) return

    setLoading(true)
    setError('')
    setResult(null)

    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 180000)

    try {
      const response = await fetch(
        `/api/v1/purchases/${selectedTask.task_id}/analyze`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({}),
          signal: controller.signal
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          typeof data.detail === 'string'
            ? data.detail
            : `分析失败：HTTP ${response.status}`
        )
      }

      if (!data.ai_report) {
        throw new Error('AI 分析接口没有返回报告')
      }

      setResult(data)

    } catch (err) {
      setError(
        err.name === 'AbortError'
          ? 'AI 分析请求超时，请重试'
          : err.message
      )
    } finally {
      clearTimeout(timer)
      setLoading(false)
    }
  }

  return (
    <div className={result ? "ea-report-page ea-report-ready" : "ea-report-page"}>
      <Card title="GLM-5 智能采购分析">
        <Space
          orientation="vertical"
          size="middle"
          style={{ width: '100%' }}
        >
          <Text type="secondary">
            选择 PostgreSQL 中的真实采购任务，
            由 GLM-5 调用业务工具进行分析。
          </Text>

          {tasks.length === 0 ? (
            <Empty description="当前没有可分析的采购任务" />
          ) : (
            <>
              <Select
                style={{ width: '100%' }}
                placeholder="请选择采购任务"
                value={selectedTask?.task_id}
                options={options}
                showSearch={{ optionFilterProp: 'label' }}
                onChange={value => {
                  setSelectedId(value)
                  setResult(null)
                  setError('')
                }}
              />

              <Space wrap>
                <Tag>
                  金额：{(
                    selectedTask.amount_cents / 100
                  ).toFixed(2)} 元
                </Tag>
                <Tag color="blue">
                  当前状态：{selectedTask.status}
                </Tag>
              </Space>

              <Button
                type="primary"
                icon={<RobotOutlined />}
                loading={loading}
                onClick={generateReport}
              >
                {loading ? 'GLM 正在分析...' : '生成 AI 分析报告'}
              </Button>
            </>
          )}

          <Alert
            type="info"
            showIcon
            title="AI 只提供辅助建议"
            description="采购金额、审批规则和最终审批结果以业务系统为准。生成报告会调用 GLM API，可能产生模型调用费用。"
          />
        </Space>
      </Card>

      {error && (
        <Alert
          style={{ marginTop: 18 }}
          type="error"
          showIcon
          title="AI 分析失败"
          description={error}
        />
      )}

      {result && (
        <Card
          style={{ marginTop: 20 }}
          title={
            <Space>
              <RobotOutlined />
              采购审核参考报告
            </Space>
          }
          extra={
            <Button
              icon={<ReloadOutlined />}
              loading={loading}
              onClick={generateReport}
            >
              重新分析
            </Button>
          }
        >
          <Space wrap style={{ marginBottom: 18 }}>
            <Tag color={
              result.status === 'completed' ? 'green' : 'blue'
            }>
              当前状态：{
                ({
                  completed: '已完成',
                  pending_approval: '待审批',
                  approved: '已批准',
                  rejected: '已拒绝',
                  rejected_by_policy: '规则拒绝'
                })[result.status] || result.status
              }
            </Tag>
            <Tag color="blue">
              {result.policy?.decision === 'pending_approval'
                ? '超过自动审批阈值'
                : decisionLabels[result.policy?.decision]
                  || result.policy?.decision}
            </Tag>
          </Space>

          <Text type="secondary">
            分析依据：企业采购规则与历史采购记录
          </Text>

          <div className="purchase-ai-report" tabIndex={0} aria-label="采购分析报告，可独立滚动"><BusinessReport content={result.ai_report} /></div>

          <Alert
            type="warning"
            showIcon
            title={result.disclaimer || 'AI 分析仅供参考'}
          />
        </Card>
      )}
    </div>
  )
}
