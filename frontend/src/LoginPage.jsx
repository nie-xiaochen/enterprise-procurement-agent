import {
  Alert,
  Button,
  ConfigProvider,
  Input
} from 'antd'

import {
  ApartmentOutlined,
  ArrowRightOutlined,
  AuditOutlined,
  CheckCircleOutlined,
  SafetyCertificateOutlined
} from '@ant-design/icons'

import './LoginPage.css'

const steps = [
  {
    number: '01',
    title: '提交采购申请',
    description: '统一登记采购需求、金额与申请信息'
  },
  {
    number: '02',
    title: '执行采购规则',
    description: '根据预算和审批阈值确定工作流分支'
  },
  {
    number: '03',
    title: '完成审批与执行',
    description: '自动处理或由授权经理审核'
  },
  {
    number: '04',
    title: '记录结果与审计',
    description: '持久化执行结果，支持异常恢复'
  }
]

export default function LoginPage({
  value,
  onChange,
  onSubmit,
  loading,
  error,
  health
}) {
  const online = health === 'online'

  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: '#2563eb',
          borderRadius: 8,
          fontFamily:
            'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif'
        }
      }}
    >
      <main className="enterprise-login">
        <section className="enterprise-intro">
          <header className="enterprise-brand">
            <div className="enterprise-brand-icon">
              <ApartmentOutlined />
            </div>

            <div>
              <strong>Enterprise Agent</strong>
              <span>采购与审批管理平台</span>
            </div>
          </header>

          <div className="enterprise-intro-content">
            <div className="enterprise-section-label">
              WORKFLOW MANAGEMENT
            </div>

            <h1>
              让复杂审批流程
              <br />
              变得清晰、可控。
            </h1>

            <p className="enterprise-intro-desc">
              一个面向企业内部业务的采购工作台。
              集中处理采购申请、审批决策、
              执行记录和智能分析。
            </p>

            <div className="enterprise-process">
              <div className="enterprise-process-heading">
                <span>采购处理流程</span>
                <span>流程示意</span>
              </div>

              <div className="enterprise-steps">
                {steps.map((step, index) => (
                  <div
                    className="enterprise-step"
                    key={step.number}
                  >
                    <div className="enterprise-step-marker">
                      <div className="enterprise-step-number">
                        {step.number}
                      </div>

                      {index < steps.length - 1 && (
                        <div className="enterprise-step-line" />
                      )}
                    </div>

                    <div className="enterprise-step-text">
                      <strong>{step.title}</strong>
                      <span>{step.description}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <footer className="enterprise-intro-footer">
            <div>
              <SafetyCertificateOutlined />
              <span>角色权限控制</span>
            </div>

            <div>
              <CheckCircleOutlined />
              <span>可靠工作流</span>
            </div>

            <div>
              <AuditOutlined />
              <span>操作可追溯</span>
            </div>
          </footer>
        </section>

        <section className="enterprise-auth">
          <div className="enterprise-auth-top">
            <span className="enterprise-env">
              DEVELOPMENT WORKSPACE
            </span>
          </div>

          <div className="enterprise-auth-main">
            <div className="enterprise-auth-heading">
              <span className="enterprise-auth-eyebrow">
                WORKSPACE SIGN IN
              </span>

              <h2>登录工作台</h2>

              <p>
                使用系统提供的演示访问凭证登录，
                进入采购与审批管理平台。
              </p>
            </div>

            <div className="enterprise-auth-form">
              <label htmlFor="enterprise-token">
                访问凭证
              </label>

              <Input.Password
                id="enterprise-token"
                size="large"
                placeholder="请输入演示 Token"
                value={value}
                onChange={e => onChange(e.target.value)}
                onPressEnter={onSubmit}
                autoComplete="off"
              />

              <div className="enterprise-input-help">
                支持员工、经理及管理员演示账号
              </div>

              {error && (
                <Alert
                  style={{ marginTop: 18 }}
                  type="error"
                  showIcon
                  title={error}
                />
              )}

              <Button
                type="primary"
                size="large"
                block
                loading={loading}
                onClick={onSubmit}
                className="enterprise-submit"
              >
                进入工作台
                <ArrowRightOutlined />
              </Button>
            </div>

            <div className="enterprise-security">
              <SafetyCertificateOutlined />

              <div>
                <strong>由服务端验证身份与角色</strong>
                <p>
                  演示 Token 仅保留在当前页面内存中，
                  刷新后需要重新登录。
                </p>
              </div>
            </div>

            <div className="enterprise-health">
              <span
                className={
                  online
                    ? 'enterprise-health-dot online'
                    : 'enterprise-health-dot'
                }
              />

              <span>
                {online
                  ? 'API 服务连接正常'
                  : health === 'checking'
                    ? '正在检查服务连接'
                    : 'API 服务连接异常'}
              </span>

              <span className="enterprise-health-tech">
                FastAPI · PostgreSQL
              </span>
            </div>
          </div>

          <footer className="enterprise-auth-footer">
            <span>Enterprise Agent Platform</span>
            <span>内部开发与演示环境</span>
          </footer>
        </section>
      </main>
    </ConfigProvider>
  )
}
