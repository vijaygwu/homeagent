// The two calls a person makes on an invoice a vendor sent
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md). Recording is the ledger's
// own command as it is, under the key the invoice's reading gave: no file
// of the screens makes that key. A return goes out under a key by the
// person, the command and the invoice, so that the same call sent again has
// the key it had. How a call ended is worked out by the Owner emails page's
// `sent`.
import { api, type StaffUser } from "../../api/client";
import { keyFor } from "../../idempotency";
import { type Sent, sent } from "../owner-emails/calls";
import type { RecordPayload, ReturnPayload } from "./reading";

/** Records the bill, as the person. */
export function sendBill(
  billKey: string,
  payload: RecordPayload,
): Promise<Sent<unknown>> {
  return sent(
    api.POST("/api/commands/record_vendor_invoice", {
      body: { idempotency_key: billKey, payload },
    }),
  );
}

/** Returns the invoice to its vendor, who reads the reason. */
export function sendReturn(
  user: StaffUser,
  submissionId: string,
  reason: string,
): Promise<Sent<unknown>> {
  const payload: ReturnPayload = { submission_id: submissionId, reason };
  const key = keyFor(
    {
      userId: user.id,
      command: "return_vendor_submission",
      rowId: submissionId,
    },
    payload,
  );
  return sent(
    api.POST("/api/commands/return_vendor_submission", {
      body: { idempotency_key: key, payload },
    }),
  );
}
