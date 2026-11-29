// The button that takes a table away as a file
// (docs/specs/b1-the-boards-monthly-list.md): "Download CSV", in a row of
// its own, `div.table-tools`, between the row of the month and the table.
// The Trial balance and each tab of the Statements page draw it, where the
// page shows a table that has a row to write.
//
// A press makes the file from the answer the page holds and hands it over.
// Nothing is asked of the server, and a press changes nothing else on the
// page. Where the file cannot be made, the row says so and nothing more is
// done: the writer refused a cell, or the hand-over failed.
import { useState } from "react";
import { csvBytes } from "../csv";
import { saveFile } from "../download";
import type { CsvTable } from "./reportCsv";

export function DownloadCsv({
  name,
  table,
}: {
  /** The file's name. */
  name: string;
  /** The file's columns and rows, made when the button is pressed. */
  table: () => CsvTable;
}) {
  const [failed, setFailed] = useState(false);

  function press() {
    try {
      const { columns, rows } = table();
      saveFile(name, csvBytes(columns, rows));
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }

  // The row is drawn with its button and never without it.
  return (
    <div className="table-tools">
      <button type="button" onClick={press}>
        Download CSV
      </button>
      {failed && (
        <p className="error" role="alert">
          Could not make the file.
        </p>
      )}
    </div>
  );
}
