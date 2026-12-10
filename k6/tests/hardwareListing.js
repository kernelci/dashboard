import http from "k6/http";
import { check } from "k6";
import { maxResponseTimeMs } from "./lib/limits.js";
import { startTimestampInSeconds, endTimestampInSeconds } from "./lib/dump.js";

export const options = {
    iterations: 100,
    thresholds: { checks: ['rate==1'] },
};

export default function () {
    const defaultRes = http.get("http://test-backend:8000/api/hardware/?" +
        `startTimestampInSeconds=${startTimestampInSeconds}&` +
        `endTimestampInSeconds=${endTimestampInSeconds}&` +
        "origin=maestro");

    check(defaultRes, {
        'status is 200': (r) => r.status === 200,
        'response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'has hardware': (r) => r.json('hardware.#') > 0,
    });
}
