import type { Instructions } from "./api";
import { useApi } from "./useApi";

export function InstructionsPage() {
  const { data } = useApi<Instructions>("/api/instructions");

  return (
    <>
      <h1>The agent's instructions</h1>
      <p className="muted">
        What the Claims Agent is told. They are read only.
      </p>
      {data ? (
        <div className="stack">
          <section className="panel" aria-label="Running the queue">
            <h2>Running the queue</h2>
            <div className="instructions">{data.queue}</div>
          </section>
          <section className="panel" aria-label="Working a claim">
            <h2>Working a claim</h2>
            <div className="instructions">{data.claim}</div>
          </section>
        </div>
      ) : (
        <p className="muted">Loading the instructions</p>
      )}
    </>
  );
}
