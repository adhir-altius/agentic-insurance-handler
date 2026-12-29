import { useState } from "react";
import { postJson } from "./api";
import type { Claim, Handler } from "./api";
import { DecisionBadge } from "./Badges";
import { money } from "./format";

interface Props {
  claim: Claim;
  handlers: Handler[];
  onSignedOff: () => void;
}

function SignOff({ claim, handlers, onSignedOff }: Readonly<Props>) {
  const [handlerId, setHandlerId] = useState("");
  const [failed, setFailed] = useState(false);

  const signOff = () => {
    postJson(`/api/claims/${claim.claim_id}/sign-off`, {
      handler_id: handlerId,
    })
      .then(onSignedOff)
      .catch(() => {
        setFailed(true);
      });
  };

  return (
    <div className="sign-off">
      <p>
        <strong>Not paid.</strong> This payout needs a handler's sign-off before
        it is paid.
      </p>
      <label>
        Handler
        <select
          value={handlerId}
          onChange={(event) => {
            setHandlerId(event.target.value);
          }}
        >
          <option value="">Choose a handler</option>
          {handlers
            .filter((handler) => handler.can_approve_over_limit)
            .map((handler) => (
              <option key={handler.handler_id} value={handler.handler_id}>
                {handler.name}
              </option>
            ))}
        </select>
      </label>
      <button type="button" disabled={!handlerId} onClick={signOff}>
        Sign off and pay {money(claim.payout ?? 0)}
      </button>
      {failed && (
        <p role="alert">The sign-off didn't go through. Please try again.</p>
      )}
    </div>
  );
}

function Payment({ claim, handlers, onSignedOff }: Readonly<Props>) {
  if (claim.paid_amount !== null) {
    const signer = handlers.find((h) => h.handler_id === claim.signed_off_by);
    return (
      <div className="payment">
        <p>
          <strong>Paid</strong>{" "}
          <span className="mono">{money(claim.paid_amount)}</span>
        </p>
        {signer && <p>Signed off by {signer.name}</p>}
      </div>
    );
  }
  if (claim.status === "waiting_for_sign_off") {
    return (
      <SignOff claim={claim} handlers={handlers} onSignedOff={onSignedOff} />
    );
  }
  return (
    <p className="payment">
      <strong>Not paid</strong>
    </p>
  );
}

export function DecisionPanel(props: Readonly<Props>) {
  const { claim } = props;
  let body;
  if (claim.decision) {
    body = (
      <>
        <p className="outcome">
          <DecisionBadge decision={claim.decision} />
          {claim.decision === "approve" && (
            <span className="mono payout">{money(claim.payout ?? 0)}</span>
          )}
        </p>
        <p>{claim.reason}</p>
        <p className="muted">Policy section: {claim.policy_section}</p>
        {claim.decision === "approve" && <Payment {...props} />}
      </>
    );
  } else if (claim.status === "in_progress") {
    body = <p className="muted">The agent is working on this claim.</p>;
  } else if (claim.status === "left_for_handler") {
    body = (
      <p>
        No decision. The agent couldn't finish this claim in two attempts, so
        it's left for a handler.
      </p>
    );
  } else {
    body = <p className="muted">No decision yet.</p>;
  }

  return (
    <section className="panel" aria-label="Decision">
      <h2>Decision</h2>
      {body}
    </section>
  );
}
