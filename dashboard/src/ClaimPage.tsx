import { Link, useParams } from "react-router";
import type { Claim, Handler, Step } from "./api";
import { StatusBadge } from "./Badges";
import { HistoryPanel, PolicyPanel } from "./CustomerPanels";
import { DecisionPanel } from "./DecisionPanel";
import { StepsPanel } from "./StepsPanel";
import { day, money, words } from "./format";
import { useApi } from "./useApi";

function ClaimDetails({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel" aria-label="The claim">
      <h2>The claim</h2>
      <dl className="facts">
        <dt>Type</dt>
        <dd>{words(claim.claim_type)}</dd>
        <dt>Incident</dt>
        <dd>
          <span className="mono">{day(claim.incident_date)}</span> in{" "}
          {claim.incident_location}
        </dd>
        <dt>Submitted</dt>
        <dd className="mono">{day(claim.submitted_on)}</dd>
        <dt>Claimed</dt>
        <dd className="mono">{money(claim.amount_claimed)}</dd>
      </dl>

      <h3>The customer's story</h3>
      <p>{claim.story}</p>

      <h3>Items</h3>
      <table>
        <thead>
          <tr>
            <th scope="col">Item</th>
            <th scope="col">Category</th>
            <th scope="col" className="right">
              Amount
            </th>
          </tr>
        </thead>
        <tbody>
          {claim.items.map((item) => (
            <tr key={item.description}>
              <td>{item.description}</td>
              <td>{words(item.category)}</td>
              <td className="mono right">{money(item.amount)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Documents</h3>
      {claim.documents.map((document) => (
        <article key={document.name} className="document">
          <h4>
            {document.name}{" "}
            <span className="muted">{words(document.type)}</span>
          </h4>
          <p>{document.content}</p>
        </article>
      ))}
    </section>
  );
}

export function ClaimPage() {
  const { claimId = "" } = useParams();
  const { data: claim, reload } = useApi<Claim>(`/api/claims/${claimId}`, 1000);
  const { data: steps } = useApi<Step[]>(`/api/claims/${claimId}/steps`, 1000);
  const { data: handlers } = useApi<Handler[]>("/api/handlers");

  if (!claim) return <p className="muted">Loading {claimId}</p>;

  return (
    <>
      <p>
        <Link to="/">Back to the queue</Link>
      </p>
      <div className="claim-title">
        <h1>
          <span className="mono">{claim.claim_id}</span> {claim.summary}
        </h1>
        <StatusBadge status={claim.status} />
      </div>
      <div className="claim-grid">
        <div className="stack">
          <ClaimDetails claim={claim} />
          <StepsPanel
            steps={steps ?? []}
            working={claim.status === "in_progress"}
          />
        </div>
        <div className="stack">
          <DecisionPanel
            claim={claim}
            handlers={handlers ?? []}
            onSignedOff={reload}
          />
          <PolicyPanel policyId={claim.policy_id} />
          <HistoryPanel customerId={claim.customer_id} />
        </div>
      </div>
    </>
  );
}
