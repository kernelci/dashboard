import http from "k6/http";
import { check } from "k6";
import { maxResponseTimeMs } from "./lib/limits.js";
import { startTimestampInSeconds, endTimestampInSeconds } from "./lib/dump.js";

const window = `startTimestampInSeconds=${startTimestampInSeconds}&endTimestampInSeconds=${endTimestampInSeconds}`;

export const options = {
    thresholds: { checks: ['rate==1'] },
};

export default function () {
    // The default frontend page already has some filters
    const defaultRes = http.get(`http://test-backend:8000/api/issue/?${window}&filter_issue.culprit=code&filter_issue.options=hasIncident`);
    check(defaultRes, {
        'filtered listing status is 200': (r) => r.status === 200,
        'filtered listing response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'filtered listing has issues': (r) => r.json('issues.#') > 0,
    });

    const cleanRes = http.get(`http://test-backend:8000/api/issue/?${window}`);
    check(cleanRes, {
        'clean listing status is 200': (r) => r.status === 200,
        'clean listing response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'clean listing has issues': (r) => r.json('issues.#') > 0,
    });
}
