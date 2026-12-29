import { Link } from "react-router";
import type { ClaimSummary } from "./api";
import { DecisionBadge, StatusBadge } from "./Badges";
import { RunPanel } from "./RunPanel";
import { STATUSES, day, money, words } from "./format";
import { useApi } from "./useApi";

function Outcome({ claim }: Readonly<{ claim: ClaimSummary }>) {
  if (!claim.decision) return null;
  return (
    <span className="outcome">
      <DecisionBadge decision={claim.decision} />
      {claim.decision === "approve" && claim.payout !== null && (
        <span className="mono">{money(claim.payout)}</span>
      )}
    </span>
  );
}

export function QueuePage() {
  const { data: claims } = useApi<ClaimSummary[]>("/api/claims", 2000);

  if (!claims) return <p className="muted">Loading the queue</p>;

  return (
    <>
      <h1>Claims queue</h1>
      <RunPanel />
      <ul className="counts" aria-label="Claims by status">
        {STATUSES.map((status) => (
          <li key={status} className="panel count">
            <span className="count-number">
              {claims.filter((claim) => claim.status === status).length}
            </span>
            <StatusBadge status={status} />
          </li>
        ))}
      </ul>
      <section className="panel table-panel">
        <table>
          <thead>
            <tr>
              <th scope="col">Claim</th>
              <th scope="col">Summary</th>
              <th scope="col">Type</th>
              <th scope="col" className="right">
                Claimed
              </th>
              <th scope="col">Submitted</th>
              <th scope="col">Status</th>
              <th scope="col">Decision</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <tr key={claim.claim_id}>
                <td>
                  <Link className="mono" to={`/claims/${claim.claim_id}`}>
                    {claim.claim_id}
                  </Link>
                </td>
                <td>{claim.summary}</td>
                <td>{words(claim.claim_type)}</td>
                <td className="mono right">{money(claim.amount_claimed)}</td>
                <td className="mono">{day(claim.submitted_on)}</td>
                <td>
                  <StatusBadge status={claim.status} />
                </td>
                <td>
                  <Outcome claim={claim} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
