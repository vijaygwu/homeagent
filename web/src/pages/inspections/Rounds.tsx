// The rounds of an association (docs/specs/m4-7-1-inspections.md,
// "Rounds"): one walk of the association for a day, the latest first, with
// how many photographs it holds and how many of them hold a finding. The
// day is the link and opens the round. A person who may act starts a round
// through the form its button opens in place.
//
// The view asks nothing: the rounds are the page's reading, which the
// frame hands it and asks again after the command.
import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { dayInWords } from "../../dates";
import { keyFor } from "../../idempotency";
import { useKeyboardPlace } from "./forms";
import { type FrameProps, roundAddress } from "./reading";
import { NOT_KNOWN, refusalWords, sent } from "./refusals";

type StartPayload = components["schemas"]["StartInspectionRoundPayload"];

/**
 * The button **Start a round** and, in its place while it is open, the
 * form with its one field. The command goes out under the key of the
 * user, the command and the association, so that a second press of an
 * unchanged form replays. When it is carried out the form closes and the
 * page's reading is asked again; when it is refused the form stays and
 * says why; and with no answer the reading is asked again before anything
 * more can be sent.
 */
function StartRound({ associationId, user, readAgain }: FrameProps) {
  const [open, setOpen] = useState(false);
  const [day, setDay] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const { form, opener } = useKeyboardPlace(open);

  function close() {
    setOpen(false);
    setDay("");
    setMessage(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    // A form with no day sends nothing.
    if (busy || day === "") {
      return;
    }
    const payload: StartPayload = {
      association_id: associationId,
      walked_on: day,
    };
    setBusy(true);
    setMessage(null);
    const key = keyFor(
      {
        userId: user?.id ?? "",
        command: "start_inspection_round",
        rowId: associationId,
      },
      payload,
    );
    const answer = await sent(
      api.POST("/api/commands/start_inspection_round", {
        body: { idempotency_key: key, payload },
      }),
    );
    if (answer.kind === "done") {
      close();
      await readAgain();
    } else if (answer.kind === "refused") {
      // The form stays as it is, so that the same press sends the same key.
      setMessage(refusalWords(answer, "start_round"));
    } else if (await readAgain()) {
      setMessage(NOT_KNOWN);
    }
    setBusy(false);
  }

  if (!open) {
    return (
      <div className="inspection-tools">
        <button type="button" ref={opener} onClick={() => setOpen(true)}>
          Start a round
        </button>
      </div>
    );
  }
  return (
    <form className="inspection-form" ref={form} onSubmit={submit}>
      <div className="inspection-fields">
        <label>
          Day walked
          <input
            type="date"
            required
            value={day}
            onChange={(event) => setDay(event.target.value)}
          />
        </label>
      </div>
      <div className="form-buttons">
        <button type="submit" disabled={busy}>
          Start
        </button>
        <button type="button" disabled={busy} onClick={close}>
          Cancel
        </button>
      </div>
      {message !== null && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
    </form>
  );
}

export function Rounds(props: FrameProps) {
  const { associationId, reading, mayAct } = props;
  return (
    <>
      {mayAct && <StartRound {...props} />}
      <div className="table-card">
        {reading.rounds.length === 0 ? (
          <p className="status">No round yet.</p>
        ) : (
          <table className="inspection-rounds">
            <caption>Rounds</caption>
            <thead>
              <tr>
                <th scope="col">Day walked</th>
                <th scope="col" className="number">
                  Photographs
                </th>
                <th scope="col" className="number">
                  With a finding
                </th>
              </tr>
            </thead>
            <tbody>
              {/* In the server's order: the latest day first. */}
              {reading.rounds.map((round) => (
                <tr key={round.id}>
                  <td>
                    {/* A day stays on one line. */}
                    <Link
                      className="row-link nowrap"
                      to={roundAddress(associationId, round.id)}
                    >
                      {dayInWords(round.walked_on)}
                    </Link>
                  </td>
                  <td className="number">{round.photographs}</td>
                  <td className="number">{round.with_finding}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
