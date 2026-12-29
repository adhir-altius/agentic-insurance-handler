import { useParams } from "react-router";
import type { Claim } from "./api";
import { StatusBadge } from "./Badges";
import { useApi } from "./useApi";

export function ClaimPage() {
  const { claimId = "" } = useParams();
  const { data: claim } = useApi<Claim>(`/api/claims/${claimId}`, 1000);

  if (!claim) return <p className="muted">Loading {claimId}</p>;

  return (
    <>
      <h1>
        <span className="mono">{claim.claim_id}</span> {claim.summary}
      </h1>
      <StatusBadge status={claim.status} />
    </>
  );
}
