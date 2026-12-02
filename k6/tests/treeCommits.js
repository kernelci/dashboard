import http from "k6/http";
import { check } from "k6";
import { maxResponseTimeMs } from "./lib/limits.js";

export const options = {
    thresholds: { checks: ['rate==1'] },
};

/*
* Retrieves the latest commit for the next/master tree, then fetches
* the commits associated with that tree.
*/
export default function () {
    const nextLatestRes = http.get('http://test-backend:8000/api/tree/next/master');
    check(nextLatestRes, {
        'next latest status is 200': (r) => r.status === 200,
        'next latest has body': (r) => r.body && r.body.length > 0,
    });
    
    const nextLatestData = JSON.parse(nextLatestRes.body);
    if (!check(nextLatestData, { 'next latest has commit hash': (d) => !!(d && d.git_commit_hash) })) {
        return;
    }

    const nextCommitsRes = http.get(
        `http://test-backend:8000/api/tree/next/master/${nextLatestData.git_commit_hash}/commits?origin=${nextLatestData.origin}`
    );
    check(nextCommitsRes, {
        'next details status is 200': (r) => r.status === 200,
        'next details response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
    });
}
