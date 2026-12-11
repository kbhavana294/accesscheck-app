async function scanWebsite() {

    const url = document.getElementById("websiteURL").value.trim();

    const status = document.getElementById("status");

    const button = document.getElementById("scanButton");

    const results = document.getElementById("results");


    // CHECK EMPTY URL
    if (!url) {
        status.textContent = "Please enter a website URL.";
        return;
    }


    // SHOW LOADING STATUS
    button.disabled = true;

    button.textContent = "Scanning...";

    status.textContent = "Scanning website. Please wait...";

    results.hidden = true;


    try {

        // SEND URL TO FLASK BACKEND
        const response = await fetch("/scan", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                url: url
            })

        });


        const data = await response.json();
        window.lastScanData = data;


        // CHECK SERVER RESPONSE
        if (!response.ok) {

            throw new Error(
                data.error || "Website scanning failed."
            );

        }


        // GET ACCESSIBILITY SCORE
        const score = Math.max(
            0,
            Math.min(100, Number(data.score) || 0)
        );


        // UPDATE CIRCULAR SCORE
        document.getElementById("score").textContent =
            score + "/100";


        const ring = document.getElementById("scoreRing");

        const degrees = score * 3.6;


        ring.style.background = `conic-gradient(
            #16a34a ${degrees}deg,
            #e5e7eb ${degrees}deg
        )`;


        ring.setAttribute("role", "img");

        ring.setAttribute(
            "aria-label",
            `Accessibility score: ${score} out of 100`
        );


        // UPDATE DASHBOARD COUNTERS
        document.getElementById("issueCount").textContent =
            data.total_issues;

        document.getElementById("checkCount").textContent =
            data.checks;


        // DISPLAY DETECTED ISSUES
        const issueList = document.getElementById("issueList");

        issueList.replaceChildren();


        if (data.issues.length === 0) {

            const message = document.createElement("p");

            message.textContent =
                "No issues were detected by these selected checks.";

            issueList.appendChild(message);

        }


        // CREATE ISSUE CARDS
        data.issues.forEach(item => {

            const box = document.createElement("div");

            box.className = "issue";


            // ISSUE TITLE
            const title = document.createElement("h4");

            title.textContent = item.issue;


            // SEVERITY BADGE
            const severity = document.createElement("span");

            const severityLevel =
                ["high", "medium", "low"].includes(
                    String(item.severity).toLowerCase()
                )
                ? String(item.severity).toLowerCase()
                : "medium";

            severity.textContent = severityLevel.toUpperCase();

            severity.className =
                "severity-badge severity-" + severityLevel;


            // RECOMMENDATION
            const recommendation = document.createElement("p");

            recommendation.textContent =
                "Recommendation: " + item.recommendation;


            // ADD ELEMENTS TO ISSUE CARD
            box.appendChild(title);

            box.appendChild(severity);

            box.appendChild(recommendation);


            issueList.appendChild(box);

        });


        // SHOW REPORT
        results.hidden = false;

        status.textContent =
            "Scan completed successfully!";


    } catch (error) {

        // DISPLAY ERROR
        status.textContent = error.message;

    } finally {

        // RESTORE BUTTON
        button.disabled = false;

        button.textContent = "Scan Website";

    }

}
async function downloadReport() {

    const button = document.getElementById("downloadPDF");

    button.disabled = true;
    button.textContent = "Generating PDF...";

    try {

        const reportData = {
            website: window.lastScanData.website,
            score: window.lastScanData.score,
            total_issues: window.lastScanData.total_issues,
            checks: window.lastScanData.checks,
            issues: window.lastScanData.issues
        };

        const response = await fetch("/download-report", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(reportData)
        });

        if (!response.ok) {
            throw new Error("Could not generate PDF report.");
        }

        const blob = await response.blob();

        const downloadURL = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = downloadURL;
        link.download = "AccessCheck_Report.pdf";

        document.body.appendChild(link);
        link.click();
        link.remove();

        URL.revokeObjectURL(downloadURL);

    } catch (error) {

        alert(error.message);

    } finally {

        button.disabled = false;
        button.textContent = "📄 Download PDF Report";

    }
}