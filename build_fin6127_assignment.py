from pathlib import Path
import math

import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


DATA = Path(r"C:/Users/86151/Desktop/6127/FIN6127 Week 1 Data.csv")
OUTPUT = Path(r"C:/Users/86151/Desktop/6127/FIN6127 Week 1 Assignment - Completed.docx")
FONT = "Times New Roman"


def fit_logit(frame, outcome, predictors):
    sample = frame[[outcome] + predictors].dropna()
    x = np.column_stack(
        [np.ones(len(sample))] + [sample[p].to_numpy(float) for p in predictors]
    )
    y = sample[outcome].to_numpy(float)
    beta = np.zeros(x.shape[1])

    for _ in range(100):
        p = 1 / (1 + np.exp(-np.clip(x @ beta, -35, 35)))
        weights = p * (1 - p)
        hessian = x.T @((weights[:, None]) * x) + np.eye(len(beta)) * 1e-12
        beta -= np.linalg.solve(hessian, x.T @ (p - y))

    p = 1 / (1 + np.exp(-np.clip(x @ beta, -35, 35)))
    weights = p * (1 - p)
    hessian = x.T @ ((weights[:, None]) * x)
    errors = np.sqrt(np.diag(np.linalg.inv(hessian)))
    ames = np.mean(weights[:, None] * beta[None, :], axis=0)

    loglik = np.sum(
        y * np.log(p + 1e-15) + (1 - y) * np.log(1 - p + 1e-15)
    )
    base_rate = y.mean()
    null_loglik = len(y) * (
        base_rate * np.log(base_rate + 1e-15)
        + (1 - base_rate) * np.log(1 - base_rate + 1e-15)
    )
    return {
        "n": len(sample),
        "coefficients": dict(zip(predictors, beta[1:])),
        "errors": dict(zip(predictors, errors[1:])),
        "ames": dict(zip(predictors, ames[1:])),
        "pseudo_r2": 1 - loglik / null_loglik,
    }


def normal_sf(value):
    return 0.5 * math.erfc(abs(value) / math.sqrt(2))


def set_document_style(document):
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.60)
    section.left_margin = Inches(0.70)
    section.right_margin = Inches(0.70)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(12)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.0

    for style_name in ["Title", "Heading 1"]:
        style = styles[style_name]
        style.font.name = FONT
        style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        style.font.color.rgb = RGBColor(0, 0, 0)

    document.styles["Title"].font.size = Pt(18)
    document.styles["Title"].paragraph_format.space_after = Pt(4)
    document.styles["Heading 1"].font.size = Pt(12)
    document.styles["Heading 1"].font.bold = True
    document.styles["Heading 1"].paragraph_format.space_before = Pt(5)
    document.styles["Heading 1"].paragraph_format.space_after = Pt(2)


def add_paragraph(document, text, style=None, alignment=None):
    paragraph = document.add_paragraph(text, style=style)
    paragraph.paragraph_format.line_spacing = 1.0
    if alignment is not None:
        paragraph.alignment = alignment
    return paragraph


def set_cell_text(cell, text, bold=False, align="left", size=9.5):
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = {
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
    }[align]
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.space_before = Pt(0)
    run = paragraph.add_run(text)
    run.font.name = FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    run.font.size = Pt(size)
    run.bold = bold
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def set_cell_margins(table, margin=0.045):
    tbl_pr = table._tbl.tblPr
    margins = OxmlElement("w:tblCellMar")
    for side in ["top", "left", "bottom", "right"]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(int(margin * 1440)))
        node.set(qn("w:type"), "dxa")
        margins.append(node)
    tbl_pr.append(margins)


def set_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ["top", "left", "bottom", "right", "insideH", "insideV"]:
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:color"), "D9D9D9")
        borders.append(element)
    tbl_pr.append(borders)


def shade_cell(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def make_table(document, rows, widths, font_size=9.5):
    table = document.add_table(rows=len(rows), cols=len(rows[0]))
    table.autofit = False
    set_borders(table)
    set_cell_margins(table)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            align = "left" if c == 0 else "right"
            if r == 0:
                align = "left" if c == 0 else "center"
                set_cell_text(table.cell(r, c), value, bold=True, align=align, size=font_size)
                shade_cell(table.cell(r, c), "1F4E79")
                table.cell(r, c).paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
            else:
                set_cell_text(table.cell(r, c), value, align=align, size=font_size)
                if r % 2 == 0:
                    shade_cell(table.cell(r, c), "F3F6F8")
            table.cell(r, c).width = Inches(widths[c])
    return table


def significance(coefficient, error):
    p_value = 2 * normal_sf(coefficient / error)
    if p_value < 0.01:
        return "***"
    if p_value < 0.05:
        return "**"
    if p_value < 0.10:
        return "*"
    return ""


def main():
    data = pd.read_csv(DATA, encoding="gbk")
    approved = data.loc[data["deal"].eq(1)].copy()
    default_sample = approved.loc[approved["default"].notna()].copy()

    labels = {
        "age": ("Age (years)", data["age"]),
        "gender": ("Female", data["gender"].astype(float)),
        "instalments_amount": ("Loan amount (RMB 000)", data["instalments_amount"] / 1000),
        "nominalrates": ("Interest rate (%)", data["nominalrates"] * 100),
        "creditlevelasbuyer": ("Buyer credit score", data["creditlevelasbuyer"]),
        "tencentscore": ("Tencent risk score", data["tencentscore"]),
        "gaodescore": ("Gaode risk score", data["gaodescore"]),
        "highcontact": ("Frequent contact", data["highcontact"].astype(float)),
        "deal": ("Approval", data["deal"].astype(float)),
        "default": ("Delinquency", default_sample["default"].astype(float)),
    }

    summary_rows = [["Variable", "N", "Mean", "SD", "P25", "Median", "P75"]]
    for variable, (label, values) in labels.items():
        sample = values.dropna()
        summary_rows.append(
            [
                label,
                f"{len(sample):,.0f}",
                f"{sample.mean():,.3f}",
                f"{sample.std():,.3f}",
                f"{sample.quantile(.25):,.3f}",
                f"{sample.median():,.3f}",
                f"{sample.quantile(.75):,.3f}",
            ]
        )

    default_scores = fit_logit(default_sample, "default", ["creditlevelasbuyer", "tencentscore", "gaodescore"])
    approval_scores = fit_logit(data, "deal", ["creditlevelasbuyer", "tencentscore", "gaodescore"])
    approval_contact = fit_logit(data, "deal", ["highcontact"])

    regression_rows = [
        ["Predictor", "Coefficient", "Std. error", "Average marginal effect", "N", "Pseudo R²"],
    ]
    regressions = [
        ("Panel A: delinquency", default_scores, [("Buyer credit score (100 points)", "creditlevelasbuyer", 100), ("Tencent risk score (10 points)", "tencentscore", 10), ("Gaode risk score (0.10)", "gaodescore", 0.10)]),
        ("Panel B: approval", approval_scores, [("Buyer credit score (100 points)", "creditlevelasbuyer", 100), ("Tencent risk score (10 points)", "tencentscore", 10), ("Gaode risk score (0.10)", "gaodescore", 0.10)]),
        ("Panel C: approval", approval_contact, [("Frequent-contact dummy", "highcontact", 1)]),
    ]
    for panel_title, result, predictors in regressions:
        regression_rows.append([panel_title, "", "", "", f"{result['n']:,}", f"{result['pseudo_r2']:.4f}"])
        for label, variable, unit in predictors:
            coefficient = result["coefficients"][variable]
            error = result["errors"][variable]
            regression_rows.append(
                [
                    label,
                    f"{coefficient:.4f}{significance(coefficient, error)}",
                    f"({error:.4f})",
                    f"{result['ames'][variable] * unit:+.4f}",
                    "",
                    "",
                ]
            )

    document = Document()
    set_document_style(document)
    add_paragraph(document, "FIN6127 Week 1 Assignment", style="Title")
    add_paragraph(
        document,
        "Credit Scores, Digital Footprints, and Loan Outcomes",
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
    )

    document.add_paragraph("Data and Findings", style="Heading 1")
    add_paragraph(
        document,
        "This note analyzes 5,000 installment-loan applications. Loan approval is observed for every applicant, while delinquency is defined as the recorded overdue indicator among approved loans with an observed repayment outcome (2,160 loans). Higher buyer credit scores predict higher approval probabilities, whereas higher Tencent and Gaode risk scores predict lower approval probabilities. Among approved loans, a higher Tencent risk score predicts a higher probability of delinquency. Applicants with a frequent-contact dummy are also more likely to be approved, consistent with the idea in Dai et al. (2020) that digital footprints can supply collection-relevant information.",
    )

    document.add_paragraph("Summary Statistics", style="Heading 1")
    make_table(document, summary_rows, [1.72, 0.63, 0.75, 0.75, 0.77, 0.77, 0.77], 9.2)
    note = add_paragraph(
        document,
        "Loan amount is expressed in thousands of RMB. Female, frequent contact, approval, and delinquency equal one when the condition is true. The delinquency statistics use the approved sample with a non-missing outcome; the other variables use all available observations.",
    )
    note.paragraph_format.space_before = Pt(2)

    document.add_paragraph("Logit Results", style="Heading 1")
    make_table(document, regression_rows, [2.22, 1.10, 1.02, 1.45, 0.52, 0.79], 9.0)
    table_note = add_paragraph(
        document,
        "Standard errors are in parentheses. Panels A and B include all three credit scores simultaneously; Panel C estimates approval on the frequent-contact dummy alone. Average marginal effects are shown for the interpretable unit shown in the predictor label. Significance: *** p<0.01, ** p<0.05, * p<0.10.",
    )
    table_note.paragraph_format.space_before = Pt(2)

    document.add_paragraph("Interpretation", style="Heading 1")
    add_paragraph(
        document,
        "In the delinquency regression, the Tencent risk coefficient is positive and significant at the 1% level: a 10-point increase raises the predicted probability of delinquency by about 2.27 percentage points. The Gaode risk score is positive but not significant once the three scores are included together; buyer credit score is essentially unrelated to delinquency in this specification. Thus, the risk measures contain some information about post-approval repayment, though the overall pseudo R² of 0.0057 is small.",
    )
    add_paragraph(
        document,
        "The approval regression gives a clearer pattern. A 100-point increase in buyer credit score raises approval probability by about 4.28 percentage points, while 10 additional Tencent risk-score points reduce it by about 6.43 percentage points. A 0.10 increase in the Gaode risk score reduces approval probability by about 4.95 percentage points. All three coefficients are significant at the 1% level. The frequent-contact dummy also has a positive and significant association: approval probability is about 4.13 percentage points higher for applicants with a frequent contact. These associations do not by themselves prove causal effects because the regressions omit other borrower and transaction characteristics.",
    )

    reference = add_paragraph(
        document,
        "Reference: Dai, L., Han, J., Shi, J., and Zhang, B. (2020). Digital Footprints as Collateral for Debt Collection. Working paper.",
    )
    reference.paragraph_format.space_before = Pt(2)
    reference.paragraph_format.space_after = Pt(0)

    document.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
