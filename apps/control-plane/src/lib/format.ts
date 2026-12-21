const plural = new Intl.PluralRules("en");
export function countRequests(n: number) {
  return (
    new Intl.NumberFormat("en").format(n) +
    (plural.select(n) === "one" ? " request" : " requests")
  );
}
export function timestamp(time: number, now: number, locale = "en") {
  const day = 86400000;
  const age = Math.max(0, now - time);
  if (age < 60000) return "Just now";
  if (age < 3600000)
    return new Intl.RelativeTimeFormat(locale).format(
      -Math.floor(age / 60000),
      "minute",
    );
  const options: Intl.DateTimeFormatOptions =
    age < 7 * day
      ? { weekday: "short", hour: "numeric", minute: "2-digit" }
      : { dateStyle: "medium" };
  return new Intl.DateTimeFormat(locale, options).format(time);
}
