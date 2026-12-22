// What was recorded of a request (docs/specs/m2-3-architectural-requests.md,
// "What the staff see"): the record that stands, by whom and when, and under
// it each one it took the place of, marked "Earlier record". What a record
// says is drawn as the owner reads it, by the one component both sides have.
import { ChangeDecision } from "../../changeDecision";
import { ARCHITECTURAL_REQUEST, pillClass } from "../../states";
import { BETWEEN } from "../../things";
import { Time } from "../../times";
import type { Decision, Detail } from "./reading";
import { ANSWER } from "./words";

function Says({ record, request }: { record: Decision; request: Detail }) {
  if (record.outcome === "not_decided") {
    return <p className="architectural-line">{ANSWER.not_decided}.</p>;
  }
  return (
    <ChangeDecision
      outcome={record.outcome}
      decided_by={record.decided_by}
      decided_on={record.decided_on}
      text={record.text}
      section={record.section}
      association={request.association.name}
      company={request.company_name}
    />
  );
}

export function Records({ request }: { request: Detail }) {
  if (request.records.length === 0) {
    return null;
  }
  return (
    <section className="architectural-part architectural-records">
      <h3 className="architectural-title">What was recorded</h3>
      <ol className="architectural-record-list">
        {request.records.map((record) => {
          const stands = record.id === request.standing_id;
          return (
            <li
              key={record.id}
              className={
                stands
                  ? "architectural-record"
                  : "architectural-record architectural-earlier"
              }
            >
              <p className="architectural-record-head">
                {!stands && (
                  <span className="architectural-earlier-mark">
                    Earlier record
                  </span>
                )}
                {record.outcome !== "not_decided" && (
                  <span
                    className={pillClass(ARCHITECTURAL_REQUEST[record.outcome])}
                  >
                    {ARCHITECTURAL_REQUEST[record.outcome].text}
                  </span>
                )}
              </p>
              <Says record={record} request={request} />
              <p className="architectural-by">
                Recorded by {record.by}
                {BETWEEN}
                <Time value={record.at} />
              </p>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
