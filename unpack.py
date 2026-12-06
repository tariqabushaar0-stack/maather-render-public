import pathlib,sys,zipfile
target=pathlib.Path(sys.argv[2]);target.mkdir()
with zipfile.ZipFile(sys.argv[1]) as z:
    if sum(i.file_size for i in z.infolist())>2*1024**3:raise ValueError("Archive too large")
    for i in z.infolist():
        p=pathlib.PurePosixPath(i.filename)
        if p.is_absolute() or ".." in p.parts or "\\" in i.filename or (i.external_attr>>16)&0o170000==0o120000:raise ValueError("Unsafe archive")
        if any(x in (".git","node_modules",".env") or x.startswith(".env.") or x.endswith((".pem",".key",".cred")) for x in p.parts):raise ValueError("Forbidden archive entry")
    z.extractall(target)
if not (target/"index.html").is_file():raise ValueError("Missing composition")
