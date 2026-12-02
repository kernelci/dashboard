import http from "k6/http";
import { check } from "k6";
import { maxResponseTimeMs } from "./lib/limits.js";

export const options = {
    thresholds: { checks: ['rate==1'] },
};

/*
* This test simulates user behavior for the Tree Details page.
* It fetches the most recent commit from both mainline and next branches,
* then retrieves their details.
*
* This assures that the TreeDetails pages exist, and we also cover
* the TreeLatest endpoint with it.
*/
export default function () {
    // Get the most recent commit from mainline so that we can fetch its details
    const mainlineLatestRes = http.get('http://test-backend:8000/api/tree/mainline/master');
    check(mainlineLatestRes, {
        'mainline latest status is 200': (r) => r.status === 200,
        'mainline latest response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'mainline latest has body': (r) => r.body && r.body.length > 0,
    });
    
    const mainlineLatestData = JSON.parse(mainlineLatestRes.body);
    if (check(mainlineLatestData, { 'mainline latest has api_url': (d) => !!(d && d.api_url) })) {
        const mainlineDetailsRes = http.get(`http://test-backend:8000${mainlineLatestData.api_url}`);
        check(mainlineDetailsRes, {
            'mainline details status is 200': (r) => r.status === 200,
            'mainline details response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
            'mainline details has body': (r) => r.body && r.body.length > 0,
        });
    }

    // Get the most recent commit from next so that we can fetch its details
    const nextLatestRes = http.get('http://test-backend:8000/api/tree/next/master');
    check(nextLatestRes, {
        'next latest status is 200': (r) => r.status === 200,
        'next latest response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'next latest has body': (r) => r.body && r.body.length > 0,
    });

    const nextLatestData = JSON.parse(nextLatestRes.body);
    if (check(nextLatestData, { 'next latest has api_url': (d) => !!(d && d.api_url) })) {
        const treeDetailsRes = http.get(`http://test-backend:8000${nextLatestData.api_url}`);
        check(treeDetailsRes, {
            'next details status is 200': (r) => r.status === 200,
            'next details response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
            'next details has body': (r) => r.body && r.body.length > 0,
        });
    }

}
