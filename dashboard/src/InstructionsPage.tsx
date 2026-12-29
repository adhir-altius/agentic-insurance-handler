import type { Text } from "./api";
import { useApi } from "./useApi";

export function InstructionsPage() {
  const { data } = useApi<Text>("/api/instructions");

  return (
    <>
      <h1>The agent's instructions</h1>
      <p className="muted">
        What the Claims Agent is told before it works each claim. They are read
        only.
      </p>
      {data ? (
        <section className="panel instructions">{data.text}</section>
      ) : (
        <p className="muted">Loading the instructions</p>
      )}
    </>
  );
}
