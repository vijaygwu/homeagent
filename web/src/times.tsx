// A time of day in words: the one place for it, and the one file of the
// screens that builds a calendar object (docs/specs/u3-one-set-of-words.md).
//
// A time is written in the reader's own zone, as "Dec 1, 2026, 9:03:11 AM
// PST": the day as `dayInWords` writes it, the hour from 1 to 12, the
// minutes, the seconds where asked for, AM or PM, and the zone's short
// name. The words are those of `en-US` whatever the browser's language. It
// stands in a `time` element whose `datetime` is the value the server sent
// and whose `title` is the exact UTC value, "2026-12-01 17:03:11 UTC".
//
// No page cuts a stored time, and no page writes a time as "3 hours ago"
// or "yesterday".
import { dayInWords } from "./dates";

// A time written as ISO 8601 in UTC: a day, `T`, a time of day with or
// without a fraction of a second, and `Z` or an offset of nothing.
const UTC_TIME =
  /^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]+)?(?:Z|\+00:00)$/;

type Parts = {
  year: number;
  month: number;
  day: number;
  hour: number;
  minute: number;
  second: number;
  /** The day and the time of day as the text holds them. */
  utcDay: string;
  utcClock: string;
};

/** The numbers of a time written as ISO 8601 in UTC, read from its text;
 * null for a text that is not one. */
function partsOf(value: string): Parts | null {
  const found = UTC_TIME.exec(value);
  if (found === null) {
    return null;
  }
  const [
    ,
    year = "",
    month = "",
    day = "",
    hour = "",
    minute = "",
    second = "",
  ] = found;
  const parts = {
    year: Number(year),
    month: Number(month),
    day: Number(day),
    hour: Number(hour),
    minute: Number(minute),
    second: Number(second),
    utcDay: `${year}-${month}-${day}`,
    utcClock: `${hour}:${minute}:${second}`,
  };
  // "2026-13-41T25:61:61Z" has the shape of a time and is none.
  const inRange =
    parts.month >= 1 &&
    parts.month <= 12 &&
    parts.day >= 1 &&
    parts.day <= 31 &&
    parts.hour <= 23 &&
    parts.minute <= 59 &&
    parts.second <= 59;
  return inRange ? parts : null;
}

/**
 * The exact UTC value of a time, as the pages wrote every time before this
 * file: "2026-12-01T17:03:11.482913Z" is "2026-12-01 17:03:11 UTC". It is
 * worked out from the text alone. Undefined for a text that is no time.
 */
export function utcTitle(value: string): string | undefined {
  const parts = partsOf(value);
  return parts === null ? undefined : `${parts.utcDay} ${parts.utcClock} UTC`;
}

/**
 * A time in words, in the reader's zone: "Dec 1, 2026, 9:03:11 AM PST", or
 * "Dec 1, 2026, 9:03 AM PST" without its seconds. A text that is not a
 * time written as ISO 8601 in UTC is returned as it is.
 *
 * The zone is the browser's, read each time a time is written and not when
 * this file is loaded: the formatter is made here, with no zone named, and
 * is not kept. The text is built from the parts `Intl` gives and every
 * space of it is written here, so that it holds a plain space also where
 * `Intl` would write a narrow one before AM and PM.
 */
export function timeInWords(value: string, seconds: boolean): string {
  const parts = partsOf(value);
  if (parts === null) {
    return value;
  }
  const moment = new Date(
    Date.UTC(
      parts.year,
      parts.month - 1,
      parts.day,
      parts.hour,
      parts.minute,
      parts.second,
    ),
  );
  const given = new Map<string, string>();
  for (const part of new Intl.DateTimeFormat("en-US", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h12",
    timeZoneName: "short",
  }).formatToParts(moment)) {
    given.set(part.type, part.value);
  }
  const part = (type: string) => given.get(type) ?? "";
  // The reader's day, written as every day is written.
  const day = dayInWords(`${part("year")}-${part("month")}-${part("day")}`);
  const clock = seconds
    ? `${part("hour")}:${part("minute")}:${part("second")}`
    : `${part("hour")}:${part("minute")}`;
  return `${day}, ${clock} ${part("dayPeriod")} ${part("timeZoneName")}`;
}

/**
 * A time the server sent, in words, in a `time` element whose `datetime`
 * is the value sent and whose `title` is the UTC value. A text that is no
 * time is shown as it is, as text, in no element.
 */
export function Time({
  value,
  seconds = false,
}: {
  value: string;
  /** Whether the seconds are written: where many times share a minute and
   * their order matters. */
  seconds?: boolean;
}) {
  const title = utcTitle(value);
  if (title === undefined) {
    return <>{value}</>;
  }
  return (
    <time dateTime={value} title={title}>
      {timeInWords(value, seconds)}
    </time>
  );
}

/**
 * The reader's own day (docs/specs/v2-vendor-records.md): the day of the
 * browser's clock in the browser's zone, written with four digits of the
 * year, two of the month and two of the day, as a day the server sends is
 * written. It is read from the parts the formatter gives, as `timeInWords`
 * reads the day of a time, and the zone is the browser's each time it is
 * asked.
 *
 * It is how the reader's day reaches a page, through `today()` of
 * `web/src/today.ts`: no page and no other file reads a clock.
 */
export function readersDay(): string {
  const given = new Map<string, string>();
  for (const part of new Intl.DateTimeFormat("en-US", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date())) {
    given.set(part.type, part.value);
  }
  const part = (type: string) => given.get(type) ?? "";
  return `${part("year").padStart(4, "0")}-${part("month")}-${part("day")}`;
}
