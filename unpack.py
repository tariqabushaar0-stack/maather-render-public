import pathlib,sys,zipfile

def unpack(archive,target,engine="hyperframes"):
    if engine not in ("hyperframes","canvas-v1","ep12-v1"):raise ValueError("Unsupported render engine")
    entry={"canvas-v1":"film.html","ep12-v1":"EP12-PACKAGE.json","hyperframes":"index.html"}[engine]
    with zipfile.ZipFile(archive) as z:
        rows=z.infolist()
        if not 0<len(rows)<=10000 or sum(i.file_size for i in rows)>2*1024**3:raise ValueError("Archive too large or empty")
        names=[i.filename for i in rows]
        if len(set(names))!=len(names):raise ValueError("Duplicate archive entry")
        for i in rows:
            p=pathlib.PurePosixPath(i.filename)
            if not p.parts or p.is_absolute() or ".." in p.parts or "\\" in i.filename or (i.external_attr>>16)&0o170000==0o120000:raise ValueError("Unsafe archive")
            if any(x in (".git","node_modules",".env") or x.startswith(".env.") or x.lower().endswith((".pem",".key",".cred",".p12")) for x in p.parts):raise ValueError("Forbidden archive entry")
        if entry not in names:raise ValueError("Missing composition for "+engine)
        target.mkdir()
        z.extractall(target)
    if not (target/entry).is_file():raise ValueError("Missing composition")

if __name__=="__main__":
    unpack(sys.argv[1],pathlib.Path(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else "hyperframes")
