import http from "k6/http";
import { check } from "k6";
import { maxResponseTimeMs } from "./lib/limits.js";
import { startTimestampInSeconds, endTimestampInSeconds } from "./lib/dump.js";

export const options = {
    thresholds: { checks: ['rate==1'] },
};

/*
* Retrieves the issue details for a random issue on the issue listing page.
*/
export default function () {
    const issueListingRes = http.get(
        "http://test-backend:8000/api/issue/?startTimestampInSeconds=" + startTimestampInSeconds +
        "&endTimestampInSeconds=" + endTimestampInSeconds +
        "&filter_issue.culprit=code&filter_issue.options=hasIncident"
    );
    check(issueListingRes, {
        'issue listing status is 200': (r) => r.status === 200,
        'issue listing has body': (r) => r.body && r.body.length > 0,
    });

    const issueData = JSON.parse(issueListingRes.body);
    if (!check(issueData, { 'issue listing has issues': (d) => !!(d && d.issues && d.issues.length > 0) })) {
        return;
    }

    const randomIndex = Math.floor(Math.random() * issueData["issues"].length);
    const selectedIssue = issueData["issues"][randomIndex];

    const issueId = selectedIssue.id;
    const issueVersion = selectedIssue.version;

    const issueDetailsRes = http.get(
        `http://test-backend:8000/api/issue/${issueId}?version=${issueVersion}`
    );
    check(issueDetailsRes, {
        'issue details status is 200': (r) => r.status === 200,
        'issue details response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'issue details has body': (r) => r.body && r.body.length > 0,
    });
}
