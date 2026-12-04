import http from "k6/http";
import { check } from "k6";
import { maxResponseTimeMs } from "./lib/limits.js";
import { intervalInDays } from "./lib/dump.js";

export const options = {
    thresholds: { checks: ['rate==1'] },
};

export default function () {
    const defaultRes = http.get(`http://test-backend:8000/api/tree/?interval_in_days=${intervalInDays}`);
    check(defaultRes, {
        'status is 200': (r) => r.status === 200,
        'response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'has trees': (r) => r.json('#') > 0,
    });

    const broonieRes = http.get(`http://test-backend:8000/api/tree/?interval_in_days=${intervalInDays}&origin=broonie`);
    check(broonieRes, {
        'status is 200': (r) => r.status === 200,
        'response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'has trees': (r) => r.json('#') > 0,
    });
}
