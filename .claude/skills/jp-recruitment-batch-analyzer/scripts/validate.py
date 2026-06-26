def validate(job):
    missing=[]
    for field in ['title','location','employment_type']:
        if not job.get(field):
            missing.append(field)
    return missing
