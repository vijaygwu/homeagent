// What was read of a PDF, before any of it is used
// (docs/specs/m5-2-a-pdf-that-holds-text.md): how many pages, each page to
// look at, every page's text, and what the text is made with. The text is a
// stranger's and is data: it is shown as text, line by line, and nothing here
// sets HTML. Nothing is sent.
import { type ReactNode, useState } from "react";
import type { PdfHyphen, PdfPage } from "../../api/onboarding";
import {
  doubtsOf,
  lettersOf,
  needsALook,
  type PdfReading,
  pagesWords,
  repeatedLines,
  textOfPage,
  type Written,
} from "./pdf";
import {
  brokenWords,
  JOIN,
  KEEP_THE_HYPHEN,
  LEAVE_AS_IT_IS,
  LEAVE_BROKEN,
  LEAVE_IT_OUT,
  LOOKED,
  lettersWords,
  otherPages,
  PDF_NOT_KEPT,
  PDF_REPLACES,
  PUT_IT_THERE,
  pagesRead,
  REPEATED_LINES,
  repeatedWords,
  settledWords,
  USE_THIS_TEXT,
} from "./words";

/** A part that opens in place. What is in it is drawn once it is open: a PDF
 * can have 300 pages. */
function Opens({
  title,
  children,
}: {
  title: string;
  children: () => ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <div className="add-document-opens">
      <button
        type="button"
        className="quiet"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        {title}
      </button>
      {open && children()}
    </div>
  );
}

function Pages({ pages }: { pages: readonly PdfPage[] }) {
  return pages.map((page) => (
    <Opens
      key={page.page}
      title={`Page ${page.page}: ${lettersWords(lettersOf(page))}`}
    >
      {() => <div className="add-document-text">{textOfPage(page)}</div>}
    </Opens>
  ));
}

type WordsProps = {
  /** The words with their places in the reading. */
  words: readonly { hyphen: PdfHyphen; at: number }[];
  written: readonly Written[];
  onWrite: (at: number, written: Written) => void;
};

function Words({ words, written, onWrite }: WordsProps) {
  return words.map(({ hyphen, at }) => {
    const choices: { is: Written; label: string }[] = [
      { is: "joined", label: `${JOIN}: ${hyphen.joined}` },
      { is: "kept", label: `${KEEP_THE_HYPHEN}: ${hyphen.kept}` },
      { is: null, label: LEAVE_BROKEN },
    ];
    return (
      <section
        key={at}
        className="add-document-choice"
        aria-label={`${hyphen.kept}, page ${hyphen.page}`}
      >
        <p className="add-document-line">{`Page ${hyphen.page}, line ${hyphen.line}`}</p>
        <div className="form-buttons">
          {choices.map((one) => (
            <button
              key={one.label}
              type="button"
              className={(written[at] ?? null) === one.is ? "primary" : "quiet"}
              aria-pressed={(written[at] ?? null) === one.is}
              onClick={() => onWrite(at, one.is)}
            >
              {one.label}
            </button>
          ))}
        </div>
      </section>
    );
  });
}

type Props = {
  reading: PdfReading;
  /** Whether the page asks if the text in the box may go. */
  asking: boolean;
  disabled: boolean;
  onChange: (reading: PdfReading) => void;
  onUse: () => void;
  onReplace: () => void;
  onLeave: () => void;
};

export function ReadPdf({
  reading,
  asking,
  disabled,
  onChange,
  onUse,
  onReplace,
  onLeave,
}: Props) {
  const { pdf, staying, words, looked } = reading;
  const doubts = doubtsOf(pdf);
  const doubtful = pdf.pages.filter(needsALook);
  const others = pdf.pages.filter((page) => !needsALook(page));
  const repeated = repeatedLines(pdf);
  const listed = pdf.hyphens.map((hyphen, at) => ({ hyphen, at }));
  const settled = listed.filter(({ hyphen }) => hyphen.suggested !== null);
  const open = listed.filter(({ hyphen }) => hyphen.suggested === null);
  const write = (at: number, written: Written) =>
    onChange({
      ...reading,
      words: words.map((one, place) => (place === at ? written : one)),
    });

  return (
    <fieldset className="add-document-section" disabled={disabled}>
      <legend className="add-document-hidden">What was read of the PDF</legend>
      <p className="add-document-line">{pagesRead(pdf.pages.length)}</p>
      <p className="add-document-line">{PDF_NOT_KEPT}</p>
      {doubts.length > 0 && (
        <div className="add-document-question">
          {doubts.map((doubt) => (
            <p key={doubt} className="add-document-line">
              {doubt}
            </p>
          ))}
        </div>
      )}
      <Pages pages={doubtful} />
      {others.length > 0 && (
        <Opens
          title={
            doubtful.length > 0
              ? `The other ${otherPages(others.length)}`
              : `Every page: ${otherPages(others.length)}`
          }
        >
          {() => <Pages pages={others} />}
        </Opens>
      )}
      {repeated.length > 0 && (
        <section className="add-document-choice" aria-label={REPEATED_LINES}>
          <p className="add-document-note">{REPEATED_LINES}</p>
          {repeated.map(({ name, pages }) => (
            <div key={name}>
              <p className="add-document-line">
                {repeatedWords(name, pages.length, pdf.pages.length)}{" "}
                {pagesWords(pages)}.
              </p>
              <label className="add-document-tick">
                <input
                  className="add-document-box"
                  type="checkbox"
                  checked={!staying.includes(name)}
                  aria-label={`${LEAVE_IT_OUT}: ${name}`}
                  onChange={(event) =>
                    onChange({
                      ...reading,
                      staying: event.target.checked
                        ? staying.filter((one) => one !== name)
                        : [...staying, name],
                    })
                  }
                />
                {LEAVE_IT_OUT}
              </label>
            </div>
          ))}
        </section>
      )}
      {open.length > 0 && (
        <Opens title={brokenWords(open.length)}>
          {() => <Words words={open} written={words} onWrite={write} />}
        </Opens>
      )}
      {settled.length > 0 && (
        <Opens title={settledWords(settled.length)}>
          {() => <Words words={settled} written={words} onWrite={write} />}
        </Opens>
      )}
      <label className="add-document-tick">
        <input
          className="add-document-box"
          type="checkbox"
          checked={looked}
          onChange={(event) =>
            onChange({ ...reading, looked: event.target.checked })
          }
        />
        {LOOKED}
      </label>
      {asking ? (
        <div className="add-document-question" role="alert">
          <p className="add-document-line">{PDF_REPLACES}</p>
          <div className="form-buttons">
            <button type="button" disabled={!looked} onClick={onReplace}>
              {PUT_IT_THERE}
            </button>
            <button type="button" className="quiet" onClick={onLeave}>
              {LEAVE_AS_IT_IS}
            </button>
          </div>
        </div>
      ) : (
        <div className="form-buttons">
          <button
            type="button"
            className="primary"
            disabled={!looked}
            onClick={onUse}
          >
            {USE_THIS_TEXT}
          </button>
        </div>
      )}
    </fieldset>
  );
}
