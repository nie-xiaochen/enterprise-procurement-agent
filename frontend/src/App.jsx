import './Workbench.css'
import { useEffect, useState } from 'react'
import {
  Layout, Menu, Card, Table, Typography, Form, InputNumber, Modal, Popconfirm,
  Tag, Button, Space, Input, Alert,
  ConfigProvider, Statistic, Row, Col
} from 'antd'
import {
  DashboardOutlined,
  ShoppingCartOutlined,
  CheckCircleOutlined,
  RobotOutlined,
  AuditOutlined,
  ReloadOutlined,
  LogoutOutlined
} from '@ant-design/icons'

import PurchaseAnalysis from './PurchaseAnalysis'

import PurchaseAudit from './PurchaseAudit'

import LoginPage from './LoginPage'

import PurchaseTasks from './PurchaseTasks'

import DashboardOverview from './DashboardOverview'

import ApprovalCenter from './ApprovalCenter'

const { Sider, Header, Content } = Layout
const { Title, Text } = Typography

const menuItems = [
  { key: 'overview', icon: <DashboardOutlined />, label: '系统总览' },
  { key: 'purchases', icon: <ShoppingCartOutlined />, label: '采购任务' },
  { key: 'approvals', icon: <CheckCircleOutlined />, label: '审批管理' },
  { key: 'ai', icon: <RobotOutlined />, label: 'AI 智能分析' },
  { key: 'audit', icon: <AuditOutlined />, label: '审计记录' }
]

const pageTitles = {
  overview: '系统总览',
  purchases: '采购任务',
  approvals: '审批管理',
  ai: 'AI 智能分析',
  audit: '审计记录'
}

const pageDescriptions = {
  overview: '查看业务运行情况与近期采购进度',
  purchases: '管理采购申请、查看处理状态和执行结果',
  approvals: '处理待审批申请与授权决策',
  ai: '查看采购政策、历史记录及风险分析',
  audit: '追踪关键操作和工作流执行记录'
}

const statusLabels = {
  created: '处理中',
  pending_approval: '待审批',
  approved: '已批准',
  completed: '已完成',
  rejected: '已拒绝',
  rejected_by_policy: '规则拒绝'
}

const statusColors = {
  created: 'processing',
  pending_approval: 'orange',
  approved: 'blue',
  completed: 'green',
  rejected: 'red',
  rejected_by_policy: 'red'
}

async function apiGet(path, token) {
  const response = await fetch(path, {
    headers: {
      Authorization: `Bearer ${token}`
    }
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : `HTTP ${response.status}`
    )
  }

  return data
}

async function apiPost(path, token, payload) {
  const response = await fetch(path, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(payload)
  })

  const raw = await response.text()
  let data

  try {
    data = JSON.parse(raw)
  } catch {
    data = { detail: raw }
  }

  if (!response.ok) {
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : `HTTP ${response.status}`
    )
  }

  return data
}

function normalizeTasks(data) {
  if (Array.isArray(data)) return data

  for (const key of ['tasks', 'items', 'data']) {
    if (Array.isArray(data?.[key])) {
      return data[key]
    }
  }

  throw new Error('采购列表响应格式不匹配，请检查后端接口')
}

export default function App() {
  const [selected, setSelected] = useState('overview')
  const [health, setHealth] = useState('checking')
  const [draftToken, setDraftToken] = useState('')
  const [token, setToken] = useState('')
  const [identity, setIdentity] = useState(null)
  const [tasks, setTasks] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [reviewing, setReviewing] = useState('')
  const [createForm] = Form.useForm()

  useEffect(() => {
    fetch('/health')
      .then(res => {
        if (!res.ok) throw new Error('服务不可用')
        return res.json()
      })
      .then(data => {
        setHealth(data.status === 'ok' ? 'online' : 'error')
      })
      .catch(() => setHealth('error'))
  }, [])

  async function loadTasks(currentToken) {
    const result = await apiGet(
      '/api/v1/purchases',
      currentToken
    )
    setTasks(normalizeTasks(result))
  }

  async function login() {
    const value = draftToken.trim()
    if (!value) {
      setError('请输入演示账号 Token')
      return
    }

    setLoading(true)
    setError('')

    try {
      const user = await apiGet(
        '/api/v1/purchases/me',
        value
      )

      await loadTasks(value)

      setIdentity(user)
      setToken(value)
      setDraftToken('')
      setSelected('purchases')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function refresh() {
    if (!token) return

    setLoading(true)
    setError('')

    try {
      await loadTasks(token)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function createPurchase(values) {
    if (identity?.role !== 'employee') return

    const amountCents = Math.round(Number(values.amount_yuan) * 100)
    const title = values.title?.trim()

    if (
      !title ||
      !Number.isSafeInteger(amountCents) ||
      amountCents <= 0
    ) {
      setError('请输入有效的采购标题和金额')
      return
    }

    setSaving(true)
    setError('')
    setNotice('')

    try {
      const task = await apiPost('/api/v1/purchases', token, {
        title,
        amount_cents: amountCents
      })

      await loadTasks(token)
      setCreateOpen(false)
      createForm.resetFields()
      setSelected('purchases')
      setNotice(
        `采购申请已提交，当前状态：${statusLabels[task.status] || task.status}`
      )
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function reviewTask(taskId, decision) {
    if (identity?.role !== 'manager') return

    setReviewing(taskId)
    setError('')
    setNotice('')

    try {
      const result = await apiPost(
        `/api/v1/purchases/${taskId}/review`,
        token,
        { decision }
      )

      await loadTasks(token)
      setNotice(
        `审批成功：${decision === 'approve' ? '批准' : '拒绝'}；` +
        `任务状态：${statusLabels[result.status] || result.status}`
      )
    } catch (err) {
      setError(err.message)
    } finally {
      setReviewing('')
    }
  }

  function logout() {
    setToken('')
    setIdentity(null)
    setTasks([])
    setDraftToken('')
    setError('')
    setSelected('overview')
  }

  const columns = [
    {
      title: '任务 ID',
      dataIndex: 'task_id',
      key: 'task_id',
      width: 205,
      ellipsis: true
    },
    {
      title: '采购标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true
    },
    {
      title: '金额（元）',
      dataIndex: 'amount_cents',
      key: 'amount_cents',
      render: value => (
        <Text strong>
          {value == null ? '-' : (value / 100).toFixed(2)}
        </Text>
      )
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: value => (
        <Tag color={statusColors[value] || 'default'}>
          {statusLabels[value] || value}
        </Tag>
      )
    },
    {
      title: '采购单号',
      dataIndex: 'purchase_order_no',
      key: 'purchase_order_no',
      ellipsis: true,
      render: value => value || '-'
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: value =>
        value ? new Date(value).toLocaleString('zh-CN') : '-'
    }
  ]

  if (!identity) {
    return (
      <LoginPage
        value={draftToken}
        onChange={setDraftToken}
        onSubmit={login}
        loading={loading}
        error={error}
        health={health}
      />
    )
  }

  return (
    <ConfigProvider
      theme={{
        token: { colorPrimary: '#1677ff', borderRadius: 8 }
      }}
    >
      <Layout className="ea-shell" style={{ minHeight: '100vh' }}>
        <Sider className="ea-sidebar" width={230} theme="dark">
          <div style={{
            color: 'white',
            padding: '28px 20px',
            fontWeight: 600,
            fontSize: 19
          }}>
            Enterprise Agent
          </div>

          <Menu
            theme="dark"
            mode="inline"
            items={menuItems}
            selectedKeys={[selected]}
            onClick={({ key }) => setSelected(key)}
          />
        </Sider>

        <Layout>
          <Header className="ea-header" style={{
            background: '#fff',
            padding: '0 28px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center'
          }}>
            <Text strong>采购与审批管理平台</Text>

            <Space>
              {identity && (
                <>
                  <Tag color="blue">{identity.role}</Tag>
                  <Text>{identity.user_id}</Text>
                  <Button
                    icon={<LogoutOutlined />}
                    onClick={logout}
                  >
                    退出
                  </Button>
                </>
              )}
              {!identity && <Tag>未登录</Tag>}
            </Space>
          </Header>

          <Content className="ea-content" style={{ padding: 28 }}>
            <Title level={3}>{pageTitles[selected]}</Title>

            <Text type="secondary">
              {pageDescriptions[selected]}
            </Text>

            {error && (
              <Alert
                style={{ marginTop: 20 }}
                type="error"
                title={error}
                showIcon
                closable
                onClose={() => setError('')}
              />
            )}

            {notice && (
              <Alert
                style={{ marginTop: 20 }}
                type="success"
                title={notice}
                showIcon
                closable
                onClose={() => setNotice('')}
              />
            )}

            {!identity ? (
              <Card
                title="演示账号登录"
                style={{ marginTop: 24, maxWidth: 520 }}
              >
                <Space
                  orientation="vertical"
                  style={{ width: '100%' }}
                >
                  <Text>
                    输入员工、经理或管理员的演示 Token
                  </Text>

                  <Input.Password
                    placeholder="Bearer Token"
                    value={draftToken}
                    onChange={e => setDraftToken(e.target.value)}
                    onPressEnter={login}
                    autoComplete="off"
                  />

                  <Button
                    type="primary"
                    loading={loading}
                    onClick={login}
                    block
                  >
                    登录并加载采购任务
                  </Button>

                  <Text type="secondary">
                    Token 仅保存在当前页面内存中，
                    刷新页面后需重新登录。
                  </Text>
                </Space>
              </Card>
            ) : selected === 'overview' ? (
              <DashboardOverview
                tasks={tasks}
                role={identity.role}
                loading={loading}
                onRefresh={refresh}
                onNavigate={setSelected}
                onCreate={() => setCreateOpen(true)}
              />
            ) : selected === 'purchases' ? (
              <PurchaseTasks
                tasks={tasks}
                loading={loading}
                role={identity.role}
                onCreate={() => setCreateOpen(true)}
                onRefresh={refresh}
              />
            ) : selected === 'approvals' ? (
              <ApprovalCenter
                tasks={tasks}
                role={identity.role}
                loading={loading}
                reviewing={reviewing}
                onReview={reviewTask}
                onRefresh={refresh}
              />
            ) : selected === 'ai' ? (
              <PurchaseAnalysis
                token={token}
                tasks={tasks}
              />
            ) : selected === 'audit' ? (
              <PurchaseAudit
                token={token}
                tasks={tasks}
              />
            ) : (
              <Card style={{ marginTop: 24 }}>
                <Alert
                  type="info"
                  title={`${pageTitles[selected]} 功能待接入`}
                  description="下一阶段继续接入对应业务 API。"
                  showIcon
                />
              </Card>
            )}

            {identity && (
              <div style={{ marginTop: 24 }}>
                <Tag color={
                  health === 'online' ? 'green' : 'red'
                }>
                  FastAPI：{
                    health === 'online' ? '在线' : '不可用'
                  }
                </Tag>
              </div>
            )}
          </Content>
        </Layout>
      </Layout>

      <Modal
        title="新建采购申请"
        open={createOpen}
        onCancel={() => !saving && setCreateOpen(false)}
        footer={null}
        destroyOnHidden
      >
        <Form
          form={createForm}
          layout="vertical"
          onFinish={createPurchase}
          initialValues={{ amount_yuan: 2000 }}
          style={{ marginTop: 20 }}
        >
          <Form.Item
            name="title"
            label="采购标题"
            rules={[
              { required: true, message: '请输入采购标题' },
              { max: 200, message: '标题不能超过200字' }
            ]}
          >
            <Input placeholder="例如：采购办公显示器" maxLength={200} />
          </Form.Item>

          <Form.Item
            name="amount_yuan"
            label="采购金额（元）"
            rules={[
              { required: true, message: '请输入采购金额' },
              { type: 'number', min: 0.01, message: '金额必须大于0' }
            ]}
          >
            <InputNumber
              min={0.01}
              step={0.01}
              precision={2}
              style={{ width: '100%' }}
              addonAfter="元"
            />
          </Form.Item>

          <Alert
            type="info"
            showIcon
            title="500元以内自动审批；超过500元需要经理审批；超过10000元按规则拒绝。"
            style={{ marginBottom: 20 }}
          />

          <Button
            htmlType="submit"
            type="primary"
            loading={saving}
            block
          >
            提交采购申请
          </Button>
        </Form>
      </Modal>
    </ConfigProvider>
  )
}
