import http from "k6/http";
import { check } from "k6";
import { maxResponseTimeMs } from "./lib/limits.js";

export const options = {
    thresholds: { checks: ['rate==1'] },
};


/*
* This test simulates user behavior for the Build and Test Details pages.
* It fetches the latest commit for the mainline/master tree, then retrieves
* details for a random build and boot associated with that tree.
*
* Along with the BuildDetails and TestDetails pages, this test also
* covers the TreeDetailsBuilds and TreeDetailsBoots endpoints.
*/
export default function () {
    const treeName = 'mainline';
    const gitBranch = 'master';
    
    const treeLatestRes = http.get(`http://test-backend:8000/api/tree/${treeName}/${gitBranch}`);
    check(treeLatestRes, {
        'tree status is 200': (r) => r.status === 200,
        'has body': (r) => r.body && r.body.length > 0,
    });

    const mainlineData = JSON.parse(treeLatestRes.body);
    if (!check(mainlineData, { 'mainline latest has commit hash': (d) => !!(d && d.git_commit_hash) })) {
        return;
    }

    const commitHash = mainlineData["git_commit_hash"];
    const origin = mainlineData["origin"];

    // Build Details
    const buildsRes = http.get(`http://test-backend:8000/api/tree/${treeName}/${gitBranch}/${commitHash}/builds?origin=${origin}`);
    check(buildsRes, {
        'builds status is 200': (r) => r.status === 200,
        'builds response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'builds has body': (r) => r.body && r.body.length > 0,
    });

    const buildsData = JSON.parse(buildsRes.body);
    let buildId;
    if (buildsData["builds"] && buildsData["builds"].length > 0) {
        const randomIndex = Math.floor(Math.random() * buildsData["builds"].length);
        const selectedBuild = buildsData["builds"][randomIndex];
        buildId = selectedBuild.id;
    }

    const buildDetailsRes = http.get(`http://test-backend:8000/api/build/${buildId}`);
    check(buildDetailsRes, {
        'build details status is 200': (r) => r.status === 200,
        'build details response time within limit': (r) => r.timings.duration < maxResponseTimeMs
    });

    // Boot Details
    const bootsRes = http.get(`http://test-backend:8000/api/tree/${treeName}/${gitBranch}/${commitHash}/boots?origin=${origin}`);
    check(bootsRes, {
        'boots status is 200': (r) => r.status === 200,
        'boots response time within limit': (r) => r.timings.duration < maxResponseTimeMs,
        'boots has body': (r) => r.body && r.body.length > 0,
    });

    const bootsData = JSON.parse(bootsRes.body);
    let bootId;
    if (bootsData["boots"] && bootsData["boots"].length > 0) {
        const randomIndex = Math.floor(Math.random() * bootsData["boots"].length);
        const selectedBoot = bootsData["boots"][randomIndex];
        bootId = selectedBoot.id;
    }

    const bootDetailsRes = http.get(`http://test-backend:8000/api/test/${bootId}`);
    check(bootDetailsRes, {
        'boot details status is 200': (r) => r.status === 200,
        'boot details response time within limit': (r) => r.timings.duration < maxResponseTimeMs
    });
}
