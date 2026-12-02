import http from "k6/http";
import { check } from "k6";
import { intervalInDays } from "./lib/dump.js";

export const options = {
    thresholds: { checks: ['rate==1'] },
};

export default function () {
    const defaultRes = http.get(`http://test-backend:8000/api/tree?interval_in_days=${intervalInDays}`);
    check(defaultRes, {
        'status is 200': (r) => r.status === 200,
        'response time < 500ms': (r) => r.timings.duration < 500,
    });

    const broonieRes = http.get(`http://test-backend:8000/api/tree?interval_in_days=${intervalInDays}&origin=broonie`);
    check(broonieRes, {
        'status is 200': (r) => r.status === 200,
        'response time < 500ms': (r) => r.timings.duration < 500,
    });
}
