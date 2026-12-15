// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { PageId } from '../../layout/navigation'
import type { Task } from './tasks'

function TaskRow({
  task,
  primary,
  onNavigate,
}: {
  task: Task
  primary: boolean
  onNavigate: (page: PageId) => void
}) {
  const TaskIcon = task.icon
  return (
    <div className="home-task">
      <div className={`home-task-icon ${task.tone}`}>
        <TaskIcon size={22} weight="duotone" aria-hidden="true" />
      </div>
      <div className="home-task-text">
        <div className="home-task-title">
          <strong>{task.title}</strong>
          <span className={`home-tag ${task.tone}`}>{task.tag}</span>
        </div>
        <div className="label">{task.detail}</div>
      </div>
      <button
        className={`btn ${primary ? 'btn-primary' : 'btn-secondary'}`}
        onClick={() => onNavigate(task.target)}
      >
        {task.action}
      </button>
    </div>
  )
}

export function NeedsAttention({
  tasks,
  onNavigate,
}: {
  tasks: Task[]
  onNavigate: (page: PageId) => void
}) {
  return (
    <section className="stack" aria-labelledby="home-attention">
      {/* The greeting already counts these tasks, so the heading is for screen readers only. */}
      <h2 id="home-attention" className="visually-hidden">
        Needs attention, most urgent first
      </h2>
      <div className="card home-tasks">
        {tasks.map((task, i) => (
          <TaskRow key={task.title} task={task} primary={i === 0} onNavigate={onNavigate} />
        ))}
      </div>
    </section>
  )
}
