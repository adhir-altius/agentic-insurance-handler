import type { Step, StepKind } from "./api";
import { time } from "./format";

const KIND_LABELS: Record<StepKind, string> = {
  tool_call: "Tool call",
  tool_result: "Result",
  message: "Message",
  problem: "Problem",
};

const LONG = 300;

/** A long result's first line, such as the name of the section the agent read. */
function firstLine(content: string): string {
  const [line = ""] = content.split("\n", 1);
  return line.length <= 120 ? line : `${line.slice(0, 120)}…`;
}

function StepContent({ step }: Readonly<{ step: Step }>) {
  if (step.kind === "message" || step.kind === "problem") {
    return <p>{step.content}</p>;
  }
  if (step.kind === "tool_call" || step.content.length <= LONG) {
    return <pre>{step.content}</pre>;
  }
  return (
    <details>
      <summary>{firstLine(step.content)}</summary>
      <pre>{step.content}</pre>
    </details>
  );
}

export function StepsPanel({
  steps,
  working,
}: Readonly<{ steps: Step[]; working: boolean }>) {
  const empty = working
    ? "The agent is starting."
    : "The agent hasn't worked this claim yet.";

  return (
    <section className="panel" aria-label="The agent's work">
      <h2>The agent's work</h2>
      {steps.length === 0 && <p className="muted">{empty}</p>}
      <ol className="steps">
        {steps.map((step) => (
          <li key={step.step_id} className={`step step-${step.kind}`}>
            <div className="step-meta">
              <span className="step-kind">{KIND_LABELS[step.kind]}</span>
              <span className="mono muted">{time(step.created_at)}</span>
            </div>
            <StepContent step={step} />
          </li>
        ))}
      </ol>
      {working && steps.length > 0 && <p className="muted">Working…</p>}
    </section>
  );
}
