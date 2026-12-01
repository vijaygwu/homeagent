// The form that adds a photograph to a round
// (docs/specs/m4-7-1-inspections.md, "A round" and "Where the bytes
// travel"): a home of the association and one PNG file. The view of the
// round draws it under the row of its tools while its button was pressed.
//
// The file's bytes go to the one endpoint that takes a file, as standard
// base64, with the round, the home and a key, and with nothing else: the
// page states no type and works out no digest, since the server reads
// what a file is from its own bytes.
//
// The key is not `keyFor`'s. That one would give a file its old key when
// it is added again after its withdrawal, and the server would answer
// with the withdrawn photograph. This form's key is made when the form
// opens and made anew when the home or the file is changed; until then,
// and until the form closes, it is kept, so that a press sent twice is
// one call.
import { useQuery } from "@tanstack/react-query";
import { type FormEvent, type RefObject, useState } from "react";
import { api } from "../../api/client";
import { randomKey } from "../../idempotency";
import { base64Of, bytesOf } from "./fileBytes";
import type { Home } from "./reading";
import { NOT_KNOWN, NOT_SAVED, refusalWords, sent } from "./refusals";

// The most bytes a photograph may have, as the server holds it.
const MOST_BYTES = 1_500_000;

// What the form says of a file that has more, before anything is sent.
// It is the page's own refusal and no code of the server's, so it stands
// here and not in the table of the refusals.
const OVER_MOST_BYTES = "That file is over 1,500,000 bytes.";

/**
 * The form: **Home**, the association's homes by label with their
 * streets, asked when the form opens; **File**, one PNG file; **Add** and
 * **Cancel**. It starts with nothing chosen. When the photograph was
 * added the form closes and the readings are asked again; a refusal is an
 * alert in the form, which stays as it was; and with no answer the
 * readings are asked again before anything more can be sent.
 */
export function AddPhotograph({
  associationId,
  roundId,
  form,
  readAgain,
  onClose,
}: {
  associationId: string;
  roundId: string;
  /** The form's element, which the keyboard's place is told by. */
  form: RefObject<HTMLFormElement | null>;
  /** Asks the page's reading and the round's list again, and gives
   * whether the page's reading was answered. */
  readAgain: () => Promise<boolean>;
  onClose: () => void;
}) {
  const [unitId, setUnitId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  // Made once, when the form opens.
  const [key, setKey] = useState(() => randomKey());
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const homes = useQuery({
    queryKey: ["inspection-homes", associationId],
    queryFn: async (): Promise<Home[]> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/inspection-homes",
        { params: { path: { association_id: associationId } } },
      );
      if (!data) {
        throw new Error(`GET inspection homes answered ${response.status}`);
      }
      return data.items;
    },
  });

  /** Another home or another file is another photograph: a key of its
   * own, and nothing said of the one before. */
  function changed() {
    setKey(randomKey());
    setMessage(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    // A form with no home or no file sends nothing.
    if (busy || unitId === "" || file === null) {
      return;
    }
    // A file the server would not take is not read and not sent.
    if (file.size > MOST_BYTES) {
      setMessage(OVER_MOST_BYTES);
      return;
    }
    setBusy(true);
    setMessage(null);
    let image: string;
    try {
      image = base64Of(await bytesOf(file));
    } catch {
      // The browser could not read the file: nothing was sent.
      setMessage(NOT_SAVED);
      setBusy(false);
      return;
    }
    const answer = await sent(
      api.POST("/api/inspection-photographs", {
        body: {
          idempotency_key: key,
          round_id: roundId,
          unit_id: unitId,
          image_base64: image,
        },
      }),
    );
    if (answer.kind === "done") {
      onClose();
      await readAgain();
      return;
    }
    if (answer.kind === "refused") {
      // The form stays as it is, so that the same press sends the same key.
      setMessage(refusalWords(answer));
    } else if (await readAgain()) {
      setMessage(NOT_KNOWN);
    }
    setBusy(false);
  }

  return (
    <form className="inspection-form" ref={form} onSubmit={submit}>
      <div className="inspection-fields">
        <label>
          Home
          <select
            required
            value={unitId}
            onChange={(event) => {
              setUnitId(event.target.value);
              changed();
            }}
          >
            <option value="">
              {homes.isPending ? "Loading…" : "Choose a home"}
            </option>
            {/* In the server's order: by label. */}
            {(homes.data ?? []).map((home) => (
              <option key={home.id} value={home.id}>
                {home.label}, {home.street}
              </option>
            ))}
          </select>
        </label>
        <label>
          File
          <input
            type="file"
            accept="image/png"
            required
            onChange={(event) => {
              setFile(event.target.files?.[0] ?? null);
              changed();
            }}
          />
        </label>
      </div>
      {homes.isError && (
        <p className="error" role="alert">
          Could not load the homes.{" "}
          <button type="button" onClick={() => homes.refetch()}>
            Try again
          </button>
        </p>
      )}
      <div className="form-buttons">
        <button type="submit" disabled={busy}>
          Add
        </button>
        <button type="button" disabled={busy} onClick={onClose}>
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
