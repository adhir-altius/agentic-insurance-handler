import type { CustomerHistory, Policy } from "./api";
import { day, money, words } from "./format";
import { useApi } from "./useApi";

export function PolicyPanel({ policyId }: Readonly<{ policyId: string }>) {
  const { data: policy } = useApi<Policy>(`/api/policies/${policyId}`);

  return (
    <section className="panel" aria-label="Policy">
      <h2>
        Policy <span className="mono muted">{policyId}</span>
      </h2>
      {policy ? (
        <dl className="facts">
          <dt>Plan</dt>
          <dd>{words(policy.plan)}</dd>
          <dt>Add-ons</dt>
          <dd>
            {policy.add_ons.length > 0
              ? policy.add_ons.map(words).join(", ")
              : "None"}
          </dd>
          <dt>Trip</dt>
          <dd>{policy.trip.destination}</dd>
          <dt>Dates</dt>
          <dd className="mono">
            {day(policy.trip.departs_on)} to {day(policy.trip.returns_on)}
          </dd>
          <dt>Trip cost</dt>
          <dd className="mono">{money(policy.trip.trip_cost)}</dd>
          <dt>Bought</dt>
          <dd className="mono">{day(policy.purchased_on)}</dd>
          <dt>Travelers</dt>
          <dd>{policy.travelers.join(", ")}</dd>
        </dl>
      ) : (
        <p className="muted">Loading the policy</p>
      )}
    </section>
  );
}

export function HistoryPanel({ customerId }: Readonly<{ customerId: string }>) {
  const { data: history } = useApi<CustomerHistory>(
    `/api/customers/${customerId}/history`,
  );

  if (!history) {
    return (
      <section className="panel" aria-label="Customer">
        <h2>Customer</h2>
        <p className="muted">Loading the customer</p>
      </section>
    );
  }

  return (
    <section className="panel" aria-label="Customer">
      <h2>
        {history.name} <span className="mono muted">{customerId}</span>
      </h2>
      {history.previous_claims.length === 0 ? (
        <p className="muted">No earlier claims.</p>
      ) : (
        <ul className="history">
          {history.previous_claims.map((previous) => (
            <li key={previous.claim_id}>
              <span className="mono">{previous.claim_id}</span>{" "}
              <span className="muted">
                {words(previous.claim_type)}, filed{" "}
                <span className="mono">{day(previous.filed_on)}</span>
              </span>
              <br />
              {previous.summary}. {words(previous.outcome)},{" "}
              <span className="mono">{money(previous.amount_paid)}</span> paid.
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
