"use client";

import { useEffect, useState } from "react";

const DATE_TIME: Intl.DateTimeFormatOptions = {
  day: "numeric",
  month: "short",
  hour: "numeric",
  minute: "2-digit",
};
const WITH_SECONDS: Intl.DateTimeFormatOptions = { ...DATE_TIME, second: "2-digit" };
const DATE_ONLY: Intl.DateTimeFormatOptions = { day: "numeric", month: "short", year: "numeric" };

/** Shows a time in the visitor's own time zone (the server does not know it). */
export function LocalTime({
  iso,
  format = "datetime",
}: {
  iso: string;
  format?: "datetime" | "seconds" | "date";
}) {
  const [text, setText] = useState<string | null>(null);
  useEffect(() => {
    const options =
      format === "seconds" ? WITH_SECONDS : format === "date" ? DATE_ONLY : DATE_TIME;
    setText(new Intl.DateTimeFormat(undefined, options).format(new Date(iso)));
  }, [iso, format]);
  return (
    <time dateTime={iso} className="tabular-nums">
      {text ?? "\u00a0"}
    </time>
  );
}
