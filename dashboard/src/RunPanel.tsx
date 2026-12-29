import type { Run, RunStatus, TodoStatus } from "./api";
import { time } from "./format";
import { useApi } from "./useApi";

const RUN_LABELS: Record<RunStatus, string> = {
  running: "Running",
  finished: "Finished",
  failed: "Failed",
  stopped: "Stopped",
};

const TODO_LABELS: Record<TodoStatus, string> = {
  to_do: "To do",
  in_progress: "In progress",
  done: "Done",
  left_for_handler: "Left for a handler",
};

function limit(cap: number | null): string {
  if (cap === null) return "the whole queue";
  return cap === 1 ? "1 claim" : `up to ${String(cap)} claims`;
}

export function RunPanel() {
  const { data: run } = useApi<Run | null>("/api/runs/current", 2000);
  if (!run) return null;

  const closed = run.todos.filter(
    (todo) => todo.status === "done" || todo.status === "left_for_handler",
  ).length;

  return (
    <section className="panel run" aria-label="The agent's run">
      <div className="run-title">
        <h2>The agent's to-do list</h2>
        <span className={`badge run-${run.status}`}>
          {RUN_LABELS[run.status]}
        </span>
        <span className="muted">
          Started <span className="mono">{time(run.started_at)}</span>, working{" "}
          {limit(run.cap)}
        </span>
        {run.todos.length > 0 && (
          <span className="muted run-progress">
            <span className="mono">
              {closed} of {run.todos.length}
            </span>{" "}
            closed
          </span>
        )}
      </div>
      {run.todos.length === 0 && run.status === "running" && (
        <p className="muted">The agent is planning its work.</p>
      )}
      <ol className="todos" aria-label="To-do list">
        {run.todos.map((todo) => (
          <li key={todo.content} className="todo">
            <span
              className={todo.status === "done" ? "todo-text-done" : undefined}
            >
              {todo.content}
            </span>
            <span className={`badge todo-${todo.status}`}>
              {TODO_LABELS[todo.status]}
            </span>
          </li>
        ))}
      </ol>
      {run.summary && <p className="run-summary">{run.summary}</p>}
    </section>
  );
}
