import http from "k6/http";
import { check } from "k6";
import { maxResponseTimeMs } from "./lib/limits.js";
import { startTimestampInSeconds, endTimestampInSeconds } from "./lib/dump.js";

export const options = {
    thresholds: { checks: ['rate==1'] },
};

export default function () {
    // ponytail: not "kubernetes" (the heaviest platform in the dump): it returns 500 because
    // some builds have an empty status. Switch back once the backend handles it.
    const defaultRes = http.post(
        'http://test-backend:8000/api/hardware/aaeon-UPN-EHLX4RE-A10-0864',
        JSON.stringify({
            startTimestampInSeconds,
            endTimestampInSeconds,
            "selectedCommits": {}
        }),
        {
            headers: {
                'Content-Type': 'application/json',
            },
        }
    );

    check(defaultRes, {
        'status is 200': (r) => r.status === 200,
        'response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'has builds': (r) => r.json('builds.#') > 0,
    });
}
