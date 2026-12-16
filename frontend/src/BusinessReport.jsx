import './BusinessReport.css'

export default function BusinessReport({ content }) {
  const text = String(content || '')
    .replace(/\r\n/g, '\n')
    .trim()

  const sections = []
  const introduction = []
  let current = null

  for (const line of text.split('\n')) {
    const value = line.trim()

    if (/^[一二三四五六七八九十]+、/.test(value)) {
      current = {
        title: value,
        paragraphs: []
      }
      sections.push(current)
    } else if (current) {
      current.paragraphs.push(line)
    } else if (value) {
      introduction.push(value)
    }
  }

  return (
    <article className="business-report">
      <header className="business-report-header">
        <h2>采购审核参考报告</h2>
        <p>基于采购规则与历史业务记录形成的分析意见</p>
      </header>

      {sections.length ? (
        sections.map((section, index) => (
          <section
            className="business-report-section"
            key={index}
          >
            <h3>{section.title}</h3>
            <p>{section.paragraphs.join('\n').trim()}</p>
          </section>
        ))
      ) : (
        <p className="business-report-fallback">{text}</p>
      )}

      <footer className="business-report-footer">
        本报告供内部采购审核参考，实际审批结论
        以业务系统记录为准。
      </footer>
    </article>
  )
}
