// What was read of a PDF, before any of it is used
// (docs/specs/m5-2-a-pdf-that-holds-text.md): how many pages, each page to
// look at, every page's text, and what the text is made with. The text is a
// stranger's and is data: it is shown as text, line by line, and nothing here
// sets HTML. Nothing is sent.
import { Fragment, type ReactNode, type Ref, useState } from "react";
import type { PdfHyphen, PdfPage } from "../../api/onboarding";
import {
  doubtsOf,
  isLeftOut,
  lettersOf,
  needsALook,
  type PdfReading,
  pagesWords,
  type Repeated,
  repeatedLines,
  type Written,
} from "./pdf";
import {
  brokenWords,
  countingWords,
  eachLine,
  FEW_PAGES,
  JOIN,
  KEEP_THE_HYPHEN,
  LEAVE_AS_IT_IS,
  LEAVE_BROKEN,
  LEAVE_IT_OUT,
  LEAVE_THEM_OUT,
  LEFT_OUT,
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

/** A page's text as it was read, with a word beside each line that does not
 * go into the box. */
function PageText({ page, reading }: { page: PdfPage; reading: PdfReading }) {
  return (
    <div className="add-document-text">
      {page.lines.map((line, at) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: a page's lines never change, and two can be the same
        <Fragment key={at}>
          {line.text}
          {isLeftOut(reading, page.page, at + 1) && (
            <>
              {" "}
              <span className="add-document-left-out">{LEFT_OUT}</span>
            </>
          )}
          {"\n"}
        </Fragment>
      ))}
    </div>
  );
}

function Pages({
  pages,
  reading,
}: {
  pages: readonly PdfPage[];
  reading: PdfReading;
}) {
  return pages.map((page) => (
    <Opens
      key={page.page}
      title={`Page ${page.page}: ${lettersWords(lettersOf(page))}`}
    >
      {() => <PageText page={page} reading={reading} />}
    </Opens>
  ));
}

/** More lines than this open in place: a PDF can have 300 pages. */
const MOST_LINES_SHOWN = 20;

/** Every line that is proposed to be left out, as it stands. */
function RepeatedLines({ one, pages }: { one: Repeated; pages: number }) {
  const on = one.pages;
  if (one.isSame) {
    return (
      <p className="add-document-line">
        {repeatedWords(one.lines[0]?.text.trim() ?? "", on.length, pages)}{" "}
        {pagesWords(on)}.
      </p>
    );
  }
  const lines = () => (
    <ul className="add-document-lines">
      {one.lines.map(({ page, text }, at) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: the lines never change, and two of one page can be the same
        <li key={at}>{`Page ${page}: "${text.trim()}"`}</li>
      ))}
    </ul>
  );
  const [first, last] = [one.lines.at(0), one.lines.at(-1)];
  return (
    <>
      <p className="add-document-line">{countingWords(on.length, pages)}</p>
      {one.lines.length > MOST_LINES_SHOWN ? (
        <Opens
          title={eachLine(
            one.lines.length,
            first?.text.trim() ?? "",
            last?.text.trim() ?? "",
          )}
        >
          {lines}
        </Opens>
      ) : (
        lines()
      )}
    </>
  );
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
  /** The first line, which the keyboard goes to once the PDF was read. */
  firstLine: Ref<HTMLParagraphElement>;
  onChange: (reading: PdfReading) => void;
  onUse: () => void;
  onReplace: () => void;
  onLeave: () => void;
};

export function ReadPdf({
  reading,
  asking,
  disabled,
  firstLine,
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
      <p className="add-document-line" ref={firstLine} tabIndex={-1}>
        {pagesRead(pdf.pages.length)}
      </p>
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
      <Pages pages={doubtful} reading={reading} />
      {others.length > 0 && (
        <Opens title={otherPages(others.length, doubtful.length === 0)}>
          {() => <Pages pages={others} reading={reading} />}
        </Opens>
      )}
      {pdf.pages.length < 3 && <p className="add-document-note">{FEW_PAGES}</p>}
      {repeated.length > 0 && (
        <section className="add-document-choice" aria-label={REPEATED_LINES}>
          <p className="add-document-note">{REPEATED_LINES}</p>
          {repeated.map((one) => (
            <div key={one.name}>
              <RepeatedLines one={one} pages={pdf.pages.length} />
              <label className="add-document-tick">
                <input
                  className="add-document-box"
                  type="checkbox"
                  checked={!staying.includes(one.name)}
                  aria-label={`${one.isSame ? LEAVE_IT_OUT : LEAVE_THEM_OUT}: ${one.lines[0]?.text.trim()}`}
                  onChange={(event) =>
                    onChange({
                      ...reading,
                      staying: event.target.checked
                        ? staying.filter((name) => name !== one.name)
                        : [...staying, one.name],
                    })
                  }
                />
                {one.isSame ? LEAVE_IT_OUT : LEAVE_THEM_OUT}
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
