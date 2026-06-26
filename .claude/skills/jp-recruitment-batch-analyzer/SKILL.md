# JP Recruitment Batch Analyzer Skill

Purpose:
Analyze multiple Japanese recruitment documents and output structured job lists.

Input:
PDF DOCX TXT JPG PNG XLSX Email

Flow:
1. Scan files
2. Extract content
3. Analyze recruitment fields
4. Validate missing information
5. Export JSON Excel Report

Rules:
- Do not guess missing data
- Keep source file reference
- Ask questions for missing fields

Output:
job_list.json
job_list.xlsx
analysis_report.md
