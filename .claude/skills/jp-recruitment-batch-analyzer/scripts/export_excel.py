from openpyxl import Workbook
import json

def export_excel(json_file, output):
    data=json.load(open(json_file,encoding='utf-8'))
    wb=Workbook()
    ws=wb.active
    ws.append(['ID','Title','Company','Category','Location','Salary','Skills'])
    for j in data.get('jobs',[]):
        ws.append([
            j.get('job_id'),
            j.get('title'),
            j.get('company'),
            j.get('category'),
            j.get('location'),
            j.get('salary'),
            ','.join(j.get('skills',[]))
        ])
    wb.save(output)
