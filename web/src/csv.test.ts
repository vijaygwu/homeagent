// The bytes of a file and its name (docs/specs/b1-the-boards-monthly-list.md,
// B1-8 and B1-9): `csv.ts` writes every file of the screens, and
// `download.ts` hands it over. The sources of the piece's new files are
// read as text for what they may not hold.
import { expect, test } from "vitest";
import {
  amount,
  type Cell,
  csvBytes,
  csvName,
  day,
  NOTHING,
  text,
} from "./csv";

type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string, options: { recursive: true }): string[];
};
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const files = node.process.getBuiltinModule("node:fs");
const WEB = node.process.cwd();

/** A file's bytes as numbers. */
function bytes(columns: string[], rows: Cell[][]): number[] {
  return Array.from(csvBytes(columns, rows));
}

/** A file as text, read back from its bytes as UTF-8. */
function written(columns: string[], rows: Cell[][]): string {
  return new TextDecoder("utf-8", { fatal: true }).decode(
    csvBytes(columns, rows),
  );
}

/** One cell as the one field of a file with one column. */
function field(cell: Cell): string {
  const file = written(["X"], [[cell]]);
  expect(file.startsWith("X\r\n")).toBe(true);
  expect(file.endsWith("\r\n")).toBe(true);
  return file.slice("X\r\n".length, -"\r\n".length);
}

// The largest whole number a browser holds exactly.
const LARGEST = 9007199254740991;

// protects=B1-8: a file is written byte for byte as the public format note for comma-separated values asks and as a sheet reads it: a header row and one row for each row given, fields parted by a comma, each row ended by a carriage return and a line feed, a field with a comma or a double quote between double quotes with the quote written twice, the text in UTF-8 with no mark before the first header;
// fails_when=a field with a comma is left unquoted, a double quote is not written twice, a field with none of the four signs is quoted, a row ends with a line feed alone, the last row has no line end, a mark stands before the header, an amount holds a thousands separator or a day is written in words;
// no_claim=one file of five columns and one row, held to its bytes written out as numbers; what a sheet makes of the file is not tried.
test("a file is its header and its rows, byte for byte", () => {
  const file = bytes(
    ["Row", "Paid to", "For", "Amount", "Day"],
    [
      [
        text("Item"),
        text("Gonzalez, King and Dodson"),
        text('He said "no"'),
        amount(105874),
        day("2025-02-10"),
      ],
    ],
  );
  // Row,Paid to,For,Amount,Day and a carriage return and a line feed.
  const header = [
    82, 111, 119, 44, 80, 97, 105, 100, 32, 116, 111, 44, 70, 111, 114, 44, 65,
    109, 111, 117, 110, 116, 44, 68, 97, 121, 13, 10,
  ];
  // Item,"Gonzalez, King and Dodson","He said ""no""",1058.74,2025-02-10
  // and a carriage return and a line feed.
  const row = [
    73, 116, 101, 109, 44, 34, 71, 111, 110, 122, 97, 108, 101, 122, 44, 32, 75,
    105, 110, 103, 32, 97, 110, 100, 32, 68, 111, 100, 115, 111, 110, 34, 44,
    34, 72, 101, 32, 115, 97, 105, 100, 32, 34, 34, 110, 111, 34, 34, 34, 44,
    49, 48, 53, 56, 46, 55, 52, 44, 50, 48, 50, 53, 45, 48, 50, 45, 49, 48, 13,
    10,
  ];
  expect(file).toEqual([...header, ...row]);
  // The numbers above are the text they stand for.
  expect(String.fromCharCode(...header)).toBe("Row,Paid to,For,Amount,Day\r\n");
  expect(String.fromCharCode(...row)).toBe(
    'Item,"Gonzalez, King and Dodson","He said ""no""",1058.74,2025-02-10\r\n',
  );
  // Its first byte is the R of the header: no mark stands before it. Its
  // last two are a carriage return and a line feed.
  expect(file[0]).toBe(82);
  expect(file.slice(-2)).toEqual([13, 10]);
  expect(Object.prototype.toString.call(csvBytes(["Row"], []))).toBe(
    "[object Uint8Array]",
  );
  // A header alone is a file of one row.
  expect(written(["Row", "Day"], [])).toBe("Row,Day\r\n");
  // Rows stand in the order given, each with its own line end.
  expect(
    written(
      ["A", "B"],
      [
        [text("one"), text("two")],
        [text("three"), text("four")],
      ],
    ),
  ).toBe("A,B\r\none,two\r\nthree,four\r\n");
});

// protects=B1-8: a text is written as it is, and quoted only where it must be: a field with a line feed or a carriage return is quoted and keeps it, a field with neither a comma, a quote nor a line end is not quoted, and a middle dot is its two bytes of UTF-8;
// fails_when=a field with a line end is not quoted or loses it, a plain field or one with a space, an apostrophe or a semicolon is quoted, a letter outside ASCII is written as one byte or as a question mark, or a cell of nothing is not an empty field;
// no_claim=the texts tried here; a sheet that needs a mark to read UTF-8 may show the middle dot as two signs, by the spec's known limits.
test("a text is quoted only where it must be, and nothing is an empty field", () => {
  expect(field(text("two\nlines"))).toBe('"two\nlines"');
  expect(field(text("two\r\nlines"))).toBe('"two\r\nlines"');
  expect(field(text("plain"))).toBe("plain");
  expect(field(text("a space; a semicolon and an apostrophe's"))).toBe(
    "a space; a semicolon and an apostrophe's",
  );
  expect(field(text('"'))).toBe('""""');
  expect(field(text("a,b"))).toBe('"a,b"');
  expect(field(text(""))).toBe("");
  expect(field(NOTHING)).toBe("");
  expect(written(["A", "B", "C"], [[NOTHING, text("x"), NOTHING]])).toBe(
    "A,B,C\r\n,x,\r\n",
  );
  // A middle dot is the two bytes 194 and 183.
  expect(bytes(["X"], [[text("a · b")]]).slice(3, -2)).toEqual([
    97, 32, 194, 183, 32, 98,
  ]);
});

// protects=B1-8 and ledger rule 6: an amount in a file is a plain number a sheet reads as a number: two decimals, a minus sign for a negative, no thousands separator, no parentheses and no sign of a currency, written from the integer's own digits, and a number a browser does not hold exactly is refused and never written rounded;
// fails_when=a zero is an empty field, five cents are not `0.05`, a negative stands in parentheses or loses its sign, an amount holds a comma, the largest exact number loses a cent, or 1.5 or one above the largest exact number is written and not refused with a `RangeError`;
// no_claim=the amounts tried here.
test("an amount is a plain number with two decimals, and what is not exact is refused", () => {
  expect(field(amount(0))).toBe("0.00");
  expect(field(amount(5))).toBe("0.05");
  expect(field(amount(50))).toBe("0.50");
  expect(field(amount(100))).toBe("1.00");
  expect(field(amount(-5))).toBe("-0.05");
  expect(field(amount(-123456))).toBe("-1234.56");
  expect(field(amount(123456789))).toBe("1234567.89");
  expect(field(amount(LARGEST))).toBe("90071992547409.91");
  expect(field(amount(-LARGEST))).toBe("-90071992547409.91");
  for (const cents of [
    1.5,
    LARGEST + 1,
    -LARGEST - 1,
    Number.NaN,
    Number.POSITIVE_INFINITY,
  ]) {
    expect(() => csvBytes(["X"], [[amount(cents)]]), String(cents)).toThrow(
      RangeError,
    );
  }
  // No field of an amount holds a separator, a parenthesis or a sign of a
  // currency, and none is quoted.
  for (const cents of [0, 5, -5, 123456789, -123456789, LARGEST]) {
    expect(field(amount(cents))).toMatch(/^-?[0-9]+\.[0-9]{2}$/);
  }
});

// protects=B1-8: a sheet does not read a memo or a vendor's name as a formula: a text that begins with `=`, `+`, `-`, `@`, a tab or a carriage return gets one apostrophe before it, and an amount below zero, which is a number, gets none;
// fails_when=a text that begins with one of the six signs is written as it is, gets two apostrophes, or is not quoted where it also holds a comma; a text that holds such a sign after its first character gets one; or a negative amount gets one;
// no_claim=the six signs the spec names; what a sheet does with an apostrophe is not tried, and a person will see it.
test("a text that begins like a formula gets an apostrophe, and a negative amount none", () => {
  expect(field(text("=1+1"))).toBe("'=1+1");
  expect(field(text("+1"))).toBe("'+1");
  expect(field(text("-1"))).toBe("'-1");
  expect(field(text("@SUM(A1)"))).toBe("'@SUM(A1)");
  expect(field(text("\tx"))).toBe("'\tx");
  expect(field(text("\rx"))).toBe('"\'\rx"');
  expect(field(text('=HYPERLINK("x","y")'))).toBe(
    '"\'=HYPERLINK(""x"",""y"")"',
  );
  // Only at its head.
  expect(field(text("a=b"))).toBe("a=b");
  expect(field(text("1-2"))).toBe("1-2");
  expect(field(text("me@example.com"))).toBe("me@example.com");
  expect(field(text("'=1"))).toBe("'=1");
  // An amount below zero is a number.
  expect(field(amount(-123456))).toBe("-1234.56");
  expect(field(amount(-1))).toBe("-0.01");
});

// protects=B1-8: a column's name is written as a text is, since the balance sheet's columns are the funds' names, which the server sends; a day is the day as stored and nothing else; and a row holds as many fields as the header;
// fails_when=a column's name with a comma is not quoted or one that begins with `=` gets no apostrophe, a day of another form is written and not refused with a `RangeError`, a day is written in words, or a row with a field too few or too many is written;
// no_claim=the forms tried here; whether the calendar holds a day is not asked, as `dates.ts` does not ask it.
test("a column's name is a text, a day is the day as stored, and a row has the header's length", () => {
  expect(written(["Row", "Reserve, replacement", "=Total"], [])).toBe(
    'Row,"Reserve, replacement",\'=Total\r\n',
  );
  expect(field(day("2025-02-10"))).toBe("2025-02-10");
  expect(field(day("2025-12-31"))).toBe("2025-12-31");
  for (const other of [
    "soon",
    "",
    "Feb 10, 2025",
    "2025-2-10",
    "2025-13-01",
    "2025-00-10",
    "2025-02-32",
    "2025-02-00",
    "2025-02-10T00:00:00Z",
    " 2025-02-10",
    "20250210",
  ]) {
    expect(() => csvBytes(["X"], [[day(other)]]), other).toThrow(RangeError);
  }
  expect(() => csvBytes(["A", "B"], [[text("one")]])).toThrow(RangeError);
  expect(() => csvBytes(["A"], [[text("one"), text("two")]])).toThrow(
    RangeError,
  );
  expect(() =>
    csvBytes(["A", "B"], [[text("one"), text("two")], [text("three")]]),
  ).toThrow(RangeError);
});

// protects=B1-9: a file's name says the association, the report and the month, in letters, digits and hyphens alone, and holds no day of today;
// fails_when=the name of the spec's example differs, a capital, a space, an apostrophe, an ampersand, a comma or a sign is kept, two signs make two hyphens, a hyphen stands at an end of the association's part, or a name of signs only gives an empty part;
// no_claim=the names tried here; where a browser saves the file is not tried.
test("a file's name is the association, the report and the month", () => {
  expect(
    csvName("Taylor Homeowners Association", "check-register", "2025-02"),
  ).toBe("taylor-homeowners-association-check-register-2025-02.csv");
  expect(csvName("O'Neil & Sons, HOA #2", "trial-balance", "2025-12")).toBe(
    "o-neil-sons-hoa-2-trial-balance-2025-12.csv",
  );
  expect(csvName("***", "general-ledger", "2025-01")).toBe(
    "association-general-ledger-2025-01.csv",
  );
  expect(csvName("", "balance-sheet", "2025-01")).toBe(
    "association-balance-sheet-2025-01.csv",
  );
  expect(csvName("  Élan — Villas  ", "income-statement", "2025-03")).toBe(
    "lan-villas-income-statement-2025-03.csv",
  );
  expect(csvName("Unit 7", "owners-balances-by-age", "2026-01")).toBe(
    "unit-7-owners-balances-by-age-2026-01.csv",
  );
  expect(csvName("A", "vendors-bills-by-age", "2026-01")).toBe(
    "a-vendors-bills-by-age-2026-01.csv",
  );
});

/** Every source file of the screens that is no test, by its path from
 * `web/`, with its text. */
function sources(): Map<string, string> {
  const found = new Map<string, string>();
  for (const name of files.readdirSync(`${WEB}/src`, { recursive: true })) {
    const path = `src/${name}`;
    if (
      /\.(ts|tsx)$/.test(path) &&
      !/\.test\.(ts|tsx)$/.test(path) &&
      !path.startsWith("src/test/") &&
      !path.endsWith(".d.ts")
    ) {
      found.set(path, files.readFileSync(`${WEB}/${path}`, "utf8"));
    }
  }
  return found;
}

// The files this piece adds to the screens, tests aside.
const NEW_FILES = [
  "src/csv.ts",
  "src/download.ts",
  "src/pages/reportCsv.ts",
  "src/pages/ledgerSheets.tsx",
  "src/pages/DownloadCsv.tsx",
  "src/pages/packetHolds.ts",
  "src/pages/BoardList.tsx",
];

// protects=B1-9 and the rule that a file has one place: only `download.ts` hands a file to the browser, the new files build no calendar object and read no clock, the rows of a file are made from the answer and never from a text a page wrote for a person, and no new file writes money the way the other pages do;
// fails_when=a source file of the screens other than `download.ts` names `Blob` or `createObjectURL`, one of the seven new files holds `new Date`, `Date.`, `Intl` or `today(`, in code or in a comment, `reportCsv.ts` names `formatCents`, `tableCents`, `figureCents`, `amountText`, `dayInWords`, `dayInFull` or `monthInWords`, or a new file names `formatCents`;
// no_claim=the sources are read as text, the tests and the generated types aside: a name put together another way would not be seen.
test("one file hands a file over, and the new files read no clock and write no money as a page does", () => {
  const every = sources();
  expect(every.size).toBeGreaterThan(40);
  for (const path of NEW_FILES) {
    expect(every.has(path), path).toBe(true);
  }
  const handing = [...every]
    .filter(([, source]) => /\bBlob\b|createObjectURL/.test(source))
    .map(([path]) => path);
  expect(handing).toEqual(["src/download.ts"]);
  const hands = every.get("src/download.ts") ?? "";
  expect(hands).toMatch(/\bnew Blob\(/);
  expect(hands).toContain("createObjectURL");
  expect(hands).toContain("text/csv;charset=utf-8");

  for (const path of NEW_FILES) {
    const source = every.get(path) ?? "";
    for (const clock of ["new Date", "Date.", "Intl", "today("]) {
      expect(source.includes(clock), `${path} holds ${clock}`).toBe(false);
    }
    expect(source.includes("formatCents"), `${path} names formatCents`).toBe(
      false,
    );
  }
  const rows = every.get("src/pages/reportCsv.ts") ?? "";
  for (const name of [
    "formatCents",
    "tableCents",
    "figureCents",
    "amountText",
    "dayInWords",
    "dayInFull",
    "monthInWords",
  ]) {
    expect(rows.includes(name), `reportCsv.ts names ${name}`).toBe(false);
  }
  // The scan sees what it looks for.
  expect(/\bBlob\b|createObjectURL/.test("new Blob([bytes])")).toBe(true);
  expect("const now = new Date();".includes("new Date")).toBe(true);
});
