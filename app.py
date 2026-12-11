from flask import Flask, render_template, request, jsonify, send_file
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from io import BytesIO
from xml.sax.saxutils import escape
import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)

app = Flask(__name__)


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():
    return render_template("index.html")


# ==========================================
# WEBSITE ACCESSIBILITY SCANNER
# ==========================================

@app.route("/scan", methods=["POST"])
def scan():

    data = request.get_json(silent=True) or {}
    url = data.get("url", "").strip()

    if not url:
        return jsonify({
            "error": "Please enter a website URL."
        }), 400

    if not urlparse(url).scheme:
        url = "https://" + url

    parsed = urlparse(url)

    if (
        parsed.scheme not in ["http", "https"]
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        return jsonify({
            "error": "Please enter a valid website URL."
        }), 400

    try:

        response = requests.get(
            url,
            timeout=10,
            headers={
                "User-Agent": "AccessCheck/1.0"
            },
            allow_redirects=True
        )

        response.raise_for_status()

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        issues = []

        def add_issue(name, severity, recommendation, wcag):

            issues.append({
                "issue": name,
                "severity": severity,
                "recommendation": recommendation,
                "wcag": wcag
            })

        # --------------------------------------
        # 1. CHECK PAGE TITLE
        # WCAG 2.4.2
        # --------------------------------------

        if not soup.title or not soup.title.get_text(strip=True):

            add_issue(
                "Missing page title",
                "High",
                "Add a descriptive title inside the HTML title tag.",
                "WCAG 2.4.2 - Page Titled"
            )

        # --------------------------------------
        # 2. CHECK IMAGE ALT TEXT
        # WCAG 1.1.1
        # --------------------------------------

        for img in soup.find_all("img"):

            if not img.has_attr("alt"):

                add_issue(
                    "Image missing ALT text",
                    "Medium",
                    "Add descriptive alt text to explain the image. Use alt='' for decorative images.",
                    "WCAG 1.1.1 - Non-text Content"
                )

        # --------------------------------------
        # 3. CHECK FORM LABELS
        # WCAG 1.3.1 / 4.1.2
        # --------------------------------------

        for field in soup.find_all([
            "input",
            "select",
            "textarea"
        ]):

            if field.get("type") in [
                "hidden",
                "submit",
                "button",
                "reset"
            ]:
                continue

            field_id = field.get("id")

            has_label = False

            if field_id:

                has_label = bool(
                    soup.find(
                        "label",
                        attrs={"for": field_id}
                    )
                )

            if (
                not has_label
                and not field.get("aria-label")
                and not field.get("aria-labelledby")
                and not field.find_parent("label")
            ):

                add_issue(
                    "Form field missing accessible label",
                    "High",
                    "Connect a descriptive label to the form field using the label element or ARIA attributes.",
                    "WCAG 1.3.1 / 4.1.2 - Labels and Names"
                )

        # --------------------------------------
        # 4. CHECK EMPTY LINKS
        # WCAG 2.4.4
        # --------------------------------------

        for link in soup.find_all("a"):

            if (
                not link.get_text(strip=True)
                and not link.find("img", alt=True)
                and not link.get("aria-label")
                and not link.get("aria-labelledby")
            ):

                add_issue(
                    "Link has no accessible name",
                    "Medium",
                    "Add meaningful link text or an accessible label.",
                    "WCAG 2.4.4 - Link Purpose"
                )

        # --------------------------------------
        # 5. CHECK DOCUMENT LANGUAGE
        # WCAG 3.1.1
        # --------------------------------------

        html_tag = soup.find("html")

        if not html_tag or not html_tag.get("lang"):

            add_issue(
                "Missing page language",
                "Medium",
                "Add a language attribute such as lang='en' to the HTML element.",
                "WCAG 3.1.1 - Language of Page"
            )

        # --------------------------------------
        # 6. CHECK HEADING STRUCTURE
        # WCAG 1.3.1
        # --------------------------------------

        if not soup.find([
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6"
        ]):

            add_issue(
                "No headings found",
                "Medium",
                "Use semantic headings to organise page content.",
                "WCAG 1.3.1 - Info and Relationships"
            )

        # --------------------------------------
        # 7. CHECK BUTTON ACCESSIBLE NAME
        # WCAG 4.1.2
        # --------------------------------------

        for button in soup.find_all("button"):

            if (
                not button.get_text(strip=True)
                and not button.get("aria-label")
                and not button.get("aria-labelledby")
            ):

                add_issue(
                    "Button has no accessible name",
                    "High",
                    "Add descriptive button text or an accessible label.",
                    "WCAG 4.1.2 - Name, Role, Value"
                )

        # --------------------------------------
        # CALCULATE ACCESSIBILITY SCORE
        # --------------------------------------

        total_checks = 7

        score = max(
            0,
            100 - (len(issues) * 10)
        )

        return jsonify({

            "website": response.url,

            "issues": issues,

            "total_issues": len(issues),

            "score": score,

            "checks": total_checks

        })

    except requests.RequestException:

        return jsonify({
            "error": "Unable to access this website. Check the URL and try again."
        }), 400


# ==========================================
# PDF REPORT GENERATOR
# ==========================================

@app.route("/download-report", methods=["POST"])
def download_report():

    data = request.get_json(silent=True) or {}

    website = str(
        data.get("website", "Not provided")
    )[:2048]

    try:

        score = max(
            0,
            min(100, int(data.get("score", 0)))
        )

        checks = max(
            0,
            min(100, int(data.get("checks", 0)))
        )

    except (ValueError, TypeError):

        return jsonify({
            "error": "Invalid report statistics."
        }), 400

    issues = data.get("issues", [])

    if not isinstance(issues, list):

        return jsonify({
            "error": "Invalid issue data."
        }), 400

    # CREATE PDF IN MEMORY

    pdf_buffer = BytesIO()

    document = SimpleDocTemplate(
        pdf_buffer,
        pagesize=letter,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=25,
        textColor=colors.HexColor("#2563eb"),
        alignment=TA_CENTER,
        spaceAfter=12
    )

    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        textColor=colors.HexColor("#172554"),
        spaceBefore=15,
        spaceAfter=10
    )

    normal_style = styles["BodyText"]

    story = []

    # REPORT TITLE

    story.append(
        Paragraph("AccessCheck", title_style)
    )

    story.append(
        Paragraph(
            "Website Accessibility Audit Report",
            ParagraphStyle(
                "Subtitle",
                parent=normal_style,
                alignment=TA_CENTER,
                fontSize=12
            )
        )
    )

    story.append(Spacer(1, 25))

    # WEBSITE INFORMATION

    story.append(
        Paragraph(
            "Website Information",
            heading_style
        )
    )

    story.append(
        Paragraph(
            "<b>Website URL:</b> " + escape(website),
            normal_style
        )
    )

    story.append(Spacer(1, 15))

    # ACCESSIBILITY SUMMARY

    story.append(
        Paragraph(
            "Accessibility Summary",
            heading_style
        )
    )

    summary_data = [

        [
            "Accessibility Score",
            "Issues Found",
            "Checks Performed"
        ],

        [
            f"{score}/100",
            str(len(issues)),
            str(checks)
        ]

    ]

    summary_table = Table(
        summary_data,
        colWidths=[170, 150, 150]
    )

    summary_table.setStyle(
        TableStyle([

            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor("#172554")
            ),

            (
                "TEXTCOLOR",
                (0, 0),
                (-1, 0),
                colors.white
            ),

            (
                "BACKGROUND",
                (0, 1),
                (-1, 1),
                colors.HexColor("#eff6ff")
            ),

            (
                "TEXTCOLOR",
                (0, 1),
                (-1, 1),
                colors.HexColor("#1e40af")
            ),

            (
                "ALIGN",
                (0, 0),
                (-1, -1),
                "CENTER"
            ),

            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),

            (
                "FONTNAME",
                (0, 1),
                (-1, 1),
                "Helvetica-Bold"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                11
            ),

            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                12
            ),

            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                12
            ),

            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.lightgrey
            )

        ])
    )

    story.append(summary_table)

    story.append(Spacer(1, 20))

    # DETECTED ISSUES

    story.append(
        Paragraph(
            "Detected Issues &amp; Recommendations",
            heading_style
        )
    )

    if not issues:

        story.append(
            Paragraph(
                "No issues were detected by the selected automated checks.",
                normal_style
            )
        )

    else:

        for index, item in enumerate(issues, start=1):

            if not isinstance(item, dict):
                continue

            issue_name = escape(
                str(item.get("issue", "Unnamed issue"))
            )

            severity = escape(
                str(item.get("severity", "Medium"))
            )

            recommendation = escape(
                str(item.get(
                    "recommendation",
                    "No recommendation provided."
                ))
            )

            wcag = escape(
                str(item.get(
                    "wcag",
                    "WCAG reference not provided"
                ))
            )

            story.append(
                Paragraph(
                    f"<b>{index}. {issue_name}</b>",
                    normal_style
                )
            )

            story.append(
                Paragraph(
                    f"<b>Severity:</b> {severity}",
                    normal_style
                )
            )

            story.append(
                Paragraph(
                    f"<b>WCAG Guideline:</b> {wcag}",
                    normal_style
                )
            )

            story.append(
                Paragraph(
                    f"<b>Recommendation:</b> {recommendation}",
                    normal_style
                )
            )

            story.append(Spacer(1, 14))

    # DISCLAIMER

    story.append(Spacer(1, 20))

    story.append(
        Paragraph(
            "<b>Disclaimer:</b> This report is generated using "
            "selected automated accessibility checks. It is not "
            "a complete WCAG compliance assessment. Manual "
            "accessibility testing is also required.",
            ParagraphStyle(
                "Disclaimer",
                parent=normal_style,
                fontSize=9,
                textColor=colors.grey
            )
        )
    )

    # BUILD PDF

    document.build(story)

    pdf_buffer.seek(0)

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name="AccessCheck_Report.pdf",
        mimetype="application/pdf"
    )


# ==========================================
# RUN FLASK APPLICATION
# ==========================================

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
