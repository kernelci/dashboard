/*
* Time window covered by k6/data/dump.sql (checkouts from 2026-10-03 to 2026-10-19).
*
* Listing endpoints default to a window relative to "now", which is empty
* for a static dump, so the tests must ask for the dump window explicitly.
* Update these values when the dump is replaced.
*/
const DAY_IN_SECONDS = 24 * 60 * 60;

export const endTimestampInSeconds = Math.floor(Date.parse('2026-10-19T19:30:00Z') / 1000);
export const startTimestampInSeconds = endTimestampInSeconds - 5 * DAY_IN_SECONDS;

// For endpoints that only take interval_in_days (counted back from now).
export const intervalInDays = Math.ceil(
    (Date.now() / 1000 - endTimestampInSeconds) / DAY_IN_SECONDS
) + 5;
